import pytest

from src.engines import deals


def _d(headline, usd=None, deal_type="equity_funding", **extra):
    return {"headline": headline, "amount_usd": usd, "deal_type": deal_type, **extra}


@pytest.mark.parametrize("headline,usd", [
    ("Billionaire Dilip Shanghvi's Sun Pharma closes $11.75bn deal", 11.75e9),
    ("Samsung to Acquire Modexus for $14.5 Billion in Push Into AI Data Center Market", 14.5e9),
    ("Monzo raises $500m at a $9.4bn valuation", 5e8),
    ("American billionaire Dario Amodei's Anthropic raises $81.3 billion in record IPO", None),
    ("ICD raises USD 500m through five-year Sukuk issuance", 5e8),
    ("Robotics startup Microagi in talks to raise over $100 million at $1.1 billion valuation", 1e8),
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
    ("LemFi raises $53 million as it expands remittance services into Europe", 53e6, "equity_funding"),
    ("CrossBoundary Energy receives $40m from Danish investor", 40e6, "equity_funding"),
    ("European LP commits $20m to Apis Growth Markets Fund III", 20e6, "fund_raise"),
    ("British International Investment backs Allianz $1bn blended finance fund", 1e9, "fund_raise"),
    ("China’s CCECC to invest $1.4 billion in Tanzania-Zambia railway", 1.4e9, "equity_funding"),
])
def test_african_record_without_a_country_is_kept(headline, usd, kind):
    assert deals.unplaced_foreign_exclusion(_d(headline, usd, kind)) is None


def test_a_small_foreign_record_is_left_for_review_not_guessed():
    # A named foreign market also appears in African deals ("Danish investor"), so size or a profile headline decides.
    assert deals.unplaced_foreign_exclusion(_d("UAE Fintech Sooner Raises $20 Million", 2e7)) is None


def test_a_record_with_a_country_is_never_touched():
    assert deals.unplaced_foreign_exclusion(_d("Monzo raises $500m", 5e8, country="NG")) is None


def test_reclassify_applies_it():
    assert "excluded" in (deals.reclassify(_d("Monzo raises $500m at a $9.4bn valuation", 5e8, target="Monzo")) or {})


def test_african_publishers_do_not_place_a_foreign_record():
    d = _d("Billionaire Dilip Shanghvi's Sun Pharma closes $11.75bn deal", 11.75e9,
           sources=[{"publisher": "Billionaires.Africa"}])
    assert deals.unplaced_foreign_exclusion(d)


def test_restoring_lifts_a_wrongly_excluded_african_record():
    from src import hosted_market as hm
    reason = "reclassified: no African country or market in the report: not an African deal"
    lemfi = {"id": "l", "headline": "LemFi raises $53 million as it expands remittance services into Europe",
             "target": "LemFi", "deal_type": "equity_funding", "amount_usd": 53e6, "excluded": reason}
    sun = {"id": "s", "headline": "Billionaire Dilip Shanghvi's Sun Pharma closes $11.75bn deal", "target": "Sun Pharma",
           "deal_type": "equity_funding", "amount_usd": 11.75e9, "excluded": reason}
    out = {}
    hm._restore_wrongly_excluded({"l": lemfi, "s": sun}, out)
    assert "l" in out and "excluded" not in out["l"] and "s" not in out
