"""Buyer, amount, stage and capital-spending checks read from the headline (31 December 2026 audit)."""
from src.engines import deals


def deal(**kw):
    base = {"deal_type": "equity_funding", "stage": "completed", "country": "NG", "sources": [{"url": "u"}]}
    return {**base, **kw}


def test_a_borrower_is_not_its_own_buyer():
    d = deal(deal_type="debt_financing", target="UBA", buyer="UBA", headline="UBA Gets $150m Trade Finance Facility From Afreximbank")
    assert (deals.reclassify(d) or {}).get("buyer", "x") is None


def test_a_company_is_not_its_own_investor():
    d = deal(target="Kobo360", buyer="Kobo360", investors=["Kobo360", "TLcom"], headline="Kobo360 raises US$ 30M, sets its sights on trade")
    fix = deals.reclassify(d)
    assert fix["buyer"] is None and fix["investors"] == ["TLcom"]


def test_an_acquirer_that_matches_nothing_is_untouched():
    d = deal(deal_type="acquisition", target="Imperial", buyer="DP World", headline="DP World acquires Imperial")
    assert "buyer" not in (deals.reclassify(d) or {})


def test_a_total_over_a_year_is_not_the_deal_amount():
    d = deal(deal_type="debt_financing", target="Africa", amount=9.4e9, amount_usd=9.4e9, headline="IFC Grants $9.4bn Financing To Africa In 1yr")
    fix = deals.field_fixes(d)
    assert fix["amount_usd"] is None and fix["amount"] is None


def test_a_loan_tenor_keeps_its_amount():
    d = deal(deal_type="debt_financing", target="Banque Misr", amount=5e8, amount_usd=5e8, headline="Banque Misr lands $500M loan over five years from AFC")
    assert "amount_usd" not in deals.field_fixes(d)


def test_the_figure_that_sizes_the_target_is_not_the_purchase_price():
    d = deal(deal_type="acquisition", target="MTN fintech", amount_usd=5.2e9, headline="Mastercard to buy stake in MTN's $5.2B fintech business")
    assert deals.field_fixes(d)["amount_usd"] is None


def test_a_valuation_stored_as_the_amount_is_dropped():
    d = deal(target="X", amount_usd=2.1e9, reported_valuation_usd=2.1e9, headline="X raises funding, valuation hits $2.1B")
    assert deals.field_fixes(d)["amount_usd"] is None


def test_a_raise_keeps_its_amount_beside_a_valuation():
    d = deal(target="Moove", amount_usd=2.5e8, reported_valuation_usd=2.1e9, headline="Moove raises $250M in Series C round, valuation hits $2.1B")
    assert "amount_usd" not in deals.field_fixes(d)


def test_plans_are_announced_not_completed():
    for h in ["Dubai's DP World set to complete takeover of South Africa's Imperial on March 14",
              "Sidi Kerir Petrochemicals aims to complete acquisition of Ethydco this quarter: Sources",
              "TGS Will Finalise its Walvis Basin 3D Seismic Acquisition in April 2027",
              "Nigeria's Dangote Refinery Aims to Raise $5B With October Listing"]:
        assert deals.field_fixes(deal(headline=h))["stage"] == "announced"


def test_a_completed_deal_with_a_later_plan_stays_completed():
    for h in ["Cleopatra Hospital completes Queens acquisition, plans to increase capacity",
              "MiH secures R4.5 billion from GEM; intends to acquire majority of Sable Mining"]:
        assert "stage" not in deals.field_fixes(deal(headline=h))


def test_own_capital_spending_is_excluded():
    d = deal(target="MTN", headline="MTN Invests N4.55 Trillion Investment in Fixed Assets in Nigeria")
    assert "capital spending" in deals.capex_not_financing(d)


def test_a_company_funded_by_others_is_not_capex():
    d = deal(target="Kobo360", headline="Investors back Kobo360 to buy fixed assets for its trucks")
    assert deals.capex_not_financing(d) is None


def test_taking_over_a_role_is_not_a_deal_plan():
    h = "Elumelu Increases Stake In Seplat Energy To 22.05%, Poised To Take Over As Chairman In January 2027"
    assert "stage" not in deals.field_fixes(deal(headline=h))


