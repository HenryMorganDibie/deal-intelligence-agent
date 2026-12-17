import pytest

from src.engines import deals


def test_multilateral_loan_to_a_country_is_public_finance():
    h = "World Bank approves $500m Nigeria loan to Tackle Flood, Others"
    assert deals.not_a_deal(h, "Tackle Flood", "debt_financing")


def test_multilateral_loan_to_a_company_is_kept():
    assert deals.not_a_deal("World Bank approves $50m loan to Acme Ltd", "Acme", "debt_financing") is None


def test_monthly_startup_roundup_is_not_a_deal():
    h = "Nigeria Leads African Start-up Funding as 13 Ventures Raise $95m in November"
    assert deals.not_a_deal(h, "Ventures", "equity_funding")


def test_single_company_raise_is_kept():
    assert deals.not_a_deal("Paystack raises $95m Series B", "Paystack", "equity_funding") is None


def test_ifc_africa_is_a_lender_and_the_bank_is_the_borrower():
    fix = deals.lender_target_fix({"deal_type": "debt_financing", "target": "IFC Africa",
                                   "headline": "Bank of Industry, IFC Africa Sign $50m Loan Deal for SMEs"})
    assert fix == {"target": "Bank of Industry"}


@pytest.mark.parametrize("headline", [
    "MPs Visit Yalelo Fish Farm to Assess Aquaculture Investment in Buikwe",
    "Minister tours solar plant to review investment in Gulu",
])
def test_an_official_site_visit_is_not_a_transaction(headline):
    assert deals.not_a_deal(headline, "Buikwe", "equity_funding") == "an official visit or inspection, not a transaction"


@pytest.mark.parametrize("headline", [
    "Minister tours plant as Dangote secures $500m loan",
    "Yalelo raises $10m to expand fish farm in Zambia",
    "Delegation signs $30m financing for Kenyan dairy",
])
def test_a_visit_with_a_reported_amount_or_a_real_raise_is_left_alone(headline):
    assert deals.not_a_deal(headline, "X", "equity_funding") != "an official visit or inspection, not a transaction"
