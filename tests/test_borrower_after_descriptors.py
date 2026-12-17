import pytest

from src.engines import deals


@pytest.mark.parametrize("headline,target,country", [
    ("Top Congo Lender Rawbank Snags $100 Million ATF Finance Facility", "Rawbank", "CD"),
    ("Top Nigerian Lender Access Bank Secures $100 Million ATF Finance Facility", "Access Bank", "NG"),
    ("Rawbank gets $100m ATF facility", "Rawbank", "CD"),
])
def test_a_loan_headline_with_leading_descriptors_names_its_borrower(headline, target, country):
    deal = deals.extract_deal(headline, published="2026-12-02")
    assert deal and deal["deal_type"] == "debt_financing" and deal["amount_usd"] == 100_000_000
    assert deal["target"] == target and deal["country"] == country


@pytest.mark.parametrize("headline", [
    "Top Nigerian Lender Secures $100 Million Facility",
    "Congo Lender Signs $100 Million Facility",
])
def test_a_country_or_descriptor_is_never_the_borrower(headline):
    assert deals._borrower_after_descriptors(headline) is None


def test_a_loan_that_names_its_borrower_is_left_as_extracted():
    deal = deals.extract_deal("Nigerian lender Access Bank secures $100 million facility", published="2026-12-02")
    assert deal["target"] == "Access Bank"
