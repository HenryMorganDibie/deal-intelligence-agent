"""Corporate actions on African shares: what an exchange's data proves, what a source adds, how a rights issue finds its deal."""
from datetime import date

import pytest

from src.engines import corporate_actions as ca

D = date


def action(**kw):
    """UBA's ex-dividend day on NGX, 3 April 2019: reference 6.85 against a previous close of 7.50."""
    base = dict(exchange="ngx", symbol="UBA", country="NG", effective_date=D(2019, 4, 3), previous_day=D(2019, 4, 2),
                prev_close=7.50, reference=6.85, close=6.30, currency="NGN")
    base.update(kw)
    return ca.CorporateAction(**base)


SRC = {"url": "https://nairametrics.com/2019/04/25/uba-shareholders-unanimously-approve-n29-9bn-dividend-payment/",
       "title": "UBA shareholders approve dividend", "publisher": "Nairametrics", "date": "2019-04-25"}


def from_notice(**kw):
    """A row that exists only because a named source reports it, on an exchange that publishes no reference price."""
    base = dict(exchange="brvm", symbol="SNTS", country="SN", effective_date=D(2024, 6, 3), currency="XOF",
                evidence="notice", action_type="cash_dividend", cash_per_share=1500.0, sources=[
                    {"url": "https://www.brvm.org/fr/avis/example", "title": "Avis de paiement de dividende"}])
    base.update(kw)
    return ca.CorporateAction(**base)


# ── finding the days ───────────────────────────────────────────

def test_a_day_whose_reference_is_not_the_previous_close_is_an_adjustment():
    days = [(D(2019, 4, 1), 7.50, 7.50), (D(2019, 4, 2), 7.50, 7.50), (D(2019, 4, 3), 6.30, 6.85)]
    rows = ca.adjustments_from_lists("NGX", "uba", "ng", "NGN", days)
    assert len(rows) == 1
    r = rows[0]
    assert (r.exchange, r.symbol, r.country, r.effective_date, r.previous_day, r.prev_close, r.reference, r.close) == (
        "ngx", "UBA", "NG", D(2019, 4, 3), D(2019, 4, 2), 7.50, 6.85, 6.30)
    assert (r.evidence, r.action_type, r.sources) == ("exchange_reference", "unclassified", [])
    assert r.adjustment == pytest.approx(0.913333, abs=1e-6)


def test_ordinary_days_and_sub_tick_differences_are_not_adjustments():
    days = [(D(2024, 1, 1), 10.0, 10.0), (D(2024, 1, 2), 10.5, 10.0), (D(2024, 1, 3), 10.5, 10.504)]
    assert ca.adjustments_from_lists("ngx", "X", "NG", None, days) == []


def test_one_tick_is_found_so_a_small_dividend_is_not_missed():
    days = [(D(2024, 1, 1), 20.0, 20.0), (D(2024, 1, 2), 19.9, 19.95)]
    assert [r.reference for r in ca.adjustments_from_lists("ngx", "X", "NG", None, days)] == [19.95]


def test_input_order_does_not_matter_and_days_without_a_close_are_skipped():
    days = [(D(2024, 1, 3), 6.0, 10.0), (D(2024, 1, 1), 10.0, 10.0), (D(2024, 1, 2), None, 10.0), (D(2024, 1, 4), 0, 6.0)]
    assert ca.adjustments_from_lists("ngx", "X", "NG", None, days) == []
    rows = ca.adjustments_from_lists("ngx", "X", "NG", None, [(D(2024, 1, 3), 6.0, 5.0), (D(2024, 1, 1), 10.0, 10.0)])
    assert [(r.previous_day, r.effective_date) for r in rows] == [(D(2024, 1, 1), D(2024, 1, 3))]


def test_an_action_after_a_suspension_is_dated_by_the_first_list_that_shows_it():
    # STERLINGNG: suspended from 23 Sep 2026, relisted 7 Oct, first stored list after the gap is 12 Oct.
    days = [(D(2026, 9, 22), 7.70, 7.70), (D(2026, 10, 12), 76.0, 77.0)]
    r = ca.adjustments_from_lists("ngx", "STERLINGNG", "NG", "NGN", days)[0]
    assert (r.previous_day, r.effective_date, r.adjustment) == (D(2026, 9, 22), D(2026, 10, 12), 10.0)


