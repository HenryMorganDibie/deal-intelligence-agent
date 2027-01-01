import importlib.util
from datetime import date
from pathlib import Path

_spec = importlib.util.spec_from_file_location("check_country_sources", Path(__file__).resolve().parents[1] / "scripts" / "check_country_sources.py")
ccs = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(ccs)

OK = {"imf_outlook.json": "2026-11-24", "country_indicators.json": "2027-01-01", "country_debt.json": "2026-12-26"}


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
