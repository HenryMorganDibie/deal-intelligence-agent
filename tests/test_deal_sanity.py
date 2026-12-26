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


def test_football_transfers_are_not_company_transactions():
    from src.engines import deals
    for headline in ("Villarreal Sporting Director Confirms Plans to Sell Akhomach in January",
                     "Manchester United Open to Selling Morocco's Mazraoui in January",
                     "Chelsea sign Ghanaian midfielder in record transfer window deal"):
        assert deals.not_a_deal(headline, "Akhomach") == "a sports transfer of a player, not a company transaction", headline
    for headline in ("Barclays sells Absa stake to investors for $1.2 billion",
                     "Liverpool Shipping raises $20 million to expand port operations in Mombasa",
                     "Chelsea Medical Holdings acquires a Lagos hospital group",
                     "Ghanaian talent startup Remoteli raises $315k from footballer Frimpong"):
        assert deals.not_a_deal(headline, "Anyco") is None, headline


def test_a_share_phrase_is_never_the_target_the_company_behind_it_is():
    from src.engines import deals
    d = deals.extract_deal("South Africa: Sanlam Completes Acquisition of Remaining Shares in Santam", "", published="2026-12-20")
    assert d and d["target"] == "Santam" and d["buyer"] == "Sanlam"
    stored = {"id": "a", "headline": "South Africa: Sanlam Completes Acquisition of Remaining Shares in Santam",
              "target": "Remaining Shares", "buyer": "Sanlam", "deal_type": "acquisition", "country": "ZA",
              "announced": "2026-12-20", "sources": [{"url": "https://x", "title": "t"}]}
    assert deals.reclassify(stored) == {"target": "Santam"}
    for word in ("Nearly", "Remaining Shares", "Other Investors", "Another", "Outstanding Equity"):
        assert deals.quantifier_target(word), word
    for name in ("Anda", "Hisa", "Equity Bank", "Over The Moon Studios", "All Africa Media", "Other Voices"):
        assert not deals.quantifier_target(name), name


def test_buying_another_block_of_shares_names_the_company_not_the_word_another():
    from src.engines import deals
    stored = {"id": "b", "headline": "Heirs Holdings Acquires Another 2.17B Units In Transcorp", "target": "Another",
              "buyer": "Heirs Holdings", "deal_type": "acquisition", "country": "NG", "announced": "2026-12-20",
              "sources": [{"url": "https://x", "title": "t"}]}
    assert deals.reclassify(stored) == {"target": "Transcorp"}


def test_a_development_lender_committing_to_a_country_is_public_finance():
    from src.engines import deals
    h = "AfDB Commits Nearly €1 Billion to Morocco in 2026"
    assert deals.extract_deal(h, "", published="2026-12-20") is None
    assert "country" in deals.not_a_deal(h, "Nearly")
    assert deals.not_a_deal("AfDB commits $50 million to Moniepoint", "Moniepoint") is None
    assert deals.not_a_deal("IFC commits $30 million to Kenya Commercial Bank", "Kenya Commercial Bank") is None


def test_opportunity_subjects_are_written_as_noun_phrases_or_dropped():
    from src.engines import opportunities as o
    assert o.clean_subject("build alumina refinery in Ghana") == "Alumina refinery in Ghana"
    assert o.clean_subject("bridge biodiversity funding gap") == "Biodiversity funding gap"
    assert o.clean_subject("power generation") == "Power generation"
    assert o.clean_subject("Ekiti Knowledge Zone, targets 14,000 jobs") == "Ekiti Knowledge Zone"
    assert o.clean_subject("over 70 water projects - Foreign Affairs") == "Over 70 water projects"
    assert o.clean_subject("water treatment plants to expand safe water access") == "Water treatment plants"
    assert o.clean_subject(", assures luxury real estate developers of support") is None
    assert o.clean_subject("for Investment") is None
    assert o.clean_subject("NMDPRA Targets $30bn Investment in Gas Distribution, Set for 2027 GDL Bid Round") is None
    assert o.clean_subject("ADVANCE LOWER-CARBON ROAD FREIGHT ON EUROPE-GULF ROUTE") == "Lower-carbon road freight on Europe-Gulf route"


