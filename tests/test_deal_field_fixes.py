"""Buyer, amount, stage and capital-spending checks read from the headline (31 December 2026 audit)."""
from src.engines import deals


def deal(**kw):
    base = {"deal_type": "equity_funding", "stage": "completed", "country": "NG", "sources": [{"url": "u"}]}
    return {**base, **kw}


def test_a_borrower_is_not_its_own_buyer():
    d = deal(deal_type="debt_financing", target="UBA", buyer="UBA", headline="UBA Gets $150m Trade Finance Facility From Afreximbank")
    assert (deals.reclassify(d) or {}).get("buyer", "x") is None


def test_a_company_is_not_its_own_investor():
    d = deal(target="Kobo360", buyer="Kobo360", investors=["Kobo360", "TLcom"], headline="Kobo360 raises US$ 30M, sets its sights on trade")
    fix = deals.reclassify(d)
    assert fix["buyer"] is None and fix["investors"] == ["TLcom"]


def test_an_acquirer_that_matches_nothing_is_untouched():
    d = deal(deal_type="acquisition", target="Imperial", buyer="DP World", headline="DP World acquires Imperial")
    assert "buyer" not in (deals.reclassify(d) or {})


def test_a_total_over_a_year_is_not_the_deal_amount():
    d = deal(deal_type="debt_financing", target="Africa", amount=9.4e9, amount_usd=9.4e9, headline="IFC Grants $9.4bn Financing To Africa In 1yr")
    fix = deals.field_fixes(d)
    assert fix["amount_usd"] is None and fix["amount"] is None


def test_a_loan_tenor_keeps_its_amount():
    d = deal(deal_type="debt_financing", target="Banque Misr", amount=5e8, amount_usd=5e8, headline="Banque Misr lands $500M loan over five years from AFC")
    assert "amount_usd" not in deals.field_fixes(d)


def test_the_figure_that_sizes_the_target_is_not_the_purchase_price():
    d = deal(deal_type="acquisition", target="MTN fintech", amount_usd=5.2e9, headline="Mastercard to buy stake in MTN's $5.2B fintech business")
    assert deals.field_fixes(d)["amount_usd"] is None


def test_a_valuation_stored_as_the_amount_is_dropped():
    d = deal(target="X", amount_usd=2.1e9, reported_valuation_usd=2.1e9, headline="X raises funding, valuation hits $2.1B")
    assert deals.field_fixes(d)["amount_usd"] is None


def test_a_raise_keeps_its_amount_beside_a_valuation():
    d = deal(target="Moove", amount_usd=2.5e8, reported_valuation_usd=2.1e9, headline="Moove raises $250M in Series C round, valuation hits $2.1B")
    assert "amount_usd" not in deals.field_fixes(d)


def test_plans_are_announced_not_completed():
    for h in ["Dubai's DP World set to complete takeover of South Africa's Imperial on March 14",
              "Sidi Kerir Petrochemicals aims to complete acquisition of Ethydco this quarter: Sources",
              "TGS Will Finalise its Walvis Basin 3D Seismic Acquisition in April 2027",
              "Nigeria's Dangote Refinery Aims to Raise $5B With October Listing"]:
        assert deals.field_fixes(deal(headline=h))["stage"] == "announced"


def test_a_completed_deal_with_a_later_plan_stays_completed():
    for h in ["Cleopatra Hospital completes Queens acquisition, plans to increase capacity",
              "MiH secures R4.5 billion from GEM; intends to acquire majority of Sable Mining"]:
        assert "stage" not in deals.field_fixes(deal(headline=h))


def test_own_capital_spending_is_excluded():
    d = deal(target="MTN", headline="MTN Invests N4.55 Trillion Investment in Fixed Assets in Nigeria")
    assert "capital spending" in deals.capex_not_financing(d)


def test_a_company_funded_by_others_is_not_capex():
    d = deal(target="Kobo360", headline="Investors back Kobo360 to buy fixed assets for its trucks")
    assert deals.capex_not_financing(d) is None


def test_taking_over_a_role_is_not_a_deal_plan():
    h = "Elumelu Increases Stake In Seplat Energy To 22.05%, Poised To Take Over As Chairman In January 2027"
    assert "stage" not in deals.field_fixes(deal(headline=h))
