from datetime import date

from src.engines import content_drafts as cd
from src.engines import deal_sanity as ds


def deal(i, **kw):
    base = {"id": f"d{i}", "announced": "2026-11-09", "country": "NG", "deal_type": "equity_funding",
            "target": f"Company {i}", "amount_usd": 2e6, "round": "seed", "investors": ["Partech"],
            "headline": f"Company {i} raises $2M seed", "independent_stories": 2,
            "sources": [{"url": "https://a.example", "publisher": "TechCabal"}, {"url": "https://b.example", "publisher": "Techpoint"}]}
    return {**base, **kw}


def test_a_clean_deal_has_no_flags():
    assert ds.flags(deal(1)) == []


def test_each_known_mistake_is_flagged():
    assert ds.flags(deal(1, target="Your Votes"))                                     # a sentence as a party
    assert ds.flags(deal(2, investors=["Lagos"]))                                     # a place as investor
    assert ds.flags(deal(3, investors=["Company 3"]))                                 # its own investor
    assert ds.flags(deal(4, amount_usd=80e6))                                         # too large for seed
    assert ds.flags(deal(5, round=None, amount_usd=397e6, independent_stories=1))    # big and single-source
    assert ds.flags(deal(6, headline="After channelling $397 million, Company 6 secures $100 million"))
    yoco = [deal(7, target="Yoco"), deal(8, target="SA Fintech Yoco", announced="2026-11-10")]
    assert "possible duplicate" in ds.flags(yoco[0], yoco)[0]


def test_flagged_deals_are_held_out_of_drafts_and_listed():
    out = cd.build([deal(1, amount_usd=3e6), deal(2), deal(9, amount_usd=900e6, round=None, independent_stories=1)],
                   date(2026, 11, 10))
    assert all("d9" not in d["deal_ids"] for d in out["drafts"])
    assert [h["id"] for h in out["held_back"]] == ["d9"]
    subject, body, text = cd.render_email(out)
    assert "Held back for review (1)" in body and "single source" in text
    assert "https://deal-intelligence.app/deals/d9" in text


# ----------------------------------------------------- settled by the record, not sent to a person

def _big(**kw):
    return {"id": "a", "target": "Acme", "deal_type": "equity_funding", "announced": "2026-03-01", "amount": 80e6, "currency": "USD",
            "amount_usd": 80e6, "headline": "Acme raises $80 million in Series C", "sources": [{"publisher": "X"}], **kw}


def test_a_large_single_source_figure_that_the_headline_states_once_is_settled():
    assert not ds.flags(_big())
    assert ds.flags(_big(headline="Acme raises funding to scale")) == ["a 80M figure from a single source"]
    assert ds.flags(_big(headline="Acme raises $80 million after $20 million loan")) != []


def test_several_headline_figures_are_settled_when_the_record_explains_each():
    deal = _big(headline="Acme raises $80 million at a $400 million valuation", reported_valuation_usd=400e6)
    assert not ds.flags(deal)
    assert ds.flags(_big(headline="Acme raises $80 million, total funding $300 million")) != []


def test_two_records_that_are_plainly_different_transactions_are_not_duplicates():
    a = _big(id="a", amount_usd=5e6, amount=5e6, headline="Acme raises $5 million", round="seed")
    b = _big(id="b", amount_usd=9e6, amount=9e6, headline="Acme raises $9 million", round="series a", announced="2026-03-04")
    assert not ds.flags(a, [a, b])
    same = {**a, "id": "c", "announced": "2026-03-04"}
    assert any("possible duplicate" in f for f in ds.flags(a, [a, same]))


def test_missing_country_and_sector_are_gaps_not_review_signals():
    deal = {"id": "z", "target": "Zed", "headline": "Zed raises $2 million", "amount": 2e6, "currency": "USD", "amount_usd": 2e6}
    assert ds.display_flags(deal) == [] and ds.data_gaps(deal) == ["country is not identified", "sector is not classified"]
    assert ds.review_rate([deal]) == {"deals": 1, "flagged": 0, "share": 0.0, "with_data_gaps": 1}


def test_missing_sector_is_inherited_only_from_the_same_target():
    from src.engines import deals
    rows = [{"id": "a", "target": "Zed Pay", "sector": "fintech", "deal_type": "equity_funding"},
            {"id": "b", "target": "Zed Pay", "deal_type": "acquisition"},
            {"id": "c", "target": "Other Co", "deal_type": "acquisition", "buyer": "Zed Pay"},
            {"id": "d", "target": "Mixed Co", "sector": "energy"}, {"id": "e", "target": "Mixed Co", "sector": "mining"},
            {"id": "f", "target": "Mixed Co", "deal_type": "acquisition"},
            {"id": "g", "target": "Zed Pay", "deal_type": "fund_raise"}]
    out = {r["id"]: r for r in deals.inherit_sectors(rows)}
    assert out["b"]["sector"] == "fintech" and out["b"]["sector_basis"] == "taken from the same company's other records"
    assert "sector" not in out["c"] and "sector" not in out["f"] and "sector" not in out["g"]
    named = deals.inherit_sectors([{"id": "h", "target": "Solo Ltd", "headline": "Solo Ltd raises $2M for solar mini-grids"}])[0]
    assert named["sector"] == "energy" and named["sector_basis"] == "read from its headline by a rule"
    assert "sector" not in rows[1]                                                  # stored records are not changed


def test_highway_with_a_bank_as_lender_is_infrastructure():
    from src.engines import deals
    assert deals.classify_sector("Lagos-Calabar highway: FG secures $747m loan from Deutsche Bank") == "infrastructure"


def test_reviewed_sector_registry_is_well_formed_and_applied_only_to_missing_sectors():
    from src.engines import deals
    reg = deals._sector_review()
    assert len(reg) > 1000
    assert all(len(k) == 10 and v in {n for n, _ in deals.SECTORS} for k, v in reg.items())
    key, sector = next(iter(reg.items()))
    rows = [{"id": key + "000000", "target": "Anyco", "deal_type": "acquisition"},
            {"id": key + "111111", "target": "Anyco", "deal_type": "acquisition", "sector": "mining" if sector != "mining" else "energy"}]
    out = deals.inherit_sectors(rows)
    assert out[0]["sector"] == sector and out[0]["sector_basis"] == "reviewed from its headline"
    assert out[1]["sector"] != sector and "sector_basis" not in out[1]               # a stored sector always wins


def test_reviewed_registry_has_no_dashes_in_its_text():
    import json
    from src.engines import deals
    text = deals._SECTOR_REVIEW_FILE.read_text(encoding="utf-8")
    assert "\u2014" not in text and "\u2013" not in text
    json.loads(text)


def test_records_with_no_operating_sector_are_not_counted_as_a_gap():
    from src.engines import deal_sanity, deals
    na = deals._sector_not_applicable()
    assert len(na) > 50 and not (set(na) & set(deals._sector_review()))
    key = next(iter(na))
    row = deals.inherit_sectors([{"id": key + "00000", "deal_type": "acquisition", "country": "NG"}])[0]
    assert "sector" not in row and row["sector_na"] == na[key]
    assert "sector is not classified" not in deal_sanity.data_gaps(row)
    other = {"id": "0123456789abcdef", "deal_type": "acquisition", "country": "NG"}
    assert "sector is not classified" in deal_sanity.data_gaps(other)