def test_asset_naming_does_not_misread_project_management_or_clauses():
    from src.engines import deal_quality, deals
    kenyan = {"id": "c", "headline": "Turner & Townsend buys Kenyan project management firm", "target": "Kenyan Project",
              "buyer": "Turner & Townsend", "deal_type": "acquisition", "country": "KE", "announced": "2026-12-01",
              "sources": [{"url": "https://x", "title": "t"}]}
    assert deal_quality.asset_deal(kenyan) is None
    assert deals.reclassify(kenyan) == {"target": "Undisclosed project management firm"}
    bii = {"id": "d", "headline": "Truecoco Ghana Secures $3.3M From BII For Carbon Removal Project",
           "target": "BII For Carbon Removal Project", "deal_type": "equity_funding", "country": "GH",
           "announced": "2026-12-01", "investors": ["BII"], "sources": [{"url": "https://x", "title": "t"}]}
    assert deals.reclassify(bii) == {"target": "Truecoco Ghana"}
    verb = {"id": "e", "headline": "Marula Mining Finalizes Acquisition of Rio Ashanti, Enhancing Kinusi Copper Project",
            "target": "Enhancing Kinusi Copper Project", "buyer": "Marula Mining", "deal_type": "acquisition", "country": "ZM",
            "announced": "2026-12-01", "sources": [{"url": "https://x", "title": "t"}]}
    assert (deals.reclassify(verb) or {}).get("target") == "Kinusi Copper Project"


def test_a_power_plant_named_by_capacity_keeps_its_full_asset_name():
    from src.engines import deals
    def stored(headline, target, kind, country):
        return {"id": "x", "headline": headline, "target": target, "buyer": "Buyer Co", "deal_type": kind,
                "country": country, "announced": "2026-12-01", "sources": [{"url": "https://x", "title": headline}]}
    cases = [("XIAN Energy acquires 54MW Bangweulu solar PV power plant in Zambia", "54MW Bangweulu", "acquisition", "ZM",
              "54MW Bangweulu solar PV power plant"),
             ("Lunzua acquires stake in Zambia’s 180MW Ngonye hydropower project", "180MW Ngonye", "acquisition", "ZM",
              "180MW Ngonye hydropower project"),
             ("Exclusive: Old Mutual’s AIIM to invest in 1GW South Africa solar farm", "1GW South Africa", "equity_funding", "ZA",
              "Buyer Co 1GW solar farm"),     # known only by its size, so it takes its owner's name
             ("Zimbabwe: Zimplats to Invest US$201 Million in 185MW Solar PV", "185MW Solar PV", "equity_funding", "ZW",
              "Buyer Co 185MW Solar PV project")]
    for headline, target, kind, country, expected in cases:
        assert deals.reclassify(stored(headline, target, kind, country))["target"] == expected, headline
    # a real company that merely mentions a plant keeps its own name
    company = stored("Acme Solar raises $5M to build 10MW solar plant in Kenya", "Acme Solar", "equity_funding", "KE")
    assert deals.reclassify(company) is None


def test_opportunity_subjects_drop_the_sum_sought_and_a_stake_offer_names_the_company():
    from src.engines import opportunities as o
    assert o.clean_subject("$12 Billion to Fix Power Shortages") == "Power Shortages"
    assert o.clean_subject("$1.6bn fibre-network expansion") == "Fibre-network expansion"
    assert o.clean_subject("$50 million data park project") == "Data park project"
    assert o.clean_subject("20% of its capital for sale ahead of its entry to the BRVM", "Ivory Coast: Coris Bank") == "Coris Bank"
    assert o.clean_subject("3,000MW Richards Bay gas-to-power project") == "3,000MW Richards Bay gas-to-power project"


def test_themes_tag_ai_data_centres_connectivity_and_towers_from_the_words_only():
    from src.engines import deals
    cases = {
        "Nigerian AI Startup Khaime Raises USD 500 K Pre-Seed": ["ai"],
        "Vodacom Seeks Partners to Build AI Data Centres in South Africa and Kenya": ["ai", "data_centres"],
        "South Africa's Teraco secures $442 mln syndicated loan for new data centre": ["data_centres"],
        "South Africa's Telkom sells Swiftnet towers for over $355 million": ["towers"],
        "Botswana: BTC Raises USD 44 Million From Asset Sales As Fibre Rollout Reshapes Business Strategy": ["connectivity"],
        "Africa Israel Sells Manhattan's Clock Tower Building for $165 Million": [],      # a building, not a mast
        "Paystack raises $50M": [],
        "Air Tanzania takes fresh air": [],                                              # "air" is not AI
    }
    for headline, expected in cases.items():
        assert deals.themes({"headline": headline}) == expected, headline


