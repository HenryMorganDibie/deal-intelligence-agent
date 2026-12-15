from src.engines import deal_quality, deals

DPI = {"id": "a", "announced": "2026-10-26", "deal_type": "fund_raise", "target": "DPI", "amount_usd": 112e6,
       "country": "EG", "countries": ["EG"], "sector": "fintech", "stage": "completed",
       "headline": "DPI closes $112 million Nclude fund with 93% of capital from Africa"}
NCLUDE = {"id": "b", "announced": "2026-10-27", "deal_type": "equity_funding", "target": "Nclude Fund", "amount_usd": 112e6,
          "country": "EG", "countries": ["EG"], "sector": "fintech", "stage": "completed",
          "headline": "DPI Venture Capital’s Nclude Fund raises over $112M to drive financial inclusion in Africa"}


def test_a_fund_raising_money_is_a_fund_raise_not_an_equity_round():
    assert deal_quality.review(NCLUDE) == {"deal_type": "fund_raise"}
    assert deals.reclassify(NCLUDE) == {"deal_type": "fund_raise"}


def test_a_company_raising_a_round_is_left_alone():
    company = {**NCLUDE, "target": "Bokra", "headline": "Egyptian fintech Bokra raises $7.4 million in pre-Series A"}
    assert deal_quality.review(company) is None


def test_the_manager_and_fund_reports_of_one_close_are_one_deal():
    fixed = {**NCLUDE, **deal_quality.review(NCLUDE)}
    assert deals.same_transaction(DPI, fixed)


def test_another_house_with_the_same_amount_is_a_different_deal():
    other = {**DPI, "id": "c", "target": "Other Capital", "headline": "Other Capital closes $112 million Sahel fund"}
    fixed = {**NCLUDE, **deal_quality.review(NCLUDE)}
    assert not deals.same_transaction(other, fixed)


def test_amounts_that_differ_or_reports_weeks_apart_are_not_merged_without_a_stage():
    fixed = {**NCLUDE, **deal_quality.review(NCLUDE)}
    assert not deals.same_transaction(DPI, {**fixed, "amount_usd": 95e6})
    assert not deals.same_transaction(DPI, {**fixed, "announced": "2026-12-01"})


def test_the_record_that_absorbs_a_duplicate_gains_its_sources():
    from src import hosted_market as hm
    keep = {**DPI, "sources": [{"url": "https://a.example/1", "publisher": "A"}]}
    dupe = {**NCLUDE, "sources": [{"url": "https://b.example/2", "publisher": "B"}, {"url": "https://a.example/1", "publisher": "A"}]}
    out = hm._reclassify_stored({"a": keep, "b": dupe}, {})
    assert out["b"]["merged_into"] == "a" and out["b"]["deal_type"] == "fund_raise"
    assert [s["url"] for s in out["a"]["sources"]] == ["https://a.example/1", "https://b.example/2"]
