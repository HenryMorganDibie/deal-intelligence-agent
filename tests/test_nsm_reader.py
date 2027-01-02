"""UK announcements from the FCA National Storage Mechanism: reader, event mapping and market wiring."""
from datetime import date

import httpx
import pytest

from src.engines import event_sources as es
from src.engines import outcome_labeller as ol
from src.schemas.models import SignalType
from src.tools import nsm_tool as n


def _hit(i, company="VODAFONE GROUP PUBLIC LIMITED COMPANY", typ="Acquisition", headline="Acquisition",
         day="2026-03-02", lei="213800TB53ELEUKM7Q61", related=None):
    return {"_id": f"id{i}", "_source": {"publication_date": f"{day}T07:00:00Z", "type": typ, "headline": headline,
                                        "company": company, "lei": lei, "category_group": "Misc", "source": "RNS",
                                        "disclosure_id": f"id{i}", "related_org": related or []}}


class FakeClient:
    def __init__(self, pages, status=200):
        self.pages, self.status, self.calls = pages, status, []

    def post(self, url, json=None, headers=None, timeout=None):
        self.calls.append(json)
        if self.status != 200:
            return httpx.Response(self.status, json={})
        hits = self.pages[len(self.calls) - 1] if len(self.calls) <= len(self.pages) else []
        total = sum(len(p) for p in self.pages)
        return httpx.Response(200, json={"hits": {"total": {"value": total}, "hits": hits}})


@pytest.fixture(autouse=True)
def _fast(monkeypatch):
    monkeypatch.setattr(n, "MIN_INTERVAL", 0.0)
    monkeypatch.setattr(n.time, "sleep", lambda s: None)


def test_query_matches_what_the_search_page_sends():
    q = n.build_query("Vodafone", date(2026, 1, 1), date(2026, 6, 30), start=100)
    assert q["primarySearch"] == [{"name": "company", "value": "Vodafone"}]
    assert q["from"] == 100 and q["latestFlag"] == "Y" and q["sort"] == "submitted_date"
    assert q["criteriaObj"]["dateCriteria"][0]["value"] == {"from": "2026-01-01T00:00:00Z", "to": "2026-06-30T23:59:59Z"}


def test_names_match_after_legal_suffixes_only():
    assert n.norm_name("Vodafone Group Public Limited Company") == n.norm_name("VODAFONE GROUP PLC") == "vodafone group"
    assert n.norm_name("Vodafone") != n.norm_name("Vodafone Group")


def test_only_the_companys_own_announcements_are_kept():
    rows = [_hit(1), _hit(2, company="VEGA", lei="9695001RZBW9UM255U67", headline="Vega options in Vodafone"),
            _hit(3, company="VODAFONE GROUP PLC", lei="", day="2026-03-05"),
            _hit(4, company="SOMEONE ELSE", lei="999", related=[{"lei": "213800TB53ELEUKM7Q61", "company": ""}], day="2026-03-04")]
    out = n.fetch("Vodafone Group", date(2026, 1, 1), date(2026, 6, 30), client=FakeClient([rows]))
    assert [r["disclosure_id"] for r in out] == ["id1", "id4", "id3"]      # oldest first; VEGA excluded


def test_pages_are_followed_until_the_total_is_read(monkeypatch):
    monkeypatch.setattr(n, "PAGE_SIZE", 2)
    client = FakeClient([[_hit(1), _hit(2)], [_hit(3)]])
    out = n.fetch("Vodafone Group", date(2026, 1, 1), date(2026, 6, 30), client=client)
    assert len(out) == 3 and [c["from"] for c in client.calls] == [0, 2]


@pytest.mark.parametrize("status", [403, 429])
def test_a_refusal_stops_without_retrying(status):
    client = FakeClient([], status=status)
    with pytest.raises(n.NsmUnavailable):
        n.fetch("Vodafone", date(2026, 1, 1), date(2026, 6, 30), client=client)
    assert len(client.calls) == 1


def test_a_server_error_is_retried_then_raised():
    client = FakeClient([], status=503)
    with pytest.raises(n.NsmUnavailable):
        n.fetch("Vodafone", date(2026, 1, 1), date(2026, 6, 30), client=client)
    assert len(client.calls) == n.RETRIES