def test_a_two_for_three_bonus_leaves_the_exchange_factor_not_a_guess():
    days = [(D(2024, 1, 4), 5.13, 5.13), (D(2024, 1, 5), 3.38, 3.08)]
    r = ca.adjustments_from_lists("ngx", "CILEASING", "NG", "NGN", days)[0]
    assert r.adjustment == pytest.approx(0.600390, abs=1e-6) and r.action_type == "unclassified"


# ── what a row may claim ───────────────────────────────────────

def test_a_row_from_the_exchange_data_alone_is_valid_and_unclassified():
    assert ca.problems(action()) == []


def test_the_exchange_data_alone_cannot_name_the_type():
    assert ca.problems(action(action_type="cash_dividend")) != []
    assert ca.problems(action(sources=[SRC])) != []


def test_a_named_source_and_a_type_go_together():
    ok = action(evidence="press_report", action_type="cash_dividend", cash_per_share=0.65, sources=[SRC],
                qualification_date=D(2019, 4, 2))
    assert ca.problems(ok) == []
    assert ca.problems(action(evidence="notice", action_type="unclassified", sources=[SRC])) != []
    assert ca.problems(action(evidence="notice", action_type="bonus", sources=[])) != []


def test_an_exchange_without_a_reference_price_still_has_rows_from_named_sources():
    assert ca.problems(from_notice()) == []
    assert from_notice().adjustment is None


def test_a_row_for_the_brvm_carries_the_issuers_country_not_the_exchanges():
    r = from_notice(symbol="ORAC", country="CI")
    assert (r.exchange, r.country) == ("brvm", "CI") and ca.problems(r) == []


def test_an_exchange_reference_row_needs_the_reference_and_the_day_before():
    assert ca.problems(action(reference=None)) != []
    assert ca.problems(action(previous_day=None)) != []


@pytest.mark.parametrize("change", [
    dict(action_type="dividend"),                                    # not a known type
    dict(evidence="verified"),                                       # evidence is graded, never "verified"
    dict(reference=7.50),                                            # nothing adjusted
    dict(previous_day=D(2019, 4, 3)),                                # previous day not before the effective day
    dict(qualification_date=D(2019, 4, 3)),                          # record date not before the ex-day
    dict(ratio_new=1),                                               # a ratio needs both numbers
    dict(ratio_new=0, ratio_held=10),
    dict(deal_id="7cdc61ca715dd591"),                                # only a rights issue links to a deal
    dict(prev_close=0.0),
    dict(exchange="NGX"),                                            # codes are lower case
    dict(exchange=""),
    dict(country="Nigeria"),
    dict(currency="naira"),
    dict(symbol=""),
])
def test_rows_that_the_table_would_refuse(change):
    assert ca.problems(action(**change)) != []


def test_a_cash_amount_needs_a_currency_and_an_amount_above_zero():
    assert ca.problems(from_notice(currency=None)) != []
    assert ca.problems(from_notice(cash_per_share=0.0)) != []


def test_a_source_needs_an_https_url():
    bad = from_notice(sources=[{"url": "http://example.com/a"}])
    assert ca.problems(bad) != []


def test_a_notice_row_with_a_reference_equal_to_the_previous_close_is_refused():
    assert ca.problems(from_notice(prev_close=10.0, reference=10.0)) != []


def test_a_rights_issue_may_carry_a_deal_link():
    r = action(evidence="notice", action_type="rights", ratio_new=2, ratio_held=3, sources=[SRC], deal_id="7cdc61ca715dd591")
    assert ca.problems(r) == []


# ── raising evidence ───────────────────────────────────────────

def test_a_source_raises_an_exchange_row_and_fills_the_type_and_terms():
    sourced = action(evidence="press_report", action_type="cash_dividend", cash_per_share=0.65, sources=[SRC],
                     qualification_date=D(2019, 4, 2), terms="N0.65 final dividend for 2018")
    m = ca.merge(action(), sourced)
    assert (m.evidence, m.action_type, m.cash_per_share, m.qualification_date) == (
        "press_report", "cash_dividend", 0.65, D(2019, 4, 2))
    assert m.sources == [SRC] and m.reference == 6.85 and ca.problems(m) == []