def test_amounts_the_parser_used_to_miss():
    assert deals.parse_amounts("Vitol snaps up Vivo Energy in $2.3 bln deal") == [(2.3e9, "USD")]
    assert deals.parse_amounts("Cipla sells 51% stake for $25-M") == [(25e6, "USD")]
    assert deals.parse_amounts("Sanlam invests N$17.7m in Rewards") == [(17.7e6, "NAD")]
    assert deals.parse_amounts("raises N5 million seed") == [(5e6, "NGN")]


def test_a_stored_record_without_an_amount_gets_the_headline_figure():
    d = deal(deal_type="acquisition", target="Vivo Energy", announced="2026-03-01", amount=None, amount_usd=None,
             headline="Oil trader Vitol snaps up UK's Vivo Energy in $2.3 bln deal")
    fix = deals.field_fixes(d)
    assert fix["amount_usd"] == 2.3e9 and fix["currency"] == "USD"


def test_a_figure_that_is_not_the_deal_is_not_restored():
    d = deal(deal_type="acquisition", target="MTN fintech", headline="Mastercard to buy stake in MTN's $5.2B fintech business")
    assert "amount_usd" not in deals.field_fixes(d)


def test_the_lender_a_loan_headline_names_is_recorded():
    d = deal(deal_type="debt_financing", target="Guicopres Guinea",
             headline="Guicopres Guinea gets EUR 50 million Afreximbank facility for road construction")
    assert deals.field_fixes(d)["buyer"] == "Afreximbank"
    d = deal(deal_type="debt_financing", target="Vista Bank Guinée",
             headline="Vista Bank Guinée obtient un prêt de 12 millions de dollars de la part de Shelter Afrique")
    assert deals.field_fixes(d)["investors"] == ["Shelter Afrique"]


def test_a_bond_or_a_missing_lender_is_not_guessed():
    for h in ["Dimension Data Nigeria Raises N20 Billion Bond to Boost Digital Capacity", "Eskom gets R15 billion loan"]:
        assert "buyer" not in deals.field_fixes(deal(deal_type="debt_financing", target="X", headline=h))


def test_a_programme_approval_total_is_not_one_deal():
    d = deal(deal_type="debt_financing", target="Nigeria", amount_usd=17e9, amount=17e9,
             headline="Afreximbank has Approved $17 Billion in Financing to Nigeria, Bank Chief Tells President")
    assert deals.field_fixes(d)["amount_usd"] is None


def test_a_lenders_loan_to_an_unnamed_government_is_public_finance():
    d = {"deal_type": "debt_financing", "target": "NDB", "buyer": "New Development Bank", "stage": "completed",
         "headline": "NDB signs USD 200 million loan with government to support water infrastructure"}
    assert "public finance" in deals.reclassify(d)["excluded"]


def test_a_lender_that_borrows_from_a_company_is_not_called_public_finance():
    d = {"deal_type": "debt_financing", "target": "Afreximbank", "stage": "completed",
         "headline": "Afreximbank signs $500M loan with KfW"}
    assert "excluded" not in (deals.reclassify(d) or {})


def _deal(dt, target, headline, buyer=None, stage="completed", **kw):
    return {"deal_type": dt, "target": target, "buyer": buyer, "stage": stage, "headline": headline,
            "announced": "2026-12-01", "sources": [{"url": "u"}], "country": "NG", "amount": None, **kw}


def test_two_companies_in_one_acquisition_keep_the_first_and_note_the_second():
    got = deals.reclassify(_deal("acquisition", "Distell and Namibia Breweries",
                                 "Heineken completes Distell and Namibia Breweries acquisition", "Heineken"))
    assert got["target"] == "Distell" and got["also_targets"] == ["Namibia Breweries"]


def test_a_company_and_a_country_is_one_business_and_stays():
    d = _deal("acquisition", "DHL Côte d’Ivoire et Sénégal", "Un entrepreneur rachète DHL Côte d’Ivoire et Sénégal", "Stéphane Eholié")
    assert "excluded" not in deals.reclassify(d) and deals.reclassify(d)["target"] == "DHL Côte d’Ivoire et Sénégal"


def test_two_countries_stay_excluded():
    assert "excluded" in deals.reclassify(_deal("debt_financing", "Ethiopia and China", "Ethiopia and China sign USD 39 Million Debt Waiver"))


