from src.engines import deal_confirm


def _deal(**kw):
    base = {"id": "x", "target": "Remedial Health", "deal_type": "equity_funding", "amount": 12000000.0,
            "amount_usd": 12000000.0, "currency": "USD", "headline": "Remedial Health raises $12 million in Series A round"}
    return {**base, **kw}


def test_amount_and_target_in_the_article_confirm_the_record():
    text = ("Remedial Health, the Nigerian pharmacy platform, has raised $12 million in a Series A round led by "
            "Ventures Platform. The round will fund expansion across West Africa this year.")
    assert deal_confirm.confirm(_deal(), text) == {"status": "confirmed", "flags": []}


def test_a_split_round_is_flagged_with_its_sentence():
    text = ("Remedial Health has raised $12 million in a Series A round. The round is made up of $8 million in equity "
            "and $4 million in debt from lenders.")
    out = deal_confirm.confirm(_deal(), text)
    assert out["status"] == "conflict"
    flag = next(f for f in out["flags"] if f["check"] == "split_round")
    assert "$8 million in equity" in flag["quote"]


def test_an_amount_the_article_does_not_give_is_a_conflict():
    text = "Remedial Health raised $3 million to digitise pharmacies in Nigeria."
    out = deal_confirm.confirm(_deal(), text)
    assert [f["check"] for f in out["flags"]] == ["amount_not_in_article"]


def test_a_rounded_headline_figure_matches_a_precise_article_figure():
    text = "Terra Industries has closed a $11.75 million seed round, Terra said on Monday."
    deal = _deal(target="Terra Industries", amount=12000000.0, amount_usd=12000000.0)
    assert deal_confirm.confirm(deal, text)["status"] == "confirmed"


def test_equity_record_whose_article_describes_a_loan_is_flagged():
    text = "Sycamore has issued commercial paper worth N6.89bn. The paper was oversubscribed by 230 percent."
    deal = _deal(target="Sycamore", amount=6890000000.0, amount_usd=4537728.0, currency="NGN")
    out = deal_confirm.confirm(deal, text)
    assert any(f["check"] == "article_describes_debt" for f in out["flags"])


def test_a_company_the_article_never_names_is_flagged():
    out = deal_confirm.confirm(_deal(), "A different startup raised $12 million in a Series A round.")
    assert any(f["check"] == "target_not_named" for f in out["flags"])


def test_an_article_with_no_amount_is_unconfirmed_not_conflicting():
    out = deal_confirm.confirm(_deal(), "Remedial Health said it plans to open new warehouses next year.")
    assert out == {"status": "unconfirmed", "flags": []}


def test_check_deal_marks_an_unreadable_article_and_changes_nothing_else():
    deal = _deal(sources=[{"url": "https://news.example/a", "title": "t"}])
    out = deal_confirm.check_deal(deal, client=None, fetch=lambda item: {"content_status": "blocked"},
                                  resolve=lambda url, client: url)
    assert out["confirmation"]["status"] == "unreadable"
    assert {k: v for k, v in out.items() if k != "confirmation"} == deal


def test_only_live_unreviewed_equity_or_debt_records_need_a_confirmation():
    import re
    from src import hosted_market as hm
    live = _deal(announced="2026-08-01")
    assert hm._needs_confirmation(live, None)
    assert not hm._needs_confirmation({**live, "reviewed_on": "2026-09-01"}, None)
    assert not hm._needs_confirmation({**live, "merged_into": "y"}, None)
    assert not hm._needs_confirmation({**live, "deal_type": "fund_raise"}, None)
    assert not hm._needs_confirmation({**live, "confirmation": {"v": deal_confirm.CONFIRM_VERSION}}, None)
    assert hm._needs_confirmation(live, re.compile("remedial", re.I))
    assert not hm._needs_confirmation(live, re.compile("sycamore", re.I))


def test_a_round_described_as_a_mix_of_debt_and_equity_is_flagged():
    text = ("The health tech startup has raised $12 million in Series A funding, a mix of debt and equity, led by "
            "QED Investors. Remedial Health will use it to expand.")
    out = deal_confirm.confirm(_deal(), text)
    assert out["status"] == "conflict" and [f["check"] for f in out["flags"]] == ["mixed_round"]


def test_a_descriptor_in_front_of_the_company_name_is_not_part_of_the_name():
    text = "Remedial Health, a pharmacy startup, has raised $1 million in pre-seed funding."
    deal = _deal(target="YC-backed Remedial Health", amount=1000000.0, amount_usd=1000000.0)
    assert deal_confirm.confirm(deal, text)["status"] == "confirmed"


def test_an_unreadable_page_does_not_erase_an_earlier_verdict():
    earlier = {"v": 1, "on": "2026-12-16", "status": "confirmed", "flags": []}
    deal = _deal(sources=[{"url": "https://news.example/a", "title": "t"}], confirmation=earlier)
    out = deal_confirm.check_deal(deal, client=None, fetch=lambda item: {"content_status": "blocked"},
                                  resolve=lambda url, client: url)
    assert out["confirmation"] == earlier


def test_an_unreadable_record_is_tried_again_on_a_later_day_only():
    from datetime import date
    from src import hosted_market as hm
    today = date.today().isoformat()
    base = _deal(announced="2026-08-01")
    stale = {**base, "confirmation": {"v": deal_confirm.CONFIRM_VERSION, "on": "2026-01-01", "status": "unreadable"}}
    fresh = {**base, "confirmation": {"v": deal_confirm.CONFIRM_VERSION, "on": today, "status": "unreadable"}}
    assert hm._needs_confirmation(stale, None) and not hm._needs_confirmation(fresh, None)


def test_same_sum_in_another_currency_confirms():
    from src.engines import deal_confirm as dc
    deal = {"deal_type": "debt_financing", "target": "Hysacam", "amount": 24.5e9, "currency": "XOF", "amount_usd": 42.2e6,
            "announced": "2026-03-01"}
    text = "Hysacam has obtained a loan of EUR 37.35 million from a pool of banks in Cameroon. Hysacam collects waste."
    assert dc.confirm(deal, text)["status"] == "confirmed"


def test_two_tranches_that_add_up_to_the_headline_total_confirm():
    deal = _deal(target="Enzi Mobility", amount=3.5e6, amount_usd=3.5e6, headline="Enzi Mobility secures $3.5m deal")
    text = "Enzi Mobility will receive $2.0 million now and a further $1.5 million on delivery of its fleet."
    assert deal_confirm.confirm(deal, text)["status"] == "confirmed"


def test_over_in_the_headline_allows_a_ten_percent_gap():
    deal = _deal(target="Lagare.ma", amount=200000.0, amount_usd=200000.0, headline="Lagare.ma raises over $200,000")
    text = "Lagare.ma closed a seed round of $217,000 from angel investors."
    assert deal_confirm.confirm(deal, text)["status"] == "confirmed"


def test_the_same_gap_without_over_is_still_a_conflict():
    deal = _deal(target="Lagare.ma", amount=200000.0, amount_usd=200000.0, headline="Lagare.ma raises $200,000")
    text = "Lagare.ma closed a seed round of $217,000 from angel investors."
    assert deal_confirm.confirm(deal, text)["status"] == "conflict"


def test_two_unrelated_figures_do_not_confirm_by_chance():
    deal = _deal(amount=12e6, amount_usd=12e6)
    text = "Remedial Health raised $3 million. A separate fund closed at $5 million."
    assert deal_confirm.confirm(deal, text)["status"] == "conflict"
