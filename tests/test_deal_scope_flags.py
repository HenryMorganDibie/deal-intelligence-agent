"""Three kinds of record the project development register counted as financings and that are not: an arrears bond, a
pool of blended capital and a ceiling per institution. The confirmation pass flags them from the article's own sentence and
the review excludes them once that sentence is stored. Nothing is hand edited."""
from src.engines import deal_confirm, deal_quality


def _deal(**kw):
    base = {"id": "x", "target": "NBET", "deal_type": "debt_financing", "amount": 501000000000.0, "amount_usd": 330000000.0,
            "currency": "NGN", "headline": "NBET raises N501bn in first tranche of N4trn power sector bond"}
    return {**base, **kw}


def test_a_bond_that_settles_arrears_is_flagged_with_its_sentence():
    text = ("NBET has completed the first tranche of its N4 trillion Power Sector Bond Programme. The inaugural bond issue "
            "totaled N501.021 billion, made up of N300 billion sold to the market and N201.021 billion issued to generation "
            "companies under settlement agreements.")
    out = deal_confirm.confirm(_deal(), text)
    flag = next(f for f in out["flags"] if f["check"] == "refinancing_arrears")
    assert "settlement agreements" in flag["quote"]


def test_arrears_wording_that_does_not_carry_the_amount_is_not_flagged():
    text = ("Acme Power raised $40 million in a senior loan to build a 30 MW plant. Separately, the utility has been criticised "
            "over arrears owed to suppliers.")
    deal = _deal(target="Acme Power", amount=40000000.0, amount_usd=40000000.0, currency="USD", headline="Acme Power raises $40m loan")
    assert not any(f["check"] == "refinancing_arrears" for f in deal_confirm.confirm(deal, text)["flags"])


def test_a_ceiling_for_each_institution_is_flagged_when_it_is_not_the_stored_total():
    text = ("Afreximbank and DBSA have signed a Joint Project Preparation Facility Framework Agreement. Each institution will be "
            "able to contribute up to US$10 million to prepare infrastructure projects.")
    deal = _deal(target="DBSA", amount=20000000.0, amount_usd=20000000.0, currency="USD",
                 headline="Afreximbank and DBSA Sign $20 Million Facility to Prepare Infrastructure Projects")
    out = deal_confirm.confirm(deal, text)
    assert any(f["check"] == "ceiling_not_commitment" for f in out["flags"])


def test_a_ticket_size_per_company_is_not_a_ceiling_per_party():
    text = ("Acme Fund has closed a $100 million fund. The fund will invest up to $5 million in each portfolio company.")
    deal = _deal(target="Acme Fund", deal_type="fund_raise", amount=100000000.0, amount_usd=100000000.0, currency="USD",
                 headline="Acme Fund closes $100m fund")
    assert not any(f["check"] == "ceiling_not_commitment" for f in deal_confirm.confirm(deal, text)["flags"])


def test_a_total_of_blended_capital_is_flagged():
    text = "The initiative secured a total of $250 million in blended capital to expand clean energy access across Africa."
    deal = _deal(target="Acumen", deal_type="fund_raise", amount=250000000.0, amount_usd=250000000.0, currency="USD",
                 headline="Acumen raises $250m for solar energy")
    assert any(f["check"] == "pooled_capital_total" for f in deal_confirm.confirm(deal, text)["flags"])


def test_review_excludes_a_record_whose_confirmation_carries_the_sentence():
    flag = {"check": "refinancing_arrears", "quote": "issued to generation companies under settlement agreements", "detail": "x"}
    out = deal_quality.review(_deal(confirmation={"status": "conflict", "flags": [flag]}))
    assert out and out["excluded"].startswith("reviewed:") and "refinancing" in out["excluded"]


def test_review_ignores_a_flag_with_no_sentence():
    flag = {"check": "refinancing_arrears", "quote": "", "detail": "x"}
    out = deal_quality.review(_deal(confirmation={"status": "conflict", "flags": [flag]}))
    assert not (out and out.get("excluded"))


def test_an_ordinary_loan_stands():
    text = "Acme Power raised $40 million in a senior loan to build a 30 MW plant."
    deal = _deal(target="Acme Power", amount=40000000.0, amount_usd=40000000.0, currency="USD", headline="Acme Power raises $40m loan")
    out = deal_confirm.confirm(deal, text)
    assert out == {"status": "confirmed", "flags": []}
    assert not (deal_quality.review({**deal, "confirmation": out}) or {}).get("excluded")
