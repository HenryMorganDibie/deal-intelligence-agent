"""Share offers reported as "floats ... IPO" or "opens a public offer", and pula amounts written "P2bn"."""
from src.engines.deals import extract_deal, parse_amounts


def _deal(headline):
    return extract_deal(headline, published="2026-08-10")


def test_float_of_an_ipo_is_an_announced_ipo_with_its_pula_amount():
    d = _deal("Continental Reinsurance floats P2bn IPO on Botswana Stock Exchange")
    assert d is not None
    assert d["deal_type"] == "ipo"
    assert d["stage"] == "announced"
    assert (d["amount"], d["currency"]) == (2_000_000_000.0, "BWP")


def test_public_offer_with_a_dollar_amount_is_an_announced_ipo():
    d = _deal("Continental Reinsurance opens $156m public offer")
    assert d is not None and d["deal_type"] == "ipo" and d["stage"] == "announced"
    assert (d["amount"], d["currency"]) == (156_000_000.0, "USD")


def test_launch_of_a_public_offer_before_an_ipo_is_kept():
    d = _deal("Botswana: Continental Reinsurance launches a public offer of $156 million before its IPO")
    assert d is not None and d["deal_type"] == "ipo" and d["stage"] == "announced"


def test_pula_billion_is_read_in_botswana_text():
    assert parse_amounts("Continental Reinsurance launches P2 billion IPO on Botswana Stock Exchange") == [(2e9, "BWP")]


def test_bare_p_is_not_money_outside_botswana_text():
    assert parse_amounts("Lagos startup raises P2P lending licence") == []
    assert _deal("Bank opens branch for P2P lending in Lagos") is None


def test_opening_an_office_is_not_an_ipo():
    assert _deal("Acme opens new office on the Lekki Peninsula") is None


def test_listing_headline_is_unchanged():
    d = _deal("Continental Reinsurance Holdings lists on the Botswana Stock Exchange")
    assert d is not None and d["deal_type"] == "ipo"
