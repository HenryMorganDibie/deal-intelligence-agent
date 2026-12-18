from src.engines import brief_detail as bd

NAMES = {"TZ": "Tanzania", "MU": "Mauritius", "NG": "Nigeria"}


def name(c):
    return NAMES.get(c)


def test_retail_audience_is_recognised():
    assert bd.is_retail("Retail investor (plain language)")
    assert not bd.is_retail("Private equity investor")
    assert not bd.is_retail(None)


def test_acquisition_sentence_uses_only_recorded_fields():
    d = {"deal_type": "acquisition", "buyer": "NALA", "target": "Mon Remit", "countries": ["TZ"], "announced": "2026-12-07"}
    out = bd.describe(d, name)
    assert out["summary"] == "NALA acquired Mon Remit (Tanzania). The amount was not disclosed."
    assert out["where"] == ["Tanzania"]
    assert out["facts"] == ["Announced: 7 December 2026"]


def test_amount_stake_seller_and_valuation_are_included_when_present():
    d = {"deal_type": "acquisition", "buyer": "A", "seller": "B", "target": "C", "country": "NG", "amount_usd": "25000000",
         "stake_pct": "30", "reported_valuation_usd": 80000000, "round": None}
    out = bd.describe(d, name)
    assert out["summary"] == "A acquired C, bought from B (Nigeria) for $25.0 million."
    assert "Stake: 30%" in out["facts"] and "Reported valuation: $80.0 million" in out["facts"]


def test_no_sentence_is_made_up_without_parties():
    out = bd.describe({"deal_type": "equity_funding", "target": "X", "countries": []}, name)
    assert out["summary"] is None and out["where"] == []


def test_investors_stand_in_for_a_missing_buyer():
    out = bd.describe({"deal_type": "equity_funding", "target": "Rental Shops", "investors": ["Zomba Diocese"], "countries": ["NG"]}, name)
    assert out["summary"].startswith("Zomba Diocese invested in Rental Shops")
