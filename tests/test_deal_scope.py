"""Spending and unnamed raises are dropped; real deals next to them stay. Sovereign loans and plans stay recorded."""
import pytest

from src.engines import deal_scope
from src.engines import deals as dl


def _extract(title):
    return dl.extract_deal(title, "", published="2026-11-10", publisher="Example", url="https://example.com/a",
                           africa_source=True, rates=lambda c, y: None)


@pytest.mark.parametrize("title", [
    "Nestlé Invests N1.9bn in Dairy Development, Seeks To Boost Nigeria’s Livestock Industry",
    "Equity Bank Commits Funds to Plant 60,000 Trees in Uganda’s Bugisu Region",
    "Australian Firm Raises Ksh168 Million For Rare Earth Project In Kenya",
])
def test_spending_and_unnamed_raises_are_not_deals(title):
    assert _extract(title) is None


def test_government_resort_revival_pledge_is_not_a_deal_but_an_equity_investment_is():
    headline = "Tinubu Has Committed N5bn to Revive Obudu Mountain Resort in Cross River, Says Governor Otu"
    assert _extract(headline) is None

    stored = {"deal_type": "equity_funding", "target": "Cross River", "buyer": "Tinubu",
              "investors": ["Tinubu"], "amount": 5_000_000_000, "currency": "NGN",
              "headline": headline}
    change = dl.reclassify(stored)
    assert change and "government capital-spending pledge" in change["excluded"]

    assert dl.not_a_deal(
        "Obudu Mountain Resort secures N5bn equity investment from a named hotel group; Governor Otu welcomes the deal",
        "Obudu Mountain Resort", "equity_funding",
    ) is None


@pytest.mark.parametrize("title", [
    "Victory Group raises $15m to boost tilapia production in Rwanda, Kenya",
    "Cameroon: First African Company gets CFA1.3bn IFC Expansion Fund",
    "EBRD invests up to US$ 75 million in African Development Partners IV",
    "Natco Pharma raises stake in South Africa’s Adcock Ingram to 49%",
    "Basetwo Raises USD 11.5M in Series-A Funding Round",
    "AfDB approves $200 million loan for Nigeria’s Project Bridge",
    "Airtel Africa Plans $2B London IPO of Mobile Money Unit",
])
def test_real_deals_and_recorded_categories_stay(title):
    assert _extract(title) is not None


def test_purpose_word_inside_a_name_is_not_spending():
    deal = {"deal_type": "equity_funding", "target": "African Development Partners IV"}
    assert deal_scope.exclusion("EBRD invests up to US$ 75 million in African Development Partners IV", deal) is None
    assert deal_scope.exclusion("Nestlé Invests N1.9bn in Dairy Development, Seeks To Boost Livestock", deal)
