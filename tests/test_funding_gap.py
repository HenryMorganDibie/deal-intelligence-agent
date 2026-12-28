from datetime import date

from src.engines import funding_gap as fg

TODAY = date(2026, 12, 28)


def _opp(i, country="KE", sector="energy", amount=None, day="2026-10-01", **kw):
    r = {"id": i, "record_type": "investment_opportunity", "country": country, "sector": sector, "announced": day,
         "deal_type": "investment_opportunity", "amount_sought_usd": amount,
         "sources": [{"url": f"https://example.com/{i}"}]}
    r.update(kw)
    return r


def _deal(i, country="KE", sector="energy", amount=None, buyer="Alpha", day="2026-11-01", **kw):
    r = {"id": i, "record_type": "transaction", "deal_type": "acquisition", "country": country, "sector": sector,
         "announced": day, "amount_usd": amount, "buyer": buyer, "headline": "Alpha acquires Beta"}
    r.update(kw)
    return r


def _row(rows, country="KE", sector="energy"):
    return next(r for r in rows if r["country"] == country and r["sector"] == sector)


def test_a_cell_with_open_solicitations_and_no_completed_deal_is_flagged_first():
    rows = fg.scan([_opp("o1"), _opp("o2", country="GH", sector="mining"), _deal("d1", country="GH", sector="mining")], TODAY)
    assert rows[0]["country"] == "KE" and rows[0]["signal"] == fg.SIGNAL_NONE
    assert _row(rows, "GH", "mining")["signal"] == fg.SIGNAL_COVERED


def test_opportunities_never_count_as_completed_deals():
    rows = fg.scan([_opp("o1"), _opp("o2")], TODAY)
    assert _row(rows)["completed_deals"] == 0 and _row(rows)["open_solicitations"] == 2


def test_excluded_and_merged_records_and_old_records_are_ignored():
    recs = [_opp("o1"), _opp("o2", excluded="reclassified"), _opp("o3", merged_into="o1"), _opp("o4", day="2025-01-01"),
            _deal("d1", excluded="x"), _deal("d2", merged_into="d3")]
    row = _row(fg.scan(recs, TODAY))
    assert row["open_solicitations"] == 1 and row["completed_deals"] == 0


def test_a_missing_amount_is_unknown_not_zero():
    row = _row(fg.scan([_opp("o1", amount=100e6), _opp("o2"), _deal("d1"), _deal("d2", amount=40e6)], TODAY))
    assert row["sought_usd"] == 100e6 and row["open_with_amount"] == 1
    assert row["completed_usd"] == 40e6 and row["completed_with_amount"] == 1
    assert any("1 of 2 solicitations state no amount" in n for n in row["notes"])
    assert any("1 of 2 completed deals state no amount" in n for n in row["notes"])
    nothing = _row(fg.scan([_opp("o1")], TODAY))
    assert nothing["sought_usd"] is None and nothing["completed_usd"] is None and nothing["sought_to_completed"] is None


def test_a_dollar_comparison_needs_known_amounts_on_both_sides():
    only_sought = _row(fg.scan([_opp("o1", amount=50e6), _deal("d1")], TODAY))
    assert only_sought["sought_to_completed"] is None
    both = _row(fg.scan([_opp("o1", amount=50e6), _deal("d1", amount=25e6)], TODAY))
    assert both["sought_to_completed"] == 2.0


def test_one_dominant_solicitation_is_flagged_and_a_single_record_is_not():
    row = _row(fg.scan([_opp("o1", amount=900e6), _opp("o2", amount=100e6)], TODAY))
    assert row["largest_share_of_sought"] == 0.9 and any("90%" in n for n in row["notes"])
    single = _row(fg.scan([_opp("o1", amount=900e6)], TODAY))
    assert not any("%" in n for n in single["notes"])


def test_distinct_buyers_and_sources_are_reported_and_ids_listed():
    row = _row(fg.scan([_opp("o1"), _deal("d1", buyer="Alpha"), _deal("d2", buyer="alpha"), _deal("d3", buyer="Gamma")], TODAY))
    assert row["distinct_buyers"] == 2 and row["opportunity_ids"] == ["o1"]
    assert row["sources"] == ["https://example.com/o1"] and "not market-wide" in row["basis"]


def test_records_without_a_country_or_sector_are_skipped_and_min_open_filters():
    assert fg.scan([_opp("o1", country=None), _opp("o2", sector=None)], TODAY) == []
    assert fg.scan([_opp("o1")], TODAY, min_open=2) == []


def test_output_text_has_no_em_or_en_dashes():
    rows = fg.scan([_opp("o1", amount=5e6), _opp("o2"), _deal("d1")], TODAY)
    text = " ".join(str(v) for r in rows for v in r.values()) + fg.BASIS + " ".join(str(c) for row in fg.to_csv_rows(rows) for c in row)
    assert "\u2014" not in text and "\u2013" not in text


def test_both_sides_are_counted_from_the_first_stored_solicitation():
    # completed deals before solicitations were collected must not count against them
    recs = [_opp("o1", day="2026-10-20"), _deal("d_old", day="2026-03-01"), _deal("d_new", day="2026-11-05")]
    row = _row(fg.scan(recs, TODAY))
    assert row["completed_deals"] == 1
    assert fg.window_start(recs, TODAY).isoformat() == "2026-10-20"
    # with no solicitations the plain window applies
    assert fg.window_start([_deal("d1")], TODAY).isoformat() == "2025-12-28"


def test_summary_reports_the_period_and_unplaced_solicitations():
    recs = [_opp("o1", day="2026-10-20"), _opp("o2", sector=None, day="2026-11-01"), _opp("o3", excluded="x")]
    s = fg.summarise(recs, TODAY)
    assert s == {"from": "2026-10-20", "to": "2026-12-28", "days": 69, "open_solicitations": 2, "unplaced": 1, "undated": 0}


def test_a_precounted_supply_table_replaces_the_deals_in_the_records():
    supply = {("KE", "energy"): {"deals": 2, "with_amount": 1, "usd": 10e6, "buyers": 2}}
    row = _row(fg.scan([_opp("o1", amount=30e6), _opp("o2")], TODAY, supply=supply))
    assert row["completed_deals"] == 2 and row["completed_usd"] == 10e6 and row["distinct_buyers"] == 2
    assert row["signal"] == fg.SIGNAL_COVERED and row["sought_to_completed"] == 3.0
    none = _row(fg.scan([_opp("o1")], TODAY, supply={}))
    assert none["signal"] == fg.SIGNAL_NONE
