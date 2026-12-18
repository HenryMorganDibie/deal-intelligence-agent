from src.engines import deals, opportunities as opp


def _x(title, day="2026-11-18", url="https://example.com/a"):
    return opp.extract({"title": title, "date": day, "url": url, "publisher": "Example"})


def test_a_mandate_to_arrange_capital_is_stored_as_an_opportunity_not_a_deal():
    r = _x("CMFC to arrange $50m capital for Tanzanian gold project")
    assert r["record_type"] == "investment_opportunity" and r["opportunity_status"] == "Mandate to arrange capital"
    assert r["arranger"] == "CMFC" and r["country"] == "TZ" and r["amount_sought"] == 50_000_000
    assert r["amount_usd"] is None and r["commitment_confirmed"] is False
    assert "does not confirm" in r["commitment_note"]
    assert deals.is_investment_opportunity(r)             # never counted in deal totals


def test_signing_a_deal_to_arrange_still_reads_the_arranger_correctly():
    r = _x("CMFC signs deal to arrange $50 million for Tanzanian gold project financing")
    assert r and r["arranger"] == "CMFC"
    r2 = _x("Nigeria’s CMFC signs deal to arrange $50 million for Tanzanian gold project")
    assert r2["arranger"] == "CMFC"


def test_two_outlets_reporting_one_mandate_become_one_record_with_both_sources():
    a = _x("CMFC to arrange $50m capital for Tanzanian gold project", url="https://a.example/1")
    b = _x("CMFC signs deal to arrange $50 million for Tanzanian gold project financing", url="https://b.example/2")
    merged = opp.merge_into([a, b], [])
    assert len(merged) == 1 and len(merged[0]["sources"]) == 2 and merged[0]["arranger"] == "CMFC"


def test_completed_loans_and_vague_headlines_are_not_mandates():
    for t in ("Stanbic IBTC arranges $200m loan for Dangote refinery",
              "Stanbic IBTC arranged $200m loan for Dangote refinery",
              "Nigeria’s CMFC to finance Tanzanian gold mining company",
              "Banker to arrange meeting with investors",
              "Firm to arrange $5m for a wedding",
              "Bank to arrange $300m for a project somewhere"):
        assert _x(t) is None, t


def test_a_company_backfill_reads_mandates_from_its_own_headlines_without_searching(monkeypatch):
    import asyncio
    from src import hosted_market as hm

    async def boom(*a, **k):
        raise AssertionError("a company backfill must not run the opportunity searches")
    monkeypatch.setattr(opp, "collect", boom)
    items = [{"title": "CMFC to arrange $50m capital for Tanzanian gold project", "date": "2026-11-18",
              "url": "https://a.example/1", "publisher": "A", "country_hint": "NG"}]
    out = asyncio.run(hm._collect_opportunities(items, {}, {}, search=False))
    assert len(out) == 1
    rec = next(iter(out.values()))
    assert rec["arranger"] == "CMFC" and rec["country"] == "TZ"
