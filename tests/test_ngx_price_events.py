"""Price events in NGX closes that trading alone cannot explain: what counts, how it is sorted, what is left out."""
from datetime import date, timedelta

import pytest

from src.engines import ngx_price_events as pe


def series(start, closes):
    """Consecutive weekdays from `start`."""
    out, d = [], start
    for c in closes:
        while d.weekday() >= 5:
            d += timedelta(days=1)
        out.append((d, c))
        d += timedelta(days=1)
    return out


MON = date(2024, 1, 1) + timedelta(days=0)     # a Monday


def test_a_move_within_the_daily_limit_is_not_an_event():
    assert pe.find_events("X", series(MON, [10, 11, 9.9, 10.89, 9.8])) == []


def test_a_lasting_halving_is_a_candidate_on_the_clean_factor():
    ev = pe.find_events("X", series(MON, [10, 10, 10, 5, 5, 5.1, 5, 5]))
    assert len(ev) == 1
    e = ev[0]
    assert (e.kind, e.clean_factor, round(e.ratio, 2), e.trading_days) == ("lasting", 0.5, 0.5, 1)


def test_a_spike_that_goes_back_is_a_print_error_not_a_candidate():
    ev = pe.find_events("X", series(MON, [10, 10, 14, 10, 10, 10]))
    assert [e.kind for e in ev] == ["reverts"] and ev[0].clean_factor is None


def test_a_dislocation_that_reverts_within_three_days_counts_as_reverting():
    ev = pe.find_events("X", series(MON, [10, 10, 14, 13, 12, 10.2, 10, 10]))
    assert [e.kind for e in ev] == ["reverts"]


def test_the_newest_close_cannot_be_sorted_yet():
    ev = pe.find_events("X", series(MON, [10, 10, 10, 5]))
    assert [e.kind for e in ev] == ["last_point"]


def test_a_weekend_gap_allows_one_trading_day_not_three():
    # Friday close to Monday close is one trading day: a 12% fall is beyond the limit.
    assert pe.weekdays_between(date(2024, 1, 5), date(2024, 1, 8)) == 1
    assert pe.beyond_limit(0.88, 1)


def test_a_gap_in_the_data_widens_the_allowance():
    # Five missing weekdays: 0.9 ** 5 is 0.59, so a fall to 0.65 over them is within the limit.
    pts = [(date(2024, 1, 1), 10.0), (date(2024, 1, 8), 6.5), (date(2024, 1, 9), 6.5), (date(2024, 1, 10), 6.5),
           (date(2024, 1, 11), 6.5), (date(2024, 1, 12), 6.5)]
    assert pe.find_events("X", pts) == []


def test_a_lasting_move_off_every_clean_factor_is_unexplained():
    ev = pe.find_events("X", series(MON, [10, 10, 10, 7.2, 7.2, 7.2, 7.2, 7.2]))
    assert ev[0].kind == "lasting" and ev[0].clean_factor is None


@pytest.mark.parametrize("ratio,factor", [(0.8, 0.8), (0.79, 0.8), (0.667, 2 / 3), (0.25, 0.25), (5.0, 5.0), (4.95, 5.0)])
def test_clean_factors_are_found_with_tolerance(ratio, factor):
    assert pe.clean_factor(ratio) == pytest.approx(factor)


@pytest.mark.parametrize("ratio", [0.7, 0.55, 1.5, 2.5, 0.12, 0.775, 4.85])
def test_ratios_between_the_factors_match_nothing(ratio):
    assert pe.clean_factor(ratio) is None


def test_unsorted_and_non_positive_points_are_handled():
    pts = list(reversed(series(MON, [10, 10, 10, 5, 5, 5, 5, 5]))) + [(date(2024, 2, 1), 0.0), (date(2024, 2, 2), None)]
    assert [e.kind for e in pe.find_events("x", pts)] == ["lasting"]