def test_an_abstract_noun_is_not_a_company_and_a_name_that_contains_one_is_untouched():
    from src.engines import deals
    headline = "Morocco's Outsourcing Firms Sell Know-How; Careless AI Use Could Give It Away"
    assert deals.extract_deal(headline) is None
    stored = {"id": "f30c6d11e4d8f4ee", "deal_type": "exit", "stage": "announced", "target": "Know-How",
              "seller": "Outsourcing Firms", "headline": headline, "country": "MA", "countries": ["MA"],
              "announced": "2026-12-22", "sector": "media_tech", "sources": [{"title": headline, "url": "https://x.example/a"}]}
    assert "abstract noun" in deals.reclassify(stored)["excluded"]
    assert deals.not_a_deal("Skills Capital raises $5m", "Skills Capital") is None


def test_an_asset_known_only_by_its_size_is_named_after_its_owner():
    from src.engines import deals
    assert deals.name_anonymous_asset("185MW Solar PV project", "Zimplats") == "Zimplats 185MW Solar PV project"
    assert deals.name_anonymous_asset("1GW solar farm", "AIIM") == "AIIM 1GW solar farm"
    assert deals.name_anonymous_asset("180MW Ngonye hydropower project", "Lunzua") is None     # already named
    assert deals.name_anonymous_asset("54MW Bangweulu solar PV power plant", "XIAN Energy") is None
    assert deals.name_anonymous_asset("1GW solar farm", None) is None
    d = deals.extract_deal("Zimbabwe: Zimplats to Invest US$201 Million in 185MW Solar PV")
    assert d["target"] == "Zimplats 185MW Solar PV project"
    stored = {"id": "x", "deal_type": "equity_funding", "stage": "announced", "target": "1GW solar farm", "buyer": "AIIM",
              "headline": "Exclusive: Old Mutual's AIIM to invest in 1GW South Africa solar farm", "country": "ZA",
              "countries": ["ZA"], "announced": "2026-10-01", "sources": [{"title": "t", "url": "https://x.example/a"}]}
    assert deals.reclassify(stored)["target"] == "AIIM 1GW solar farm"


def test_power_built_for_the_buyers_own_use_is_not_a_financing():
    from src.engines import deals
    h = "Zimbabwe's Rainbow Tourism Group to Invests in 2MW Solar System To Reduce Energy Costs"
    assert deals.extract_deal(h) is None
    stored = {"id": "y", "deal_type": "equity_funding", "stage": "completed", "target": "2MW Solar System",
              "buyer": "Rainbow Tourism Group", "headline": h, "country": "ZW", "countries": ["ZW"], "announced": "2026-10-01",
              "sources": [{"title": h, "url": "https://x.example/b"}]}
    assert "own use" in deals.reclassify(stored)["excluded"]
    # the stored record lists the buyer itself as its only investor
    assert "own use" in deals.reclassify({**stored, "investors": ["Rainbow Tourism Group"]})["excluded"]
    # a different investor is outside funding, so the record stands
    assert "excluded" not in (deals.reclassify({**stored, "investors": ["Africa50"]}) or {})
    # an investor funding a project, with an outside instrument, still counts


def test_a_size_only_asset_named_after_its_owner_stays_live_on_every_later_pass():
    from src.engines import deals
    h = "Zimbabwe: Zimplats to Invest US$201 Million in 185MW Solar PV"
    rec = {"id": "x", "deal_type": "equity_funding", "stage": "announced", "target": "185MW Solar PV project", "buyer": "Zimplats",
           "investors": ["Zimplats"], "headline": h, "country": "ZW", "countries": ["ZW"], "announced": "2026-10-01",
           "sources": [{"title": h, "url": "https://x.example/a"}]}
    for _ in range(3):                                   # the record is read again by every ingestion run
        change = deals.reclassify(rec)
        assert change is None or "excluded" not in change
        rec = {**rec, **(change or {})}
    assert rec["target"] == "Zimplats 185MW Solar PV project"
