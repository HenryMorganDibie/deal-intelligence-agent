"""When an exchange's filings service does not answer, a profile serves the last good statements, dated."""
import asyncio
import json

from src import hosted_market as hm


class R:
    def __init__(self, payload, status=200):
        self._p, self.status_code, self.text = payload, status, json.dumps(payload)

    def json(self):
        return self._p


def run(profile, listing, stored=None, monkeypatch=None):
    calls = []

    async def fake_rpc(client, fn, args):
        calls.append((fn, args))
        return R(stored if fn == "get_listing_statements" else None)
    monkeypatch.setattr(hm, "_configured", lambda: True)
    monkeypatch.setattr(hm, "_rpc", fake_rpc)
    asyncio.run(hm._statements_fallback(profile, listing))
    return calls


FIN = {"source": "Audited annual statement filed with NGX: FY2025", "period": {"end": "2025-12-31"},
       "items": {"revenue": {"current": 4.1e12}}}


def test_live_statements_are_saved(monkeypatch):
    profile = {"financials": FIN, "filings": [{"title": "FY2025"}]}
    calls = run(profile, {"exchange": "ngx", "symbol": "dangcem"}, monkeypatch=monkeypatch)
    assert calls == [("save_listing_statements", {"p_listing": "ngx:DANGCEM",
                                                  "p_data": {"financials": FIN, "filings": [{"title": "FY2025"}]}})]


def test_missing_statements_are_served_from_the_stored_copy(monkeypatch):
    profile = {"financials_note": "No machine-readable statements were found.", "filings": [], "sources": []}
    stored = {"financials": FIN, "filings": [{"title": "FY2025"}], "saved_at": "2026-11-28T09:00:00+00:00"}
    run(profile, {"exchange": "ngx", "symbol": "DANGCEM"}, stored, monkeypatch)
    assert profile["financials"]["items"] == FIN["items"]
    assert profile["financials"]["source"].endswith("(stored copy, last read 2026-11-28)")
    assert profile["financials"]["stored_copy"]["saved_at"].startswith("2026-11-28")
    assert profile["filings"] == [{"title": "FY2025"}] and "financials_note" not in profile


def test_nothing_stored_leaves_the_profile_as_it_was(monkeypatch):
    profile = {"financials_note": "none", "filings": []}
    run(profile, {"exchange": "ngx", "symbol": "MTNN"}, None, monkeypatch)
    assert "financials" not in profile and profile["financials_note"] == "none"


def test_other_exchanges_and_private_companies_are_untouched(monkeypatch):
    for listing in ({"exchange": "jse", "symbol": "NPN"}, None):
        calls = run({"filings": []}, listing, monkeypatch=monkeypatch)
        assert calls == []
