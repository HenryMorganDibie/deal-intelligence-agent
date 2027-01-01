import importlib.util
from datetime import date
from pathlib import Path

_spec = importlib.util.spec_from_file_location("check_country_sources", Path(__file__).resolve().parents[1] / "scripts" / "check_country_sources.py")
ccs = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(ccs)

OK = {"imf_outlook.json": "2026-11-24", "world_bank_regional_outlook.json": "2026-10-06", "country_indicators.json": "2027-01-01", "country_debt.json": "2026-12-26"}


def test_the_files_as_they_stand_on_1_january_2027_pass():
    assert ccs.evaluate(OK, date(2027, 1, 1)) == []


def test_release_boundaries():
    assert ccs.latest_imf_release_boundary(date(2027, 1, 1)) == date(2026, 10, 20)
    assert ccs.latest_imf_release_boundary(date(2027, 4, 19)) == date(2026, 10, 20)
    assert ccs.latest_imf_release_boundary(date(2027, 4, 20)) == date(2027, 4, 20)
    assert ccs.latest_imf_release_boundary(date(2027, 10, 25)) == date(2027, 10, 20)


def test_imf_grace_then_failure_when_the_new_outlook_is_not_picked_up():
    old = {**OK, "country_indicators.json": "2027-05-01", "country_debt.json": "2027-05-01"}
    assert ccs.evaluate(old, date(2027, 4, 25)) == []                      # inside the 14 days of grace
    problems = ccs.evaluate(old, date(2027, 5, 4))
    assert len(problems) == 1 and "imf_outlook.json" in problems[0]
    assert ccs.evaluate({**old, "imf_outlook.json": "2027-04-28"}, date(2027, 5, 4)) == []   # refreshed after the release


def test_a_stopped_monthly_refresh_and_an_unreadable_date_fail():
    stale = {**OK, "country_debt.json": "2026-11-01"}
    assert any("country_debt.json" in p for p in ccs.evaluate(stale, date(2027, 1, 1)))
    assert any("no readable" in p for p in ccs.evaluate({**OK, "imf_outlook.json": None}, date(2027, 1, 1)))
    assert ccs.evaluate({**OK, "country_debt.json": "2026-11-17"}, date(2027, 1, 1)) == []   # 45 days is allowed


def test_the_regional_world_bank_file_is_overdue_after_210_days():
    fresh = {**OK, "imf_outlook.json": "2027-04-28", "country_indicators.json": "2027-04-29", "country_debt.json": "2027-04-29"}
    assert ccs.evaluate(fresh, date(2027, 4, 30)) == []                    # 206 days, the April edition is not out yet
    old = {**OK, "imf_outlook.json": "2027-04-28", "country_indicators.json": "2027-05-01", "country_debt.json": "2027-05-01"}
    problems = ccs.evaluate(old, date(2027, 5, 6))                          # 212 days
    assert len(problems) == 1 and "world_bank_regional_outlook.json" in problems[0]
    assert ccs.evaluate({**old, "world_bank_regional_outlook.json": "2027-04-07"}, date(2027, 5, 6)) == []
    assert any("no readable" in p for p in ccs.evaluate({**OK, "world_bank_regional_outlook.json": None}, date(2027, 1, 1)))
