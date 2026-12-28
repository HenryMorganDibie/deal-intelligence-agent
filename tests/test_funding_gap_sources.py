"""The funding gap scan's inputs: placeholder dates, solicitation sectors and reading the database."""
from __future__ import annotations

import importlib.util
import sys
from datetime import date, timedelta
from pathlib import Path

import pytest

from src.engines import funding_gap, opportunities

ROOT = Path(__file__).resolve().parents[1]
TODAY = date(2026, 12, 28)


def _opp(**kw) -> dict:
    base = {"id": "o1", "record_type": "investment_opportunity", "deal_type": "investment_opportunity",
            "country": "NG", "sector": "energy", "announced": "2026-12-01", "sources": []}
    return {**base, **kw}


def _deal(**kw) -> dict:
    base = {"id": "d1", "deal_type": "equity", "country": "NG", "sector": "energy", "announced": "2026-12-02",
            "amount_usd": 5e6, "buyer": "Fund A", "sources": []}
    return {**base, **kw}


# ── Placeholder dates ───────────────────────────────────────────────────────────────────────────────────────────

def test_placeholder_date_is_not_a_day():
    assert funding_gap._day({"announced": "1970-01-01"}) is None
    assert funding_gap._day({"announced": "1999-12-31"}) is None
    assert funding_gap._day({"announced": "2000-01-01"}) == date(2000, 1, 1)


def test_placeholder_date_does_not_stretch_the_window():
    records = [_opp(announced="1970-01-01", id="old"), _opp(announced="2026-11-01", id="o2")]
    assert funding_gap.window_start(records, TODAY) == date(2026, 11, 1)


def test_undated_solicitations_are_counted_and_left_out():
    records = [_opp(announced="1970-01-01", id="old"), _opp(id="o2"), _deal()]
    info = funding_gap.summarise(records, TODAY)
    assert info["undated"] == 1
    assert info["open_solicitations"] == 1
    rows = funding_gap.scan(records, TODAY)
    assert rows[0]["open_solicitations"] == 1 and rows[0]["opportunity_ids"] == ["o2"]


def test_a_dateless_report_is_dated_by_first_seen_and_says_so(monkeypatch):
    monkeypatch.setattr(opportunities, "_capture_day", lambda: "2026-12-28")
    rec = opportunities.extract({"title": "Senegal seeks partners to fund its water security plan",
                                 "url": "https://example.test/a"})
    assert rec["announced"] == "2026-12-28"
    assert "first seen" in rec["announced_basis"]
    assert rec["sources"][0]["date"] is None            # the source's own date is not invented
    assert funding_gap._day(rec) == date(2026, 12, 28)


def test_a_dated_report_keeps_its_date_and_has_no_basis_note():
    rec = opportunities.extract({"title": "Senegal seeks partners to fund its water security plan",
                                 "url": "https://example.test/a", "date": "2026-12-20T08:00:00Z"})
    assert rec["announced"] == "2026-12-20" and "announced_basis" not in rec
    assert rec["sources"][0]["date"] == "2026-12-20"


# ── Solicitation sectors ───────────────────────────────────────────────────────────────────────────────────────

@pytest.mark.parametrize("title,sector", [
    ("Nigeria, Togo seek investors for $50 million data park project", "telecom"),
    ("Transnet invites bids for Carlton Centre, Cape Town Foreshore and 13 other properties", "real_estate"),
    ("NIMASA courts private capital to tackle maritime industry bottlenecks", "logistics"),
    ("Tanzania seeks global investment to advance its critical minerals", "mining"),
    ("Egypt seeks international financing for over 70 water projects", "infrastructure"),
    ("Senegal seeks partners to fund its water security plan", "infrastructure"),
])
def test_solicitation_words_place_a_sector(title, sector):
    assert opportunities.infer_sector(title) == (sector, "headline")


