"""Rules from the energy and infrastructure capital-flows screen: sector read from the headline, lender-only loans,
unnamed multi-billion pledges."""
from src.engines import deals as d


def rec(headline, target, deal_type="equity_funding", sector="infrastructure", usd=1e7, **kw):
    return {"headline": headline, "target": target, "deal_type": deal_type, "sector": sector,
            "amount_usd": usd, "amount": usd, "currency": "USD", **kw}


def test_digital_infrastructure_is_not_the_infrastructure_sector():
    assert d.classify_sector("Journify Raises $12M Series A to Take Ad Signal Infrastructure into US and Europe") != "infrastructure"
    assert d.classify_sector("Littlefish Raises $9.5M to Scale Merchant Infrastructure Across Africa") != "infrastructure"
    assert d.classify_sector("Kappa Pay lève 20 millions de dollars pour son infrastructure de paiements") == "fintech"
    assert d.classify_sector("Egypt toll road infrastructure gets $200m") == "infrastructure"


def test_stored_sector_without_headline_support_is_rechecked():
    fix = d.reclassify(rec("Littlefish Raises $9.5M to Scale Merchant Infrastructure Across Africa", "Littlefish"))
    assert fix and fix.get("sector") is None and "excluded" not in fix
    fix = d.reclassify(rec("Vibe Jungle secures $400K to democratize AI-powered music and film production in Africa",
                           "Vibe Jungle", sector="energy", usd=4e5))
    assert fix and fix["sector"] == "media_tech"


def test_real_energy_and_hydrogen_headlines_keep_their_sector():
    h = "Afrochine Smelting Secures US$155.5 Million for 115 MW Solar Power Plant in Zimbabwe"
    assert not (d.reclassify(rec(h, "Afrochine Smelting", sector="energy", usd=1.555e8)) or {}).get("sector", "energy") != "energy"
    h = "Air Liquide invests R100m in Wits - South Africa Hydrogen Localisation Initiative"
    assert (d.reclassify(rec(h, "Wits", sector="energy", usd=5.6e6)) or {}).get("sector", "energy") == "energy"


def test_lender_loan_with_no_borrower_is_excluded():
    for h, t in (("AfDB signs R82bn loan to ease Africa's fertiliser and energy crisis", "AfDB"),
                 ("NDB signs US$1bn loan to fix signalling on six PRASA commuter rail corridors", "NDB")):
        fix = d.reclassify(rec(h, t, deal_type="debt_financing", sector="energy", usd=1e9))
        assert fix and "no named borrower" in fix["excluded"]


def test_named_borrower_is_unchanged():
    fix = d.reclassify(rec("Afreximbank signs $750m loan to Heirs Energies", "Afreximbank", deal_type="debt_financing",
                           sector="energy", usd=7.5e8))
    assert not fix or fix.get("target") == "Heirs Energies"


def test_unnamed_multibillion_pledge_is_excluded():
    fix = d.reclassify(rec("Dangote invests $2.5B in Namibia's energy business", "Undisclosed energy business",
                           sector="energy", usd=2.5e9, investors=["Dangote"]))
    assert fix and "pledge" in fix["excluded"]
    small = d.reclassify(rec("Undisclosed mini-grid operator raises $31M", "Undisclosed mini-grid operator", sector="energy", usd=3.1e7))
    assert not small or "excluded" not in small


def test_sector_words_match_whole_words_not_name_fragments():
    h = "Lagos-Backed LagRide Secures $100M UBA Credit Facility to Acquire 3,500 Vehicles"
    assert d.classify_sector(h) is None
    assert d.classify_sector("Sunrise secures $20m for mini-grid and off-grid solar") == "energy"
    assert d.classify_sector("Agribusiness firm raises $5m") == "agriculture"
    assert d.classify_sector("Kappa Pay lève 20 millions de dollars pour son infrastructure de paiements") == "fintech"
