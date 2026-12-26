from src.engines import deals as dm


def deal(**kw):
    base = {"deal_type": "acquisition", "announced": "2026-04-23", "countries": [], "sources": [{"url": kw.get("headline", "")}]}
    return {**base, **kw}


def test_two_wordings_of_one_acquisition_are_one_transaction():
    a = deal(target="ROK", buyer="Canal+", headline="Canal+ acquires ROK studios as part of Africa expansion plans")
    b = deal(target="Leading Nigerian Studio ROK", buyer="CanalPlus", headline="Vivendi's CanalPlus Acquires Leading Nigerian Studio ROK")
    assert dm.strong_same_report(a, b)
    c = deal(target="Kenyan Label AI Records", buyer="UMG", headline="UMG Buys Majority Stake in Kenyan Label AI Records")
    d = deal(target="Kenyan Label AI Records", buyer="Universal Music Group", headline="Universal Music Group Purchases Stake")
    assert dm.strong_same_report(c, d)


def test_a_round_reported_by_its_lead_and_by_its_size_is_one():
    a = deal(deal_type="equity_funding", target="Arnergy Solar", buyer="CardinalStone",
             headline="CardinalStone leads investment in Nigeria's Arnergy Solar", announced="2025-04-15")
    b = deal(deal_type="equity_funding", target="Arnergy", buyer=None, amount_usd=18_000_000,
             headline="Nigeria's Arnergy Raises $18M to Scale Solar Lease Plans", announced="2025-04-14")
    assert dm.strong_same_report(a, b)


def test_different_buyers_amounts_countries_or_listings_stay_apart():
    sc1 = deal(target="Standard Chartered Bank Angola", buyer="Finibanco", headline="Finibanco adquire 60% do Standard Chartered Bank Angola")
    sc2 = deal(target="Standard Chartered", buyer="Access Bank", headline="Access Bank acquires Standard Chartered's subsidiaries in 5 African countries")
    assert not dm.strong_same_report(sc1, sc2)
    m1 = deal(target="MoMo", buyer="MTN Nigeria", amount_usd=4_699_232, headline="MTN Nigeria acquires stake in MoMo for N6.95bn")
    m2 = deal(target="MoMo PSB", buyer="MTN Nigeria", amount_usd=43_800_000, headline="MTN Nigeria Acquires Minority Stake in MoMo PSB for US$43.8 Million")
    assert not dm.strong_same_report(m1, m2)
    t1 = deal(target="Standard Chartered Tanzania", buyer="Access Bank", headline="Access Bank acquires Standard Chartered Tanzania operations")
    t2 = deal(target="Standard Chartered", buyer="Access Bank", headline="Access Bank takes over Standard Chartered in The Gambia", announced="2026-04-30")
    assert not dm.strong_same_report(t1, t2)
    i1 = deal(deal_type="ipo", target="Dangote", headline="Dangote Plans Fertiliser Listing After Refinery IPO")
    i2 = deal(deal_type="ipo", target="Dangote Petroleum Refinery", headline="Billionaire Dangote launches oil refinery 'people's IPO'")
    assert not dm.strong_same_report(i1, i2)


def test_reports_far_apart_or_of_a_different_kind_stay_apart():
    a = deal(target="Minet Botswana", deal_type="exit", seller="Africa Lighthouse Capital", announced="2026-07-07",
             headline="Africa Lighthouse Capital exits stake in Minet Botswana")
    b = deal(target="Minet", buyer="Adenia Partners", announced="2026-06-30", headline="Adenia Partners acquires Minet from Capitalworks")
    assert not dm.strong_same_report(a, b)                       # an exit and an acquisition a week apart
    c = deal(deal_type="equity_funding", target="Watu Credit", headline="Watu Credit Raises $7M")
    d = deal(deal_type="debt_financing", target="Watu Credit", headline="Watu Credit secures $7M loan")
    assert not dm.strong_same_report(c, d)


