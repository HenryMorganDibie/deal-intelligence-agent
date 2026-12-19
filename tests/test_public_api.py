import hashlib

import httpx
import pytest
from fastapi import HTTPException
from fastapi.params import Query as QueryParam
from fastapi.testclient import TestClient

import api.index as api
from src import hosted_market as hm
from src import public_api

KEY = "di_live_" + "ab" * 24
OK = {"ok": True, "plan": "free", "limit": 30, "used": 4, "remaining": 26,
      "resets_at": "2026-12-01T00:00:00", "key_id": "k1"}


class FakeResponse:
    def __init__(self, status_code, payload):
        self.status_code, self._payload, self.text = status_code, payload, str(payload)

    def json(self):
        return self._payload


@pytest.fixture
def metering(monkeypatch):
    """Records each metering call and answers with whatever the test puts in state['reply']."""
    state = {"calls": [], "reply": FakeResponse(200, OK)}

    async def fake_rpc(client, fn, args):
        state["calls"].append((fn, args))
        reply = state["reply"]
        if isinstance(reply, Exception):
            raise reply
        return reply
    monkeypatch.setattr(hm, "_rpc", fake_rpc)
    monkeypatch.setattr(hm, "_configured", lambda: True)
    return state


def auth(key=KEY):
    return {"Authorization": f"Bearer {key}"}


def test_index_needs_no_key():
    r = TestClient(api.app).get("/v1")
    assert r.status_code == 200 and "GET /v1/deals" in r.json()["endpoints"]


def test_missing_and_malformed_keys_are_rejected_without_a_database_call(metering):
    client = TestClient(api.app)
    r = client.get("/v1/deals")
    assert r.status_code == 401 and r.json()["error"]["code"] == "missing_key"
    assert r.headers["www-authenticate"] == "Bearer" and r.headers["cache-control"] == "no-store"
    assert client.get("/v1/deals", headers=auth("not-a-key")).json()["error"]["code"] == "invalid_key"
    assert metering["calls"] == []


def test_a_valid_key_is_counted_and_gets_quota_headers(metering, monkeypatch):
    seen = {}

    async def fake_search(**kwargs):
        seen.update(kwargs)
        return {"deals": [{"id": "d1"}], "count": 1}
    monkeypatch.setattr(hm, "deal_search", fake_search)
    r = TestClient(api.app).get("/v1/deals?country=NG&limit=5", headers={"X-API-Key": KEY})
    assert r.status_code == 200 and r.json()["deals"] == [{"id": "d1"}]
    assert r.headers["x-ratelimit-limit"] == "30" and r.headers["x-ratelimit-remaining"] == "26"
    assert r.headers["x-ratelimit-reset"] == "1796083200" and r.headers["cache-control"] == "no-store"
    fn, args = metering["calls"][0]
    assert fn == "api_key_consume" and args == {"p_hash": hashlib.sha256(KEY.encode()).hexdigest(), "p_count": True,
                                                "p_scope": "deals"}
    # Every argument reaches the handler as a value, never as a FastAPI Query default object.
    assert seen["country"] == "NG" and seen["limit"] == 5
    assert not any(isinstance(v, QueryParam) for v in seen.values())


def test_an_exhausted_allowance_returns_429_with_retry_after(metering):
    metering["reply"] = FakeResponse(200, {"ok": False, "reason": "quota_exceeded", "plan": "free", "limit": 30,
                                           "used": 30, "remaining": 0, "resets_at": "2099-01-01T00:00:00"})
    r = TestClient(api.app).get("/v1/events", headers=auth())
    assert r.status_code == 429 and r.json()["error"]["code"] == "quota_exceeded"
    assert "30 requests this month" in r.json()["error"]["message"]
    assert int(r.headers["retry-after"]) > 60 and r.headers["x-ratelimit-remaining"] == "0"


def test_revoked_or_unknown_keys_get_401(metering):
    metering["reply"] = FakeResponse(200, {"ok": False, "reason": "invalid_key"})
    r = TestClient(api.app).get("/v1/countries", headers=auth())
    assert r.status_code == 401 and r.json()["error"]["code"] == "invalid_key"


@pytest.mark.parametrize("reply", [FakeResponse(500, {}), httpx.ConnectError("down")])
def test_requests_are_refused_not_served_free_when_metering_fails(metering, reply, monkeypatch):
    called = []

    async def fake_overview():
        called.append(1)
        return {}
    monkeypatch.setattr(hm, "markets_overview", fake_overview)
    metering["reply"] = reply
    r = TestClient(api.app).get("/v1/markets/overview", headers=auth())
    assert r.status_code == 503 and r.headers["retry-after"] == "30" and called == []


def test_usage_is_not_counted(metering):
    r = TestClient(api.app).get("/v1/usage", headers=auth())
    assert r.status_code == 200 and r.json() == {"plan": "free", "limit": 30, "used": 4, "remaining": 26,
                                                 "resets_at": "2026-12-01T00:00:00"}
    assert metering["calls"][0][1]["p_count"] is False


