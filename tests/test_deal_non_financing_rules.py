"""Records the Nigeria country page showed as financings that are not: a court judgement and advice to borrowers.
They are removed by the review rules at ingestion (and when stored records are re-reviewed), never by hand."""
import pytest

from src.engines import deal_quality
from src.engines import deals as dl


def extract(headline: str):
    return dl.extract_deal(headline, published="2026-12-17", url="https://example.com/a", publisher="Test")


@pytest.mark.parametrize("headline", [
    "Keystone Bank secures N19.9bn judgement against five debtors",
    "Lagos SMEs Urged to Secure Structured Financing Ahead of ₦396.5bn Detty December Rush",
])
def test_judgement_and_advice_are_not_financings(headline):
    assert extract(headline) is None


@pytest.mark.parametrize("headline,dtype", [
    ("Keystone Bank secures N19.9bn judgement against five debtors", "debt_financing"),
    ("Lagos SMEs Urged to Secure Structured Financing Ahead of ₦396.5bn Detty December Rush", "debt_financing"),
])
def test_review_excludes_stored_records_with_a_reason(headline, dtype):
    out = deal_quality.review({"headline": headline, "deal_type": dtype, "target": "X", "amount_usd": 1e7})
    assert out and out["excluded"].startswith("reviewed:")


@pytest.mark.parametrize("headline,dtype,extra", [
    ("FCMB lands $40M IFC facility to double small-business lending in Nigeria", "debt_financing", {}),
    ("Sahel Capital provides loan to Winich Farms", "debt_financing", {}),
    ("Gov. Namadi Woos Investors To Jigawa, Highlights Agriculture, Energy Opportunities", "investment_opportunity", {}),
    ("SMEs urged to back Acme as it raises $5m", "equity_funding", {"investors": ["Fund A"]}),    # a named investor keeps it
])
def test_genuine_financings_and_solicitations_stand(headline, dtype, extra):
    out = deal_quality.review({"headline": headline, "deal_type": dtype, "target": "X", "amount_usd": 4e7, **extra})
    assert not (out and out.get("excluded"))