def test_a_rescan_never_lowers_evidence_or_blanks_the_type():
    sourced = action(evidence="notice", action_type="cash_dividend", cash_per_share=0.65, sources=[SRC])
    m = ca.merge(sourced, action())
    assert (m.evidence, m.action_type, m.cash_per_share) == ("notice", "cash_dividend", 0.65)
    assert m.sources == [SRC] and ca.problems(m) == []


def test_the_same_source_is_kept_once():
    a = action(evidence="press_report", action_type="bonus", sources=[SRC])
    b = action(evidence="notice", action_type="bonus", sources=[dict(SRC), {"url": "https://doclib.ngxgroup.com/x.pdf"}])
    assert [s["url"] for s in ca.merge(a, b).sources] == [SRC["url"], "https://doclib.ngxgroup.com/x.pdf"]


@pytest.mark.parametrize("other", [dict(effective_date=D(2019, 4, 4)), dict(exchange="jse"), dict(symbol="GTCO")])
def test_rows_for_different_shares_or_days_are_not_merged(other):
    with pytest.raises(ValueError):
        ca.merge(action(), action(**other))


# ── to and from the table ──────────────────────────────────────

def test_a_row_survives_the_trip_to_json_and_back():
    a = action(evidence="press_report", action_type="cash_dividend", cash_per_share=0.65, sources=[SRC],
               qualification_date=D(2019, 4, 2), terms="N0.65 final dividend")
    row = ca.to_row(a)
    assert row["effective_date"] == "2019-04-03" and row["qualification_date"] == "2019-04-02"
    assert isinstance(row["sources"], list) and row["sources"][0]["url"] == SRC["url"]
    assert ca.from_row(row) == a


def test_a_row_read_back_from_the_table_ignores_the_columns_the_database_adds():
    row = ca.to_row(action())
    row.update(id=7, adjustment="0.913333", created_at="2026-12-30T00:00:00Z", prev_close="7.50", reference="6.85")
    assert ca.from_row(row) == action()


# ── a rights issue and its deal ────────────────────────────────

def key(name):
    return name.lower().replace(" plc", "").strip()


def deal(i, target, country="NG", dtype="equity_funding", announced="2024-03-01", **data):
    return {"id": i, "announced": announced, "deal_type": dtype, "country": country, "data": {"target": target, **data}}


def rights(**kw):
    base = dict(symbol="ABCTRANS", company="ABC Transport Plc", action_type="rights", evidence="notice", sources=[SRC],
                ratio_new=68, ratio_held=100, effective_date=D(2021, 12, 1), previous_day=D(2021, 11, 30),
                qualification_date=D(2021, 11, 30), prev_close=0.6, reference=0.45)
    base.update(kw)
    return action(**base)


def test_a_rights_issue_finds_the_same_company_raise_near_its_dates():
    deals = [deal("a", "ABC Transport", announced="2021-03-10"), deal("b", "Other Co", announced="2021-03-10")]
    assert ca.rights_deal_candidates(rights(), deals, key) == ["a"]


def test_a_rights_issue_elsewhere_in_africa_matches_deals_in_its_own_country():
    r = rights(exchange="jse", country="ZA", currency="ZAR")
    deals = [deal("za", "ABC Transport", country="ZA", announced="2021-03-10"),
             deal("ng", "ABC Transport", country="NG", announced="2021-03-10")]
    assert ca.rights_deal_candidates(r, deals, key) == ["za"]


@pytest.mark.parametrize("change", [
    dict(country="US"),                       # a name alone has linked a US firm to a Nigerian one before
    dict(dtype="acquisition"),                # a sale of a company is not a rights issue
    dict(announced="2019-01-01"),             # too early
    dict(announced="2022-06-01"),             # too late
    dict(excluded="not a deal"),              # screened out
    dict(merged_into="x"),                    # merged away
])
def test_a_deal_outside_the_rule_is_not_a_candidate(change):
    kw = dict(announced="2021-03-10")
    kw.update(change)
    assert ca.rights_deal_candidates(rights(), [deal("a", "ABC Transport", **kw)], key) == []


