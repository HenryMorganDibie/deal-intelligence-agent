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


def test_stored_daily_closes_are_checked_for_age_partial_days_and_the_index_close():
    rows = [{"kind": "closes", "scope": "nse", "latest": "2026-12-14", "age_days": 1, "listed": 74, "fresh": 74},
            {"kind": "closes", "scope": "ngx", "latest": "2026-12-08", "age_days": 7, "listed": 148, "fresh": 148},
            {"kind": "closes", "scope": "zzz", "latest": "2026-12-14", "age_days": 1, "listed": 80, "fresh": 5},
            {"kind": "close_index", "scope": "nse", "latest": "2026-12-14", "age_days": 1},
            {"kind": "close_index", "scope": "ngx", "latest": "2026-12-01", "age_days": 14}]
    errors, _, _ = cdf.evaluate(rows)
    assert len(errors) == 3
    assert any(e.startswith("closes/ngx") and "7 days old" in e for e in errors)
    assert any(e.startswith("closes/zzz") and "only 5 of the 80" in e for e in errors)
    assert any(e.startswith("close_index/ngx") for e in errors)


def test_a_stale_runner_fallback_is_expected_while_its_main_scope_is_fresh():
    rows = [row("instruments", "policy_rates", 1), row("instruments", "policy_rates_runner", 24)]
    errors, warnings, _ = cdf.evaluate(rows)
    assert errors == [] and warnings == []


def test_a_stale_runner_fallback_is_an_error_when_its_main_scope_is_also_stale_or_missing():
    errors, _, _ = cdf.evaluate([row("instruments", "policy_rates", 9), row("instruments", "policy_rates_runner", 24)])
    assert any("policy_rates_runner" in e for e in errors)
    errors, _, _ = cdf.evaluate([row("instruments", "policy_rates_runner", 24)])
    assert any("policy_rates_runner" in e for e in errors)
    errors, _, _ = cdf.evaluate([row("instruments", "deposits_runner", 24), row("instruments", "funds_deposits", 1)])
    assert any("deposits_runner" in e for e in errors)          # deposits have no fresh main scope to stand on


def test_the_known_outage_file_explains_each_entry():
    import json
    known = json.loads(cdf.KNOWN_FILE.read_text())
    assert "instruments/tbill_ma" in known and "instruments/deposits_runner" in known
    assert all(isinstance(v, str) and len(v) > 20 for v in known.values())
