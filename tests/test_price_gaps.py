from datetime import date

from src.engines import price_gaps


def _stored(days):
    return {f"K{i}": {d: 10.0 + i for d in days} for i in range(40)}


def _fetched(days, factor=1.0):
    return {f"K{i}": [(date.fromisoformat(d), (10.0 + i) * factor) for d in days] for i in range(40)}


def test_fills_only_missing_days_that_enough_listings_have():
    stored = _stored(["2026-12-04", "2026-12-11"])
    fetched = _fetched(["2026-12-04", "2026-12-07", "2026-12-11"])
    fetched["K0"].append((date(2026, 12, 8), 10.0))              # one listing alone: not a trading day
    p = price_gaps.plan(stored, fetched, "nse")
    assert p["ok"] and p["days"] == ["2026-12-07"] and len(p["rows"]) == 40
    assert all(r["market"] == "nse" and r["day"] == "2026-12-07" for r in p["rows"])


def test_nothing_is_filled_when_the_source_disagrees_with_stored_closes():
    p = price_gaps.plan(_stored(["2026-12-04"]), _fetched(["2026-12-04", "2026-12-07"], factor=1.1), "nse")
    assert not p["ok"] and p["rows"] == [] and "disagrees" in p["reason"]


def test_nothing_is_filled_when_there_is_no_overlap_to_check_against():
    p = price_gaps.plan({}, _fetched(["2026-12-07"]), "nse")
    assert not p["ok"] and p["rows"] == []


def test_missing_weekdays_lists_only_weekdays():
    assert price_gaps.missing_weekdays(["2026-12-07"], date(2026, 12, 4), date(2026, 12, 9)) == ["2026-12-04", "2026-12-08", "2026-12-09"]
