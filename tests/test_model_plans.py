"""The financial model's plan split: Free runs the model on screen with 3 company loads a month; Pro, Team and
Institutional add Monte Carlo, LBO, the bank model, the Excel workbook and unlimited loads."""
import json

import pytest
from fastapi.testclient import TestClient

import api.index as api
from src import hosted_market as hm
from src import plans
from src.request_identity import ACCOUNT_HEADER, CLIENT_HEADER
from tests.test_financial_model import rich

USER = "11111111-2222-3333-4444-555555555555"


class FakeResponse:
    def __init__(self, payload, status_code=200):
        self._payload, self.status_code, self.text = payload, status_code, json.dumps(payload)

    def json(self):
        return self._payload

    @property
    def is_success(self):
        return self.status_code < 400


@pytest.fixture
def env(monkeypatch):
    state = {"limits": {"plan": "free", "exports": False, "model_advanced": False, "model_loads_monthly": 3,
                        "model_loads_used": 0}, "calls": []}
    monkeypatch.setenv("DEAL_INTEL_WEB_SECRET", "web-secret")
    monkeypatch.setenv("DEAL_INTEL_API_SECRET", "api-secret")
    monkeypatch.setattr(hm, "_configured", lambda: True)
    plans._cache.clear()

    async def fake_rpc(client, fn, args):
        state["calls"].append((fn, args))
        lim = state["limits"]
        if fn == "plan_limits":
            return FakeResponse(dict(lim))
        if fn == "consume_feature" and args.get("p_feature") == "model_load":
            if lim["model_loads_used"] >= lim["model_loads_monthly"]:
                return FakeResponse({"ok": False, "limit": lim["model_loads_monthly"]})
            lim["model_loads_used"] += 1
            return FakeResponse({"ok": True, "limit": lim["model_loads_monthly"], "used": lim["model_loads_used"]})
        return FakeResponse(None)
    monkeypatch.setattr(hm, "_rpc", fake_rpc)

    async def fake_company(**kw):
        return {"name": "Seed Co", "country": "NG", "identity": {},
                "financials": {"source": "NGX", "currency": "NGN", "period": {"end": "2025-12-31"},
                               "items": {"revenue": {"current": 1000.0, "prior": 800.0},
                                         "operating_profit": {"current": 150.0, "prior": 100.0}}}}
    monkeypatch.setattr(hm, "company", fake_company)
    return state


def headers():
    return {CLIENT_HEADER: "web-secret", ACCOUNT_HEADER: USER}


def test_free_plan_runs_the_model_without_the_advanced_analyses(env):
    r = TestClient(api.app).post("/api/valuation/model", json=rich(), headers=headers())
    assert r.status_code == 200
    out = r.json()
    assert out["bridge"]["per_share"] > 0 and out["sensitivities"] and out["scenarios"]["rows"]
    assert out["monte_carlo"] is None and out["lbo"] is None
    assert out["locked"] == ["monte_carlo", "lbo"]


def test_paid_plan_gets_everything(env):
    env["limits"].update(plan="pro", model_advanced=True)
    out = TestClient(api.app).post("/api/valuation/model", json=rich(), headers=headers()).json()
    assert out["locked"] == []
    assert out["monte_carlo"]["percentiles"] and out["lbo"]["irr"] is not None


def test_free_plan_cannot_download_the_workbook(env):
    r = TestClient(api.app).post("/api/valuation/model/xlsx", json=rich(), headers=headers())
    assert r.status_code == 402 and "Pro and Team" in r.json()["detail"]
    env["limits"].update(model_advanced=True)
    plans._cache.clear()
    ok = TestClient(api.app).post("/api/valuation/model/xlsx", json=rich(), headers=headers())
    assert ok.status_code == 200


def test_company_loads_are_counted_and_capped_on_free(env, monkeypatch):
    monkeypatch.setattr(hm, "_market_snapshot", lambda: {})
    client = TestClient(api.app)
    for _ in range(3):
        assert client.get("/api/valuation/model/seed", params={"name": "Seed Co"}, headers=headers()).status_code == 200
    r = client.get("/api/valuation/model/seed", params={"name": "Seed Co"}, headers=headers())
    assert r.status_code == 402
    assert "3 company loads a month" in r.json()["detail"] and "Upgrade to Pro" in r.json()["detail"]
    assert sum(1 for fn, a in env["calls"] if fn == "consume_feature" and a["p_feature"] == "model_load") == 4


def test_a_failed_load_does_not_use_an_allowance(env, monkeypatch):
    async def no_revenue(**kw):
        return {"name": "Empty Co", "financials": {}}
    monkeypatch.setattr(hm, "company", no_revenue)
    r = TestClient(api.app).get("/api/valuation/model/seed", params={"name": "Empty Co"}, headers=headers())
    assert r.status_code == 422
    assert not any(fn == "consume_feature" for fn, _ in env["calls"])