def test_the_reviewed_headline_list_names_the_company_a_fragment_stood_for():
    assert deals.reclassify(_deal("equity_funding", "Tycoon Hassan Grova", "Tycoon Hassan Allam's blank-check firm Grova raises EGP90m"))["target"] == "Grova"
    assert deals.reclassify(_deal("acquisition", "Shares GRA", "As Tullow Acquires EO Group Shares GRA Moves To Tax Deal", "Tullow"))["target"] == "EO Group"
    assert deals.reclassify(_deal("debt_financing", "Expand Non-oil Export Capacity",
                                  "Afreximbank Approves $30m NEXIM Facility to Expand Non-oil Export Capacity for MSMEs", "Afreximbank"))["target"] == "NEXIM"


def test_an_acquirer_stored_as_its_own_target_gets_the_company_bought():
    got = deals.reclassify(_deal("acquisition", "Gold Fields", "Gold Fields acquires stake in Asanko gold mine in Ghana", "Gold Fields", "announced"))
    assert got["target"] == "Asanko"


def test_an_unnamed_company_sold_is_described_never_the_buyer():
    got = deals.reclassify(_deal("exit", "SPE Capital", "Adenia Capital sells African payments industry player to SPE Capital", "SPE Capital", "announced"))
    assert got["target"] == "Undisclosed african payments industry player"


def test_a_cross_listing_plan_is_not_completed():
    assert deals.reclassify(_deal("ipo", "BK", "BK Plans to Cross-list on the Nairobi Securities Exchange"))["stage"] == "announced"


def test_a_valuation_cleared_from_the_amount_is_not_restored_from_the_headline():
    d = _deal("equity_funding", "Charikaty", "Charikaty Raises Pre-Seed Funding at €3 Million Valuation", amount_usd=None)
    assert "amount" not in (deals.reclassify(d) or {}) or deals.reclassify(d)["amount"] is None


def _reviewed(**kw):
    return {**_deal("debt_financing", "Drive Finance", "Drive Finance raises EGP 1.5bn through bond issuance to fund expansion",
                    "Drive Finance", investors=["Drive Finance"]), "reviewed_on": "2026-11-11", **kw}


def test_a_reviewed_record_still_loses_its_borrower_as_buyer():
    fix = deals.reviewed_field_fixes(_reviewed())
    assert fix["buyer"] is None and fix["investors"] == []


def test_a_field_the_review_touched_is_left_alone():
    d = _reviewed(review_previous={"buyer": "Somebody"})
    assert "buyer" not in deals.reviewed_field_fixes(d)


def test_a_record_the_owner_corrected_by_hand_is_never_changed():
    assert deals.reviewed_field_fixes(_reviewed(reviewed_by="owner")) == {}


def test_a_reviewed_plan_is_not_completed_unless_the_review_set_the_stage():
    d = _deal("ipo", "Dangote Refinery", "Nigeria's Dangote Refinery Aims to Raise $5B With October Listing", reviewed_on="2026-10-27")
    assert deals.reviewed_field_fixes(d)["stage"] == "announced"
    assert "stage" not in deals.reviewed_field_fixes({**d, "review_previous": {"stage": "completed"}})


def test_a_reviewed_amount_is_only_cleared_never_restored():
    d = _deal("equity_funding", "Acme", "Acme raises $5M seed", reviewed_on="2026-11-01", amount=None, amount_usd=None)
    assert deals.reviewed_field_fixes(d) == {}


def test_the_ingest_pass_applies_them_to_stored_reviewed_records():
    from src import hosted_market as hm
    d = {**_reviewed(), "id": "a" * 16, "countries": ["EG"], "country": "EG", "sector": "banking"}
    out = hm._reclassify_stored({d["id"]: d}, {d["id"]: d})
    assert out[d["id"]]["buyer"] is None and out[d["id"]]["reviewed_on"] == "2026-11-11"


def test_a_name_with_an_exclamation_mark_is_not_cut_to_its_last_word():
    d = _deal("acquisition", "Food Concepts", "Yum! Brands Acquires Stake in Nigerian Restaurant Group Food Concepts", "Brands", "announced")
    assert deals.reclassify(d)["buyer"] == "Yum! Brands"
    assert "buyer" not in (deals.reclassify({**d, "buyer": "Yum! Brands"}) or {})


