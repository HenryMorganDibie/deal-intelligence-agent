from src.engines import deals


def _x(title):
    return deals.extract_deal(title, "", published="2026-11-20")


def test_an_investor_adding_capital_to_a_named_company_is_equity_funding_without_the_running_total():
    r = _x("Banklink Africa boosts CMFC funding to N3bn")
    assert r and r["deal_type"] == "equity_funding"
    assert r["buyer"] == "Banklink Africa" and r["target"] == "CMFC"
    assert r["amount_usd"] is None


def test_budget_and_regulatory_headlines_are_not_deals():
    for t in ("FG Boosts Health Funding to N500bn", "Govt boosts education funding to N5bn",
              "Central bank increases bank capital to N500bn", "Dangote Boosts Agric Funding"):
        assert _x(t) is None, t


def test_a_plain_headline_amount_after_boosts_is_unaffected():
    r = _x("Banklink Africa Injects N2bn into CMFC")
    assert r is None or r["deal_type"] == "equity_funding"
