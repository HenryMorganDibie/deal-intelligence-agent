from src.engines import deals


def test_a_clipped_investor_name_is_dropped_and_the_record_kept():
    d = {"deal_type": "equity_funding", "target": "Moniepoint", "buyer": "Visa", "investors": ["Visa", "Visa Makes"], "country": "NG",
         "sector": "fintech", "amount_usd": 10e6, "announced": "2025-01-23",
         "headline": "Moniepoint secures $10 million funding from Visa to drive digital payment in Africa"}
    out = deals.reclassify(d) or {}
    assert "excluded" not in out
    assert out.get("investors") == ["Visa"]


def test_a_sentence_with_no_matching_investor_is_still_excluded():
    d = {"deal_type": "equity_funding", "target": "Acme", "investors": ["Botswana Plans to Double De Beers Stake"], "country": "NG",
         "amount_usd": 5e6, "announced": "2025-01-23", "headline": "Acme raises $5 million"}
    assert "excluded" in (deals.reclassify(d) or {})


def test_fragment_helper_leaves_clean_lists_alone():
    assert deals.drop_investor_fragments(["Visa", "Google"]) == ["Visa", "Google"]
    assert deals.drop_investor_fragments(["Visa", "Visa Makes"]) == ["Visa"]