def test_a_parent_and_its_brand_fold_into_one_deal():
    from src import hosted_market as hm
    a = {**_deal("acquisition", "Chicken Republic", "KFC Owner Yum! Brands to Acquire Controlling Stake in Chicken Republic Parent Company",
                 "Brands", "completed"), "id": "5" * 16, "announced": "2026-12-30", "country": "NG",
         "sources": [{"url": "u1"}, {"url": "u2"}, {"url": "u3"}]}
    b = {**_deal("acquisition", "Food Concepts", "Yum! Brands Acquires Stake in Nigerian Restaurant Group Food Concepts", "Brands", "announced"),
         "id": "6" * 16, "announced": "2026-12-31", "country": "NG", "sources": [{"url": "u4"}]}
    out: dict = {}
    hm._fold_parent_and_brand([a, b], out)
    assert out[b["id"]]["merged_into"] == a["id"]
    keep = out[a["id"]]
    assert keep["target"] == "Food Concepts" and keep["also_targets"] == ["Chicken Republic"]
    assert keep["buyer"] == "Yum! Brands" and len(keep["sources"]) == 4


def test_two_unrelated_targets_of_one_buyer_do_not_fold():
    from src import hosted_market as hm
    a = {**_deal("acquisition", "Alpha Foods", "Yum! Brands buys Alpha Foods", "Yum! Brands"), "id": "a" * 16, "country": "NG"}
    b = {**_deal("acquisition", "Beta Grill", "Yum! Brands buys Beta Grill", "Yum! Brands"), "id": "b" * 16, "country": "NG"}
    out: dict = {}
    hm._fold_parent_and_brand([a, b], out)
    assert out == {}


def test_two_names_for_one_target_fold_when_listed_and_the_buyer_matches():
    from src import hosted_market as hm
    a = {**_deal("acquisition", "Distell Nigeria", "Nigerian Breweries completes acquisition of Distell Nigeria", "Nigerian Breweries"),
         "id": "d" * 16, "announced": "2024-06-01", "country": "NG", "sources": [{"url": "u1"}]}
    b = {**_deal("acquisition", "Distel Wines and Spirit Nigeria Limited", "Nigerian Breweries acquires 80% stake in Distel Wines and Spirit Nigeria Limited", "Nigerian Breweries"),
         "id": "e" * 16, "announced": "2024-06-03", "country": "NG", "sources": [{"url": "u2"}, {"url": "u3"}]}
    out: dict = {}
    hm._fold_parent_and_brand([a, b], out)
    assert out[a["id"]]["merged_into"] == b["id"] and out[b["id"]]["target"] == "Distell Nigeria"
    assert "also_targets" not in out[b["id"]] and len(out[b["id"]]["sources"]) == 3


def test_a_listed_pair_with_another_buyer_does_not_fold():
    from src import hosted_market as hm
    a = {**_deal("acquisition", "Tonaton", "Jiji acquires Tonaton", "Jiji"), "id": "f" * 16, "announced": "2022-02-10", "country": "GH"}
    b = {**_deal("acquisition", "Undisclosed ecommerce firm", "Other Co buys ecommerce firm", "Other Co"), "id": "g" * 16, "announced": "2022-02-12", "country": "GH"}
    out: dict = {}
    hm._fold_parent_and_brand([a, b], out)
    assert out == {}


def test_two_aliases_of_one_main_name_fold_together():
    from src import hosted_market as hm
    a = {**_deal("acquisition", "National Bank", "Nigeria's Access Bank completes acquisition of National Bank", "Access Bank"),
         "id": "h" * 16, "announced": "2025-05-31", "country": "NG", "sources": [{"url": "u1"}]}
    b = {**_deal("acquisition", "NBK", "Moniepoint gets approval to acquire another bank after Access Bank bought NBK", "Access Bank"),
         "id": "i" * 16, "announced": "2025-06-03", "country": "NG", "sources": [{"url": "u2"}]}
    out: dict = {}
    hm._fold_parent_and_brand([a, b], out)
    assert out[b["id"]]["merged_into"] == a["id"] and len(out[a["id"]]["sources"]) == 2