def test_stored_duplicates_are_folded_into_the_fuller_record():
    from src import hosted_market as hm
    a = deal(id="a", target="Arnergy Solar", deal_type="equity_funding", buyer="CardinalStone", announced="2025-04-15",
             headline="CardinalStone leads investment in Nigeria's Arnergy Solar")
    b = deal(id="b", target="Arnergy", deal_type="equity_funding", buyer=None, amount_usd=18_000_000, announced="2025-04-14",
             headline="Nigeria's Arnergy Raises $18M to Scale Solar Lease Plans")
    out = hm._reclassify_stored({"a": a, "b": b}, {})
    assert out["a"]["merged_into"] == "b"
    assert out["b"]["buyer"] == "CardinalStone" and len(out["b"]["sources"]) == 2


def test_a_sale_and_its_completed_acquisition_are_one_transaction():
    a = deal(deal_type="exit", target="Honeywell", seller="Oba Otudeko", amount_usd=51_645_719, announced="2022-05-03",
             headline="Oba Otudeko sells Honeywell for N22bn to repay age long loan to First Bank of Nigeria Holding")
    b = deal(target="Honeywell Flour Mills", buyer="FMN", announced="2022-04-30",
             headline="FMN completes acquisition of Honeywell Flour Mills")
    assert dm.strong_same_report(a, b)


def test_the_more_specific_target_name_is_kept():
    from src import hosted_market as hm
    a = deal(id="a", target="Kenyan Label AI Records", buyer="UMG", announced="2018-03-05",
             headline="UMG Buys Majority Stake in Kenyan Label AI Records")
    b = deal(id="b", target="Kenyan Label", buyer="Universal Music Group", announced="2018-03-04",
             headline="Universal Music Group Purchases Stake In Kenyan Label",
             sources=[{"url": "x"}, {"url": "y"}])
    out = hm._reclassify_stored({"a": a, "b": b}, {})
    assert out["a"]["merged_into"] == "b" and out["b"]["target"] == "Kenyan Label AI Records"


def test_a_mixed_equity_and_debt_round_reported_both_ways_is_one():
    a = deal(deal_type="debt_financing", target="Numida", amount_usd=12_300_000, announced="2022-09-28",
             headline="YC-backed fintech Numida raises $12.3M led by Serena Ventures to extend loans")
    b = deal(deal_type="equity_funding", target="Numida", amount_usd=12_846_154, announced="2022-09-28",
             headline="Numida secures $16.7 million CAD in Serena Ventures-led round")
    assert dm.strong_same_report(a, b)
    far = {**b, "amount_usd": 30_000_000}
    assert not dm.strong_same_report(a, far)                     # amounts too far apart: two different raises


def test_an_lp_commitment_and_the_fund_close_are_one_deal():
    from src.engines import deals as dm
    close = {"deal_type": "fund_raise", "announced": "2026-10-26", "target": "Tanmiya Capital", "amount": 130e6,
             "currency": "USD", "amount_usd": 130e6, "countries": ["EG"], "investors": ["EIB", "IFC"],
             "headline": "Tanmiya Capital closes second Egypt growth fund at $130m, backed by $37.5m EIB commitment"}
    lp = {"deal_type": "fund_raise", "announced": "2026-10-26", "target": "Tanmiya fund", "amount": 37.5e6,
          "currency": "USD", "amount_usd": 37.5e6, "countries": ["EG"], "investors": ["EIB"],
          "headline": "EIB invests $37.5m in Tanmiya fund as it reaches $130m close"}
    assert dm.strong_same_report(close, lp) and dm.strong_same_report(lp, close)
    # Without the close size, an LP's commitment to the same house's fund within weeks is still part of the close.
    other = {**lp, "headline": "EIB invests $37.5m in Tanmiya fund"}
    assert dm.strong_same_report(close, other)


def test_a_figure_is_never_a_party():
    from src.engines import deals as dm
    assert dm._not_a_party("USD 180m") and dm._not_a_party("$5 million") and not dm._not_a_party("CFM")
    assert not dm._not_a_party("3i") and not dm._not_a_party("54gene") and not dm._not_a_party("1776")
    assert dm._not_a_party("20M") and dm._not_a_party("Ksh.500") and dm._not_a_party("NGN 48B")
    fix = dm.reclassify({"deal_type": "fund_raise", "target": "USD 180m", "amount": 180e6, "currency": "USD",
                         "headline": "CFM raises over USD 180m at first close of South Africa H2 fund | Hydrogen News"})
    assert fix == {"target": "CFM"} or fix.get("target") == "CFM"
    assert "excluded" in dm.reclassify({"deal_type": "acquisition", "target": "Ksh.4", "buyer": "UNEP",
                                        "headline": "UNEP invests Ksh.4 billion to support Kenya’s climate action"})
    kept = dm.reclassify({"deal_type": "equity_funding", "target": "Twiga Foods", "investors": ["1776", "Wamda Capital"],
                          "headline": "Twiga Foods raises $10.3m in Series A Investment Round"})
    assert kept is None


