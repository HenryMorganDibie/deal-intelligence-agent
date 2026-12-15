import importlib.util
from pathlib import Path

_spec = importlib.util.spec_from_file_location("check_data_freshness", Path(__file__).resolve().parents[1] / "scripts" / "check_data_freshness.py")
cdf = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(cdf)


def row(kind, scope, age, listed=None, fresh=None):
    return {"kind": kind, "scope": scope, "latest": "2026-12-14", "age_days": age, "listed": listed, "fresh": fresh}


def test_healthy_feeds_pass_and_a_weekend_gap_is_allowed():
    errors, warnings, notices = cdf.evaluate([row("quotes", "ngx", 3, 157, 137), row("fx", "usd", 1), row("instruments", "tbill_ng", 6)])
    assert errors == [] and warnings == [] and notices == []


def test_a_stale_feed_is_an_error_unless_it_is_known():
    rows = [row("instruments", "tbill_ci", 39), row("intraday", "nse", 6)]
    errors, _, _ = cdf.evaluate(rows)
    assert len(errors) == 2
    errors, warnings, _ = cdf.evaluate(rows, {"instruments/tbill_ci": "UMOA", "intraday/nse": "Nairobi"})
    assert errors == [] and len(warnings) == 2 and "known: UMOA" in warnings[0]


def test_quotes_with_no_priced_share_are_an_error_and_a_thin_market_is_only_a_warning():
    errors, _, _ = cdf.evaluate([row("quotes", "zse", 1, 8, 0)])
    assert errors and "none of 8" in errors[0]
    errors, warnings, _ = cdf.evaluate([row("quotes", "sem", 1, 90, 37)])
    assert errors == [] and "37 of 90" in warnings[0]


def test_a_recovered_known_feed_is_flagged_and_a_missing_known_feed_is_an_error():
    _, _, notices = cdf.evaluate([row("instruments", "tbill_ug", 2)], {"instruments/tbill_ug": "x"})
    assert "recovered" in notices[0]
    errors, _, _ = cdf.evaluate([], {"instruments/tbill_zz": "x"})
    assert "no snapshot has ever been stored" in errors[0]


def test_listing_only_exchange_is_not_a_failure():
    rows = [{"kind": "quotes", "scope": "esx", "age_days": 0, "latest": "2026-12-15", "listed": 8, "fresh": 0}]
    errors, warnings, _ = cdf.evaluate(rows, {})
    assert errors == [] and warnings == []
