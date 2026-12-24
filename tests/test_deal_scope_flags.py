"""Three kinds of record the project development register counted as financings and that are not: an arrears bond, a
pool of blended capital and a ceiling per institution. The confirmation pass flags them from the article's own sentence and
the review excludes them once that sentence is stored. Nothing is hand edited."""
import pytest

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
    out = deal_quality.review(_deal(headline="Acme Power raises N40bn in a bond to build a plant", target="Acme Power",
                                    confirmation={"status": "conflict", "flags": [flag]}))
    assert not (out and out.get("excluded"))


def test_an_ordinary_loan_stands():
    text = "Acme Power raised $40 million in a senior loan to build a 30 MW plant."
    deal = _deal(target="Acme Power", amount=40000000.0, amount_usd=40000000.0, currency="USD", headline="Acme Power raises $40m loan")
    out = deal_confirm.confirm(deal, text)
    assert out == {"status": "confirmed", "flags": []}
    assert not (deal_quality.review({**deal, "confirmation": out}) or {}).get("excluded")


# ---- a page that does not discuss the record is unreadable, never a conflict -------------------------------------
BOILERPLATE = ("Get breaking news, exclusive stories, and live updates delivered straight to your phone. Join thousands of "
               "readers already following us on Whatsapp Channel and Telegram. Get live updates and exclusive stories "
               "delivered straight to your phone. 2027: Catholic Bishop urges Nigerians to reject vote-buying in the polls.")


def _checked(deal, text):
    return deal_confirm.check_deal({**deal, "sources": [{"url": "https://news.example/a", "title": "t"}]}, client=None,
                                   fetch=lambda item: {"content_status": "article_text_retrieved", "content_text": text,
                                                       "content_url": "https://news.example/a"},
                                   resolve=lambda url, client: url)


def test_a_boilerplate_page_is_unreadable_not_a_conflict():
    out = _checked(_deal(), BOILERPLATE)
    assert out["confirmation"]["status"] == "unreadable" and out["confirmation"]["flags"] == []


def test_a_stale_conflict_from_an_older_version_is_cleared_by_a_boilerplate_page():
    stale = {"v": 5, "on": "2026-12-16", "status": "conflict",
             "flags": [{"check": "target_not_named", "detail": "x", "quote": ""}]}
    out = _checked(_deal(confirmation=stale), BOILERPLATE)
    assert out["confirmation"]["status"] == "unreadable" and out["confirmation"]["flags"] == []


def test_a_current_version_conflict_is_kept_when_a_later_page_is_boilerplate():
    kept = {"v": deal_confirm.CONFIRM_VERSION, "on": "2026-12-20", "status": "conflict",
            "flags": [{"check": "split_round", "detail": "x", "quote": "$8 million in equity and $4 million in debt"}]}
    out = _checked(_deal(confirmation=kept), BOILERPLATE)
    assert out["confirmation"] == kept


def test_a_page_that_names_the_company_but_not_the_amount_still_flags():
    text = ("NBET said on Tuesday that it will publish the schedule for its power sector programme next month, and that the "
            "company expects generation partners to confirm participation before the end of the quarter. A first payment "
            "of N2.7 billion was made to one generator. " * 2)
    out = _checked(_deal(), text)
    assert out["confirmation"]["status"] == "conflict"
    assert any(f["check"] == "amount_not_in_article" for f in out["confirmation"]["flags"])


def test_a_page_that_gives_the_amount_without_naming_the_company_is_still_compared():
    text = ("The inaugural bond issue totaled N501 billion and was oversubscribed by institutional investors, the issuer said. "
            "The seven year notes carry a fixed coupon and are guaranteed by the federal government of the country. " * 2)
    out = _checked(_deal(), text)
    assert out["confirmation"]["status"] == "conflict"
    assert any(f["check"] == "target_not_named" for f in out["confirmation"]["flags"])


# ---- the two platform records the project development report removed -------------------------------------------------
def test_an_nbet_bond_headline_is_excluded_as_arrears_refinancing():
    out = deal_quality.review({"headline": "NBET raises N501bn in first tranche of N4trn power sector bond",
                               "deal_type": "debt_financing", "target": "NBET", "amount_usd": 3.3e8})
    assert out and out["excluded"].startswith("reviewed:") and "arrears" in out["excluded"]


def test_a_bond_headline_that_does_not_name_nbet_stands():
    out = deal_quality.review({"headline": "Sun Power raises N40bn bond to build a 30 MW solar plant",
                               "deal_type": "debt_financing", "target": "Sun Power", "amount_usd": 2.6e7})
    assert not (out and out.get("excluded"))


def test_a_pool_raised_for_a_theme_and_region_is_a_fund_raise_not_an_equity_round():
    out = deal_quality.review({"headline": "In brief: Acumen raises $250m for solar energy in sub-Saharan Africa",
                               "deal_type": "equity_funding", "target": "Acumen", "amount_usd": 2.5e8, "investors": []})
    assert out and out.get("deal_type") == "fund_raise" and not out.get("excluded")


@pytest.mark.parametrize("headline,extra", [
    ("Sun King raises $50m Series C for solar in sub-Saharan Africa", {"investors": []}),
    ("Sun King raises $50m for solar in sub-Saharan Africa", {"investors": ["Investor A"]}),
    ("Sun King raises $50m for expansion in Kenya", {"investors": []}),
])
def test_a_company_round_is_not_reclassified_as_a_pool(headline, extra):
    out = deal_quality.review({"headline": headline, "deal_type": "equity_funding", "target": "Sun King", "amount_usd": 5e7, **extra})
    assert not (out and out.get("deal_type") == "fund_raise")