def test_the_fund_close_is_kept_when_an_lp_commitment_folds_into_it():
    from src import hosted_market as hm
    close = {"id": "close", "deal_type": "fund_raise", "announced": "2026-10-26", "target": "Tanmiya Capital",
             "amount": 130e6, "currency": "USD", "amount_usd": 130e6, "countries": ["EG"], "investors": ["IFC"],
             "sources": [{"url": "https://a.example", "publisher": "A"}],
             "headline": "Tanmiya Capital closes second Egypt growth fund at $130m, backed by $37.5m EIB commitment"}
    lp = {"id": "lp", "deal_type": "fund_raise", "announced": "2026-10-26", "target": "Tanmiya fund", "amount": 37.5e6,
          "currency": "USD", "amount_usd": 37.5e6, "countries": ["EG"], "investors": ["EIB"],
          "sources": [{"url": f"https://b{i}.example", "publisher": f"B{i}"} for i in range(4)],
          "headline": "EIB invests $37.5m in Tanmiya fund as it reaches $130m close"}
    out: dict = {}
    hm._merge_stored_duplicates([close, lp], out)
    assert out["lp"]["merged_into"] == "close" and out["close"]["amount_usd"] == 130e6


def test_a_fund_and_its_manager_report_one_close():
    from src.engines import deals as dm
    fund = {"deal_type": "fund_raise", "announced": "2026-07-07", "target": "Kuramo Africa Opportunity Fund IV",
            "countries": [], "headline": "Kuramo Africa Opportunity Fund IV reaches first close"}
    manager = {"deal_type": "fund_raise", "announced": "2026-07-21", "target": "Kuramo Capital", "amount": 48e9,
               "currency": "NGN", "amount_usd": 31.6e6, "countries": ["NG"],
               "headline": "Kuramo Capital lands NGN 48B first close for Africa fund from Nigerian pensions"}
    assert dm.strong_same_report(fund, manager)
    assert not dm.strong_same_report(fund, {**manager, "headline": "Kuramo Capital lands NGN 48B final close"})
    assert dm._clean_name("Africa-focussed Kuramo Capital Management") == "Kuramo Capital Management"


def test_an_unreviewed_report_folds_into_the_reviewed_record_which_keeps_its_fields():
    from src import hosted_market as hm
    reviewed = deal(id="r", deal_type="equity_funding", target="Moove", amount_usd=250_000_000, round="series c",
                    investors=["Woven Capital", "Ion Pacific"], announced="2026-08-05", reviewed_on="2026-10-27", country="NG",
                    headline="Moove raises $250M in Series C round, valuation hits $2.1B")
    late = deal(id="u", deal_type="equity_funding", target="Moove", amount_usd=250_000_000, round="series c",
                investors=["Mubadala", "Ion Pacific"], announced="2026-05-08", country="NG",
                headline="Mobility Fintech Moove Secures $250m Series C Funding, Joins Unicorn Club",
                sources=[{"url": "https://example.com/moove"}])
    out = hm._reclassify_stored({"r": reviewed, "u": late}, {})
    assert out["u"]["merged_into"] == "r" and not out["r"].get("merged_into")
    assert out["r"]["investors"] == ["Woven Capital", "Ion Pacific"] and out["r"]["reviewed_on"] == "2026-10-27"
    assert any(s.get("url") == "https://example.com/moove" for s in out["r"]["sources"])
    # Two reviewed records are both a reviewer's call: neither is folded.
    out2 = hm._reclassify_stored({"r": reviewed, "u": {**late, "reviewed_on": "2026-10-28"}}, {})
    assert not out2.get("u", late).get("merged_into") and not out2.get("r", reviewed).get("merged_into")


