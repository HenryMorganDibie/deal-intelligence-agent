"""One IPO is reported as a launch, a listing and a stake sale; those reports are one transaction.

The records are the stored Fidelity Bank Ghana reports. Different companies that share a first word stay apart."""
from src.engines import deals as dl


def rec(i, ann, target, amount, headline, stage="announced", seller=None, deal_type="ipo", country="GH"):
    return {"id": i, "deal_type": deal_type, "announced": ann, "target": target, "amount_usd": amount,
            "headline": headline, "stage": stage, "country": country, "countries": [country], "buyer": None,
            "seller": seller, "investors": [], "sources": [{"url": f"https://example.com/{i}", "title": headline}]}


LAUNCH = rec("a", "2026-11-30", "Fidelity Bank", 135e6, "Ghana’s Fidelity Bank launches $135mn IPO ahead of December listing")
LISTING = rec("c", "2026-12-22", "Fidelity Bank Ghana", None, "Fidelity Bank Ghana lists after GH¢1.65bn IPO")
RAISE = rec("b", "2026-12-21", "Fidelity Bank", 131.4e6, "Fidelity Bank raises GHS1.65bn in record IPO", "completed")


def test_launch_and_listing_of_one_bank_are_one_transaction():
    assert dl.same_listing_company(LAUNCH, LISTING)
    assert dl.strong_same_report(LAUNCH, LISTING)
    assert dl.same_transaction(LAUNCH, LISTING)


def test_raise_and_listing_are_one_transaction():
    assert dl.strong_same_report(RAISE, LISTING)
    assert dl.same_transaction(RAISE, LISTING)


def test_state_owned_prefix_does_not_split_a_company():
    a = rec("1", "2026-11-17", "Misr Life Insurance", None, "Egypt's Misr Life Insurance plans 15% IPO", country="EG")
    b = rec("2", "2026-12-01", "State-owned Misr Life Insurance", None, "State-owned Misr Life Insurance raises EGP 9.6 bln in IPO", "completed", country="EG")
    assert dl.same_listing_company(a, b) and dl.strong_same_report(a, b)


def test_an_extra_business_word_is_a_different_company():
    refinery = rec("3", "2026-11-10", "Dangote Refinery", 2.04e9, "Dangote Refinery raises $2.04 billion in IPO", "completed", country="NG")
    cement = rec("4", "2026-11-20", "Dangote Cement", None, "Dangote Cement plans London listing", country="NG")
    assert not dl.same_listing_company(refinery, cement)
    assert not dl.strong_same_report(refinery, cement)


def test_far_apart_or_different_size_listings_stay_separate():
    early = rec("5", "2026-05-05", "Kasapreko PLC", 62e6, "Kasapreko PLC launches $62M IPO", country="GH")
    late = rec("6", "2026-06-11", "Kasapreko", 120e6, "Kasapreko raised $120 million in its IPO", "completed", country="GH")
    assert not dl.strong_same_report(early, late)


def test_ipo_in_different_markets_is_not_merged():
    a = rec("7", "2026-12-01", "Fidelity Bank", None, "Fidelity Bank launches IPO", country="GH")
    b = rec("8", "2026-12-05", "Fidelity Bank", None, "Fidelity Bank lists after IPO", country="NG")
    assert not dl.strong_same_report(a, b)
