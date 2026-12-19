import asyncio

from src.engines import investor_mandates


def test_firm_mandates_are_source_linked_and_aliases_resolve():
    mandate = investor_mandates.get("TLcom")
    assert mandate is not None
    assert mandate["name"] == "TLcom Capital"
    assert mandate["stages"] == ["Pre-seed", "Seed", "Series A", "Series B"]
    assert mandate["sources"][0]["url"].startswith("https://")
    assert mandate["ticket_size"] is None


def test_unknown_mandates_are_not_inferred_from_deal_history():
    assert investor_mandates.get("An investor with deal history") is None


def test_investor_fit_endpoint_attaches_only_curated_mandates(monkeypatch):
    from src import hosted_market as hm

    deal = {
        "id": "test-deal",
        "deal_type": "equity_funding",
        "buyer": "TLcom Capital",
        "target": "Example Company",
        "sector": "technology",
        "countries": ["KE"],
        "round": "Seed",
        "announced": "2026-10-01",
        "amount_usd": 5_000_000,
        "headline": "Example Company raises a seed round",
    }
    monkeypatch.setattr(hm, "deals", lambda: [deal])

    response = asyncio.run(hm.investor_fit(sector="technology", target_round_usd=None, limit=25))

    assert response["results"][0]["name"] == "TLcom Capital"
    assert response["results"][0]["mandate"]["name"] == "TLcom Capital"