def test_stored_purchase_under_the_business_and_its_owner_is_folded():
    from src import hosted_market as hm
    glovo = deal(id="g", target="Glovo", buyer="Uber", country="KE", countries=["KE"], announced="2026-07-17", stage="announced",
                 headline="Uber Buys Out Glovo, Its Biggest Rival in Kenya's Delivery Market")
    dh = deal(id="d", target="Delivery Hero", buyer="Uber", country="KE", countries=["KE"], announced="2026-07-16", stage="announced",
              headline="Uber to Acquire Delivery Hero's Food Delivery Business Across 50 Markets, Including Glovo Kenya")
    out = hm._reclassify_stored({"g": glovo, "d": dh}, {})
    assert {out["g"].get("merged_into"), out["d"].get("merged_into")} & {"g", "d"}


def test_an_acquisition_credited_to_a_company_and_to_its_unit_is_one():
    """'Payaza acquires Seesail' and "Payaza's ShopAza Acquires ... Seesail": the buyer of one report is named in the
    other's headline as the unit's owner."""
    a = deal(target="Seesail", buyer="Payaza", country="GH", countries=["GH"], announced="2026-11-24",
             headline="Payaza acquires Seesail to bring commerce tools and finance to Africa's small businesses")
    b = deal(target="Seesail", buyer="ShopAza", country="GH", countries=["GH"], announced="2026-11-24",
             headline="Payaza's ShopAza Acquires Ghanaian Commerce Startup Seesail")
    assert dm.strong_same_report(a, b) and dm.strong_same_report(b, a)
    # A different buyer not named in the other report is a different deal; so is a different target.
    c = deal(target="Seesail", buyer="Flutterwave", country="GH", countries=["GH"], announced="2026-11-25",
             headline="Flutterwave acquires Seesail")
    assert not dm.strong_same_report(a, c)
    d = deal(target="Kudi", buyer="ShopAza", country="GH", countries=["GH"], announced="2026-11-24",
             headline="Payaza's ShopAza acquires Kudi")
    assert not dm.strong_same_report(a, d)
    # More than a week apart, it stays apart.
    e = {**b, "announced": "2026-12-10"}
    assert not dm.strong_same_report(a, e)


def test_themes_are_added_corrected_and_left_off_reviewed_records():
    import src.hosted_market as hm
    base = {"deal_type": "debt_financing", "stage": "completed", "country": "ZA", "countries": ["ZA"], "announced": "2026-03-01",
            "sources": [{"title": "t", "url": "https://x.example/t"}]}
    new = {**base, "id": "n1", "target": "Teraco", "headline": "Teraco secures $442 mln loan for new data centre"}
    stale = {**base, "id": "s1", "target": "Acme Ltd", "headline": "Acme Ltd secures $5m loan", "themes": ["ai"]}
    done = {**base, "id": "r1", "target": "Vodacom", "headline": "Vodacom builds AI data centres", "reviewed_on": "2026-12-01"}
    out = hm._reclassify_stored({"n1": new, "s1": stale, "r1": done}, {})
    assert out["n1"]["themes"] == ["data_centres"]
    assert "themes" not in out["s1"]                         # the words no longer support the tag
    assert "r1" not in out                                    # a reviewer's record is not touched


def test_an_owner_named_asset_wrongly_excluded_is_restored_and_own_use_power_is_excluded_after_naming():
    import src.hosted_market as hm
    base = {"deal_type": "equity_funding", "stage": "announced", "country": "ZW", "countries": ["ZW"], "announced": "2026-10-01",
            "sources": [{"title": "t", "url": "https://x.example/t"}]}
    wrong = {**base, "id": "z1", "target": "Zimplats 185MW Solar PV project", "buyer": "Zimplats", "investors": ["Zimplats"],
             "headline": "Zimbabwe: Zimplats to Invest US$201 Million in 185MW Solar PV",
             "excluded": "reclassified: the target names no company (a place, a project, an asset or a sentence)"}
    own_use = {**base, "id": "r1", "target": "Rainbow Tourism Group 2MW Solar System", "buyer": "Rainbow Tourism Group",
               "investors": ["Rainbow Tourism Group"],
               "headline": "Zimbabwe's Rainbow Tourism Group to Invests in 2MW Solar System To Reduce Energy Costs"}
    out = hm._reclassify_stored({"z1": wrong, "r1": own_use}, {})
    assert "excluded" not in out["z1"] and out["z1"]["target"] == "Zimplats 185MW Solar PV project"
    assert "own use" in out["r1"]["excluded"]
