"""Regulator filings reach the deal pipeline as headline items, behind the same gates as press reports."""
from datetime import date

from src.engines import deals as deals_mod, market_feed as mf, merger_filings as filings


def _snap(monkeypatch, rows):
    monkeypatch.setattr(filings, "load", lambda path=None: {"filings": rows})


def _row(**kw):
    base = {"id": "x", "authority": filings.KENYA, "date": "2026-12-15", "markets": ["KE"], "url": "https://u",
            "excerpt": "", "outcome": "approved_unconditionally", "acquirer": "SIGNATURE LEAF LIMITED",
            "target": "MASTERMIND TOBACCO (K) LIMITED"}
    return {**base, **kw}


def test_kenya_approval_becomes_a_deal_dated_no_later_than_today(monkeypatch):
    _snap(monkeypatch, [_row(excerpt="approved the acquisition of certain assets of Mastermind Tobacco")])
    items = mf.regulatory_items(today=date(2026, 12, 10))
    assert items[0]["date"] == "2026-12-10" and items[0]["publisher"] == filings.KENYA
    assert "assets" in items[0]["title"] and "approves" in items[0]["title"]
    deal = mf.to_deals(items)[0]
    assert deal["country"] == "KE" and deal["sources"][0]["publisher"] == filings.KENYA


def test_unapproved_unnamed_and_foreign_only_filings_are_left_out(monkeypatch):
    _snap(monkeypatch, [
        _row(outcome=None), _row(target=None),
        _row(authority=filings.NIGERIA, markets=["NG"], acquirer="Webuild S.p.A.", target="Trevi S.p.A."),
        _row(acquirer="22 Plus Invest Limited"), _row(target="Entire Issued Share Capital Of Crossroads Limited"),
        _row(date="2025-01-01"),
    ])
    assert mf.regulatory_items(today=date(2026, 12, 10)) == []


def test_nigerian_notification_with_local_parties_is_kept(monkeypatch):
    _snap(monkeypatch, [_row(authority=filings.NIGERIA, markets=["NG"], date="2026-12-04", outcome=None,
                             acquirer="Iwosan Healthcare Systems Limited", target="FCC Healthcare Limited")])
    deal = mf.to_deals(mf.regulatory_items(today=date(2026, 12, 10)))[0]
    assert (deal["buyer"], deal["target"], deal["country"]) == ("Iwosan Healthcare Systems Limited", "FCC Healthcare Limited", "NG")


def test_an_approval_of_a_deal_already_held_resolves_to_it(monkeypatch):
    _snap(monkeypatch, [_row(acquirer="CABLE EXPERTS LIMITED", target="EAST AFRICAN CABLES PLC")])
    existing = {"e8e21eef6727e0d3": {"id": "e8e21eef6727e0d3", "buyer": "Cable Experts", "target": "East African Cables",
                                     "deal_type": "acquisition", "stage": "announced", "announced": "2026-05-20",
                                     "country": "KE", "countries": ["KE"], "investors": [], "sources": [],
                                     "headline": "Cable Experts Acquires East African Cables in Rescue Deal"}}
    new = deals_mod.resolve_duplicates(mf.to_deals(mf.regulatory_items(today=date(2026, 12, 10))), existing)
    assert [d["id"] for d in new] == ["e8e21eef6727e0d3"]