def test_handler_errors_use_the_public_error_shape(metering, monkeypatch):
    async def missing(deal_id):
        raise HTTPException(404, "Deal not found.")
    monkeypatch.setattr(hm, "deal", missing)
    r = TestClient(api.app).get("/v1/deals/nope", headers=auth())
    assert r.status_code == 404
    assert r.json()["error"] == {"code": "not_found", "message": "Deal not found.", "docs": public_api.DOCS_URL}
    assert r.headers["x-ratelimit-remaining"] == "26"          # counted, so the allowance is still reported


def test_investor_registry_is_left_out(metering, monkeypatch):
    async def board(**kwargs):
        return {"investors": [], "registry": [{"name": "x"}] * 500}
    monkeypatch.setattr(hm, "investor_board", board)
    assert "registry" not in TestClient(api.app).get("/v1/investors", headers=auth()).json()


def test_investor_fit_route_does_not_resolve_as_an_investor_name(metering, monkeypatch):
    seen = {}

    async def fit(**kwargs):
        seen.update(kwargs)
        return {"results": [{"name": "Example Capital"}], "score_note": "evidence fit"}

    monkeypatch.setattr(hm, "investor_fit", fit)
    response = TestClient(api.app).get(
        "/v1/investors/fit?sector=energy&country=KE&stage=series%20a&target_round_usd=5000000",
        headers=auth(),
    )

    assert response.status_code == 200
    assert response.json()["results"][0]["name"] == "Example Capital"
    assert seen == {"sector": "energy", "country": "KE", "stage": "series a", "target_round_usd": 5_000_000.0, "limit": 25}


def test_v1_is_never_edge_cached():
    assert not api._is_public_cacheable_get("/v1/deals")
    assert api._public_market_cache_ttl("/v1/markets/overview") is None


def test_country_names_are_accepted(metering, monkeypatch):
    seen = {}

    async def fake_feed(**kwargs):
        seen.update(kwargs)
        return {"events": []}
    monkeypatch.setattr(hm, "event_feed", fake_feed)
    TestClient(api.app).get("/v1/events?country=Ivory%20Coast", headers=auth())
    assert seen["country"] == "CI"


def test_app_country_filters_accept_names_and_codes():
    from src import hosted_market as hm
    assert {hm._country_or_404(v).iso2 for v in ("NG", "ng", "NGA", "Nigeria", "nigeria")} == {"NG"}
    assert hm._country_or_404("Ivory Coast").iso2 == "CI"
    with pytest.raises(HTTPException):
        hm._country_or_404("Nig")


def test_each_path_falls_in_one_api_area():
    from src.public_api import scope_of
    assert scope_of("/v1/deals") == scope_of("/v1/deals/abc") == "deals"
    assert scope_of("/v1/markets/quote") == "markets"
    assert scope_of("/v1/elections/live") == scope_of("/v1/elections/polling-units/24/11") == "elections"
    assert scope_of("/v1/elections/results/queue") == scope_of("/v1/elections/accreditation") == "election_results"
    assert scope_of("/v1/elections/alerts/a1/test") == "election_alerts"
    assert scope_of("/v1") is None and scope_of("/v1/usage") is None


def test_an_area_outside_the_contract_is_refused_with_403(metering):
    metering["reply"] = FakeResponse(200, {"ok": False, "reason": "not_in_contract", "plan": "institutional",
                                           "scope": "markets", "scopes": ["deals"]})
    r = TestClient(api.app).get("/v1/markets/overview", headers={"X-API-Key": KEY})
    assert r.status_code == 403 and r.json()["error"]["code"] == "not_in_contract"
    assert "Markets is not part of your organisation's contract" in r.json()["error"]["message"]


def test_metering_still_works_before_the_database_knows_about_areas(metering):
    replies = [FakeResponse(404, {"code": "PGRST202"}), FakeResponse(200, OK)]

    async def fake_rpc(client, fn, args):
        metering["calls"].append((fn, args))
        return replies.pop(0)
    hm._rpc = fake_rpc
    from src import public_api
    import asyncio
    status = asyncio.run(public_api._consume(None, KEY, True, "deals"))
    assert status.status_code == 200
    assert "p_scope" in metering["calls"][0][1] and "p_scope" not in metering["calls"][1][1]


def test_one_deal_is_cached_for_hours_and_the_list_for_minutes():
    """Crawlers walk thousands of public deal pages; each page reads one deal record. A record is served from the edge
    for six hours so a crawl does not run a function per page; the list behind the home page stays at five minutes."""
    assert api._public_market_cache_ttl("/api/deals/0916683315a4dad2") == 21600
    assert api._public_market_cache_ttl("/api/deals") == 300