def test_only_a_rights_issue_looks_for_a_deal_and_two_candidates_are_both_returned():
    deals = [deal("a", "ABC Transport", announced="2021-03-10"), deal("b", "ABC Transport", announced="2021-05-10")]
    assert ca.rights_deal_candidates(rights(), deals, key) == ["a", "b"]
    assert ca.rights_deal_candidates(action(company="ABC Transport Plc"), deals, key) == []


# ── days the comparison cannot be trusted ───────────────────────

def _on(day, symbol):
    return action(symbol=symbol, effective_date=day)


def test_a_day_with_a_large_share_of_the_board_adjusted_is_a_gap_not_a_set_of_events():
    gap = D(2024, 1, 18)
    found = [_on(gap, f"S{i}") for i in range(40)] + [_on(D(2024, 2, 5), "REAL")]
    kept, gaps = ca.split_gap_days(found, {gap: 130, D(2024, 2, 5): 131})
    assert gaps == {gap: 40}
    assert [a.symbol for a in kept] == ["REAL"]


def test_a_few_adjusted_shares_on_a_normal_day_are_kept():
    day = D(2024, 3, 4)
    kept, gaps = ca.split_gap_days([_on(day, "A"), _on(day, "B"), _on(day, "C")], {day: 130})
    assert len(kept) == 3 and gaps == {}


def test_a_day_with_no_count_of_shares_compared_is_not_called_a_gap():
    day = D(2024, 3, 4)
    kept, gaps = ca.split_gap_days([_on(day, "A")], {})
    assert len(kept) == 1 and gaps == {}


# ── rows whose previous close is far away ───────────────────────

def test_a_row_compared_with_a_close_weeks_earlier_is_held_not_kept():
    near = action(symbol="NEAR", previous_day=D(2024, 4, 19), effective_date=D(2024, 4, 22))
    far = action(symbol="TRANSCORP", previous_day=D(2024, 10, 9), effective_date=D(2024, 10, 28))
    kept, held = ca.hold_long_gaps([near, far])
    assert [a.symbol for a in kept] == ["NEAR"] and [a.symbol for a in held] == ["TRANSCORP"]


def test_a_week_over_a_holiday_weekend_is_still_kept():
    easter = action(previous_day=D(2024, 3, 27), effective_date=D(2024, 4, 3))
    assert ca.hold_long_gaps([easter])[0] == [easter]
    assert ca.hold_long_gaps([easter], max_days=6)[1] == [easter]


def test_a_row_without_a_previous_day_is_kept_because_nothing_shows_a_gap():
    notice = action(evidence="notice", action_type="bonus", sources=[SRC], reference=None, previous_day=None,
                    prev_close=None, close=None)
    assert ca.hold_long_gaps([notice])[0] == [notice]


# ── days and rows the lists cannot support ──────────────────────

def test_a_crowded_day_is_set_aside_whatever_share_of_the_board_it_is():
    crowd = [action(symbol=f"S{i}", effective_date=D(2023, 2, 21)) for i in range(10)]
    normal = [action(symbol=f"N{i}", effective_date=D(2023, 3, 1)) for i in range(6)]
    kept, crowded = ca.split_crowded_days(crowd + normal)
    assert crowded == {D(2023, 2, 21): 10} and [a.symbol for a in kept] == [f"N{i}" for i in range(6)]


def test_nine_shares_on_one_day_are_kept():
    nine = [action(symbol=f"S{i}") for i in range(9)]
    assert ca.split_crowded_days(nine) == (nine, {})


def test_the_crowded_day_limit_can_be_changed():
    three = [action(symbol=f"S{i}") for i in range(3)]
    assert ca.split_crowded_days(three, limit=3)[0] == []


def test_a_reference_above_the_previous_close_is_set_aside_not_called_an_action():
    down = action(symbol="DOWN")
    up = action(symbol="UP", prev_close=11200.6, reference=12320.6)
    kept, raised = ca.split_raised_references([down, up])
    assert kept == [down] and raised == [up]


def test_a_row_without_prices_is_not_called_raised():
    notice = action(evidence="notice", action_type="bonus", sources=[SRC], reference=None, previous_day=None,
                    prev_close=None, close=None)
    assert ca.split_raised_references([notice]) == ([notice], [])