@pytest.mark.parametrize("title", [
    "Ethiopia moves to open capital market to foreign investors",
    "Ethiopia Opens Startup Recognition Framework To Foreign Investors",
    "Ekiti woos private investors for $80 million knowledge zone",
])
def test_a_policy_or_market_with_no_sector_word_stays_unplaced(title):
    assert opportunities.infer_sector(title) == (None, None)


def test_headline_sector_beats_the_summary():
    assert opportunities.infer_sector("Kenya seeks investors for solar parks", "A hospital is also mentioned.") == \
        ("energy", "headline")


def test_summary_is_the_last_resort_and_is_labelled():
    sector, basis = opportunities.infer_sector("Ghana seeks partners for the new project",
                                               "The project will build a refinery and a petrochemicals plant.")
    assert (sector, basis) == ("oil_gas", "summary")


def test_upstream_wording_still_wins():
    assert opportunities.infer_sector("Egypt Extends International Oil, Gas Bid Round Deadline") == ("oil_gas", "headline")


def test_summary_sector_is_noted_on_the_record():
    rec = opportunities.extract({"title": "Ghana seeks partners to build the Tema project", "date": "2026-12-20",
                                 "url": "https://example.test/b",
                                 "snippet": "The refinery and petrochemicals complex needs partners."})
    assert rec is not None and rec["sector"] == "oil_gas" and "summary" in rec["sector_basis"]


def test_the_record_id_does_not_depend_on_the_sector():
    a = opportunities.extract({"title": "Senegal seeks partners to fund its water security plan", "date": "2026-12-20"})
    b = dict(a, sector=None)
    assert opportunities.opportunity_id(a) == opportunities.opportunity_id(b)


def test_a_later_report_fills_a_missing_sector_on_a_stored_record():
    stored = _opp(id="s1", sector=None, headline="Senegal seeks partners to fund its water security plan",
                  countries=["NG"], announced="2026-12-10")
    new = dict(stored, id="n1", sector="infrastructure", announced="2026-12-12", sources=[{"url": "https://a.test"}])
    merged = opportunities.merge_into([new], [stored])
    assert len(merged) == 1 and merged[0]["id"] == "s1" and merged[0]["sector"] == "infrastructure"


# ── Reading the database ───────────────────────────────────────────────────────────────────────────────────────

def _script():
    spec = importlib.util.spec_from_file_location("funding_gap_script", ROOT / "scripts" / "funding_gap.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules["funding_gap_script"] = mod
    spec.loader.exec_module(mod)
    return mod


def test_from_db_refuses_when_not_configured(monkeypatch, capsys):
    from src import hosted_market
    monkeypatch.setattr(hosted_market, "_configured", lambda: False)
    assert _script().main(["--from-db"]) == 2
    assert "not configured" in capsys.readouterr().err


def test_from_db_reports_a_failed_read(monkeypatch, capsys):
    from src import hosted_market

    def boom(kind):
        raise RuntimeError("503")
    monkeypatch.setattr(hosted_market, "_configured", lambda: True)
    monkeypatch.setattr(hosted_market, "_load_visible", boom)
    assert _script().main(["--from-db"]) == 2
    assert "could not be read" in capsys.readouterr().err


def test_from_db_scans_what_the_store_returns(monkeypatch, capsys):
    from src import hosted_market
    recent = (date.today() - timedelta(days=5)).isoformat()      # the script compares to today's date
    rows = [_opp(announced=recent), _opp(id="o2", announced="1970-01-01"), _deal(announced=recent)]
    monkeypatch.setattr(hosted_market, "_configured", lambda: True)
    monkeypatch.setattr(hosted_market, "_load_visible", lambda kind: rows)
    assert _script().main(["--from-db"]) == 0
    out = capsys.readouterr().out
    assert "1 with no usable date" in out and "Nigeria" in out


def test_file_and_db_sources_cannot_be_combined():
    with pytest.raises(SystemExit):
        _script().main(["--from-db", "--from-file", "x.json"])