def test_an_unknown_response_shape_is_an_error_not_an_empty_history():
    class Odd:
        def post(self, *a, **k):
            return httpx.Response(200, json={"unexpected": True})
    with pytest.raises(n.NsmUnavailable):
        n.fetch("Vodafone", date(2026, 1, 1), date(2026, 6, 30), client=Odd())


def test_no_link_to_an_individual_announcement_is_ever_built():
    out = n.fetch("Vodafone Group", date(2026, 1, 1), date(2026, 6, 30), client=FakeClient([[_hit(1)]]))
    assert {r["url"] for r in out} == {n.NSM_HOME}
    assert "User-Agent" in n.HEADERS and "deal-intelligence" in n.HEADERS["User-Agent"]


def test_events_come_from_announcement_types_and_headlines():
    rows = [n.normalize(_hit(1, typ="Director/PDMR Shareholding", headline="Director/PDMR Shareholding")),
            n.normalize(_hit(2, typ="Disposal", headline="Disposal", day="2026-03-09")),
            n.normalize(_hit(3, typ="Transaction in Own Shares", headline="Transaction in Own Shares")),
            n.normalize(_hit(4, typ="Trading Statement", headline="Profit warning for the full year", day="2026-03-12"))]
    ev = es.nsm_events(rows)
    assert [e["signal_types"] for e in ev] == [{"insider_activity"}, {"m_and_a_activity"}, {"earnings_surprise"}]
    assert all(e["source"].startswith("NSM disclosure") for e in ev)


def test_london_listings_are_their_own_market_with_a_ftse_benchmark():
    assert ol.market_for_ticker("VOD.L") == "uk"
    assert ol.market_for_ticker("DANGCEM.LG") == "africa"
    assert ol.market_for_ticker("AAPL") == "us"
    assert ol.benchmark_for("VOD.L") == "^FTSE"
    assert ol.benchmark_for("DANGCEM.LG") == "^ASI"


def test_a_uk_announcement_becomes_a_signal_candidate():
    from src.engines.deterministic_engine import DeterministicSignalEngine
    from src.schemas.models import AgentState, AnalysisRequest, SECFiling
    filing = SECFiling(accession_number="NSM-1", form_type="NSM Disclosure", filing_date="2026-03-02",
                       company_name="Vodafone Group", cik="NSM", document_url=n.NSM_HOME,
                       description="Vodafone Group: Regulatory News: Vodafone completes acquisition of Telekom Romania Mobile")
    state = AgentState(request=AnalysisRequest(company_name="Vodafone Group", ticker="VOD.L", lookback_days=30,
                                               as_of_date="2026-03-10"))
    state.filings = [filing]
    state = DeterministicSignalEngine().run(state)
    found = {c.signal_type for c in state.signal_candidates}
    assert SignalType.MA_ACTIVITY in found
    assert {c.source_name for c in state.signal_candidates} == {"NSM Disclosure"}


def test_the_canary_passes_on_the_expected_shape_and_names_what_changed():
    good = FakeClient([[_hit(1), _hit(2)]])
    assert n.check(good, today=date(2026, 6, 30))[0] is True
    renamed = FakeClient([[{"_id": "x", "_source": {"publication_date": "2026-06-01", "title": "x"}}]])
    ok, why = n.check(renamed, today=date(2026, 6, 30))
    assert not ok and "headline" in why
    assert not n.check(FakeClient([[]]), today=date(2026, 6, 30))[0]            # no announcements at all
    ok, why = n.check(FakeClient([], status=403), today=date(2026, 6, 30))
    assert not ok and "refused" in why


def test_a_failed_canary_stops_uk_fetching_with_a_clear_message(monkeypatch):
    from src.engines import historical_backtest as hb
    monkeypatch.setattr(hb.Sources, "_nsm_checked", False)
    monkeypatch.setattr(n, "check", lambda client=None, today=None: (False, "The NSM no longer returns these fields: headline."))
    monkeypatch.setattr(n, "fetch", lambda *a, **k: pytest.fail("must not fetch after a failed canary"))
    src = hb.Sources()
    with pytest.raises(n.NsmUnavailable, match="canary failed"):
        src.uk_disclosures("Vodafone Group", date(2026, 1, 1), date(2026, 2, 1))