@pytest.mark.parametrize("symbol,equity", [
    ("ZENITHBANK", True), ("GOLDBREW", True), ("GOLDINSURE", True), ("JAPAULGOLD", True), ("CUTIX", True),
    ("FGS202766", False), ("DIF2032S1TB", False), ("FG162029S1", False), ("FGSUK2027S3", False), ("TAJSUKS1", False),
    ("NEWGOLD", False), ("VSPBONDETF", False), ("GREENWETF", False), ("MERGROWTH", False), ("UPDCREIT", False),
    ("VETGOODS", False), ("VETGRIF30", False), ("VETBANK", False),
    ("", False), (None, False)])
def test_only_ordinary_shares_are_equities(symbol, equity):
    assert pe.is_equity_symbol(symbol) is equity


def test_the_summary_reports_the_control_group_rate_beside_the_lasting_rate():
    ev = (pe.find_events("A", series(MON, [10, 10, 10, 5, 5, 5, 5, 5])) +
          pe.find_events("B", series(MON, [10, 10, 14, 10, 10, 10])) +
          pe.find_events("C", series(MON, [10, 10, 10, 7.2, 7.2, 7.2, 7.2, 7.2])))
    s = pe.summarise(ev)
    assert (s["events"], s["lasting"], s["reverts"], s["lasting_on_clean_factor"]) == (3, 2, 1, 1)
    assert s["clean_factor_rate_lasting"] == 0.5 and s["clean_factor_rate_control_reverts"] == 0.0


# Real cases from NGX's daily price lists (previous close, reference price PCLOSE, close, weekdays between).
@pytest.mark.parametrize("prev,ref,close,days,factor", [
    (7.50, 6.85, 6.30, 1, 0.9133),          # UBA 3 Apr 2019: N0.65 dividend taken off the reference
    (5.13, 3.08, 3.38, 1, 0.6004),          # CILEASING 5 Jan 2024: 2 for 3 bonus, then closed limit-up
    (96.0, 15.6, 17.1, 1, 0.1625),          # VFDGROUP 23 Apr 2025: 5 for 1 bonus
    (7.70, 77.0, 76.0, 14, 10.0),           # STERLINGNG 12 Oct 2026: 1 for 10 reconstruction after a suspension
])
def test_an_ex_entitlement_day_is_the_exchange_adjusting_its_own_reference(prev, ref, close, days, factor):
    r = pe.check_against_reference(prev, ref, close, days)
    assert r.kind == "entitlement_adjustment" and r.adjustment == pytest.approx(factor, abs=1e-4)


@pytest.mark.parametrize("prev,ref,close,days", [
    (11.0, 11.0, 9.15, 1),                  # IMG 10 Jun 2022: reference left alone, close 17% lower
    (258.0, 258.0, 198.65, 2),              # NAHCO 4 May 2026: after a holiday, still 23% lower
    (7.21, 7.21, 15.71, 3),                 # a print error
])
def test_a_break_of_the_limit_with_the_reference_left_alone_is_the_case_to_explain(prev, ref, close, days):
    assert pe.check_against_reference(prev, ref, close, days).kind == "unadjusted_beyond_limit"


def test_an_adjusted_reference_does_not_excuse_a_close_that_still_breaks_the_limit():
    assert pe.check_against_reference(10.0, 9.0, 7.0).kind == "adjusted_beyond_limit"


def test_ordinary_trading_with_the_reference_left_alone_is_within_the_limit():
    r = pe.check_against_reference(10.0, 10.0, 10.5)
    assert (r.kind, r.adjustment) == ("within_limit", 1.0)


def test_a_reference_within_half_a_percent_counts_as_left_alone():
    assert pe.check_against_reference(10.0, 10.04, 10.0).kind == "within_limit"


def test_a_check_against_a_non_positive_price_is_refused():
    with pytest.raises(ValueError):
        pe.check_against_reference(10.0, 0.0, 9.0)


def test_review_names_a_listing_that_breaks_the_limit_but_looks_like_a_share():
    assert pe.review_symbols({"NEWBOND": 30, "ZENITHBANK": 5, "FGS2020S3": 11},
                             {"NEWBOND": 300, "ZENITHBANK": 2824, "FGS2020S3": 104}) == ["NEWBOND"]
