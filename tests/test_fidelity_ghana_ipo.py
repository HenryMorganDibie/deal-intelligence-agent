"""Fidelity Bank Ghana's IPO was stored as a Nigerian debt financing: a bank that "raises" was read as borrowing, and a
company name shared with a Nigerian bank placed it in Nigeria although the amount is in Ghana cedis."""
import pytest

from src.engines import deal_quality
from src.engines import deals as dl


def extract(headline: str):
    return dl.extract_deal(headline, published="2026-12-21", url="https://example.com/a", publisher="Test")


def test_a_bank_listing_its_shares_is_an_ipo_not_debt():
    d = extract("Fidelity Bank raises GHS1.65bn in record IPO")
    assert d["deal_type"] == "ipo"


def test_the_amounts_own_currency_places_the_deal():
    d = extract("Fidelity Bank raises GHS1.65bn in record IPO")
    assert d["country"] == "GH" and d["countries"] == ["GH"]


@pytest.mark.parametrize("headline,dtype", [
    ("Access Bank raises $500m Eurobond", "debt_financing"),
    ("Zenith Bank secures $200m loan from AfDB", "debt_financing"),
    ("Ecobank raises GHS500m in a bond issue", "debt_financing"),
])
def test_genuine_bank_borrowing_stays_debt(headline, dtype):
    d = extract(headline)
    assert d and d["deal_type"] == dtype


def test_dollar_and_shared_currencies_do_not_place_a_deal():
    assert dl.currency_country("Fidelity Bank raises $135m") is None
    assert dl.currency_country("Orange raises XOF30bn") is None            # shared by several countries
    assert dl.currency_country("Fidelity Bank raises GHS1.65bn") == "GH"


STORED = {
    "id": "89631753327da2df", "deal_type": "debt_financing", "country": "GH", "countries": ["GH", "NG"],
    "headline": "LeapFrog Investments sells part of its stake in Fidelity Bank Ghana through IPO",
    "target": "Fidelity Bank Ghana", "seller": "LeapFrog Investments", "buyer": None, "investors": [],
    "amount_usd": 137000000, "stage": "completed",
    "sources": [{"title": "Fidelity Bank raises GHS1.65bn in record IPO"},
                {"title": "LeapFrog Investments sells part of its stake in Fidelity Bank Ghana through IPO"}],
}


def test_review_repairs_the_stored_record():
    fix = deal_quality.review(STORED)
    assert fix["deal_type"] == "ipo"
    assert fix["countries"] == ["GH"] and "country" not in fix


def test_review_keeps_a_genuine_two_market_deal():
    deal = {**STORED, "deal_type": "ipo", "countries": ["GH", "NG"],
            "sources": [{"title": "Fidelity Bank raises GHS1.65bn in record IPO"}, {"title": "Cross-listing in Lagos for Ghana's Fidelity Bank Nigeria"}]}
    fix = deal_quality.review(deal) or {}
    assert fix.get("countries", ["GH", "NG"]) == ["GH", "NG"]               # a title that names Nigeria keeps it


def test_a_planned_ipo_does_not_change_the_type():
    stored = {"headline": "Egyptian Fintech MNT-Halan Raises $82M As It Prepares For Planned IPO", "deal_type": "debt_financing",
              "country": "EG", "countries": ["EG"], "target": "MNT-Halan", "buyer": None, "investors": [], "amount_usd": 82e6}
    assert (deal_quality.review(stored) or {}).get("deal_type", "debt_financing") == "debt_financing"
    d = extract("Fidelity Bank raises GHS200m ahead of planned IPO")
    assert d and d["deal_type"] == "debt_financing"


def test_acquisition_keeps_both_markets():
    """The country correction is for listings only: a buyer's and a target's markets are both real."""
    deal = {"headline": "Equity Group acquires Rwanda’s Cogebanque at Rwf59bn", "deal_type": "acquisition", "country": "RW",
            "countries": ["RW", "KE"], "target": "Cogebanque", "buyer": "Equity Group", "investors": [], "amount_usd": 4e7,
            "sources": [{"title": "Equity Group acquires Rwanda’s Cogebanque at Rwf59bn"}]}
    assert "countries" not in (deal_quality.review(deal) or {})
