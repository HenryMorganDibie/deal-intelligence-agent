import pytest

from src.engines import deals


def _d(headline, usd=None, deal_type="equity_funding", **extra):
    return {"headline": headline, "amount_usd": usd, "deal_type": deal_type, **extra}


@pytest.mark.parametrize("headline,usd", [
    ("Billionaire Dilip Shanghvi's Sun Pharma closes $11.75bn deal", 11.75e9),
    ("Samsung to Acquire Modexus for $14.5 Billion in Push Into AI Data Center Market", 14.5e9),
    ("Monzo raises $500m at a $9.4bn valuation", 5e8),
    ("UAE Fintech Sooner Raises $20 Million to Make Homeownership More Accessible", 2e7),
    ("American billionaire Dario Amodei's Anthropic raises $81.3 billion in record IPO", None),
])
def test_foreign_record_without_a_country_is_excluded(headline, usd):
    assert deals.unplaced_foreign_exclusion(_d(headline, usd))


@pytest.mark.parametrize("headline,usd,kind", [
    ("IFC discloses proposed $15m investment in Verod fund", 15e6, "equity_funding"),
    ("SOGUIPAL secures US$5.6M loan to expand yogurt facility", 5.6e6, "debt_financing"),
    ("British International Investment provides debt facility to One Acre Fund", 1e7, "debt_financing"),
    ("US private equity firm Advent to acquire Vermeg in strategic deal", None, "acquisition"),
    ("Billionaire Johann Rupert's Maziv lands R34bn debt deal", 1.9e9, "debt_financing"),
    ("A.P. Moller Capital to take majority stake in ARISE Ports & Logistics", None, "acquisition"),
])
def test_african_record_without_a_country_is_kept(headline, usd, kind):
    assert deals.unplaced_foreign_exclusion(_d(headline, usd, kind)) is None


def test_a_record_with_a_country_is_never_touched():
    assert deals.unplaced_foreign_exclusion(_d("Monzo raises $500m", 5e8, country="NG")) is None


def test_reclassify_applies_it():
    assert "excluded" in (deals.reclassify(_d("Monzo raises $500m at a $9.4bn valuation", 5e8, target="Monzo")) or {})
