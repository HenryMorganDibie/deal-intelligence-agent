from src.engines import deals as dl


def _x(title):
    return dl.extract_deal(title, "", published="2026-01-01", publisher="x", url="", country_hint=None,
                           africa_source=True, rates=lambda c, y: None)


def test_bank_raising_money_is_borrowing():
    d = _x("Absa Bank secures $150 million to provide trade financing to Africa’s small businesses")
    assert d and d["deal_type"] == "debt_financing"


def test_project_raise_is_borrowing():
    d = _x("Côte d’Ivoire : la PETROCI lève 305 millions d'euros pour le projet pétro-gazier Baleine")
    assert d and d["deal_type"] == "debt_financing"


def test_equity_wording_keeps_equity():
    d = _x("Nigerian neobank Kuda raises $25 million Series B equity round")
    assert d and d["deal_type"] == "equity_funding"
    d = _x("Moniepoint raises $110 million from investors")
    assert d and d["deal_type"] == "equity_funding"


def test_company_loan_headlines_are_found_as_debt():
    for title, target in [
        ("Yoco secures R1.6bn credit facility from Victory Park Capital", "Yoco"),
        ("Horizon Egypt secures EGP 15.5bn financing from NBE, Ajman Bank for SA’ADA New Cairo", "Horizon Egypt"),
        ("EBRD Provides $265 Million Loan for Nefer Minya Solar", "Nefer Minya Solar"),
    ]:
        d = dl.extract_deal(title, "", published="2026-11-05", publisher="x", url="", country_hint="EG",
                            africa_source=False, rates=lambda c, y: None)
        assert d and d["deal_type"] == "debt_financing" and d["target"] == target, title


def test_seed_financing_is_not_debt():
    d = _x("Nigerian fintech Paylode secures $2m seed financing")
    assert not d or d["deal_type"] == "equity_funding"


def test_exploration_raise_stays_equity():
    for title in ["Vantage Metals raises $1.5m for Botswana exploration project",
                  "Vantage Metals Secures $1.5M Placement for Botswana Copper Project"]:
        d = dl.extract_deal(title, "", published="2026-12-14", publisher="x", url="", country_hint="BW",
                            africa_source=True, rates=lambda c, y: None)
        assert d and d["deal_type"] == "equity_funding", title


def test_a_stored_equity_record_that_reports_secured_financing_is_retyped_as_debt():
    from src.engines import deals
    stored = {"headline": "Allied Chemicals secures US$17M financing for fertilizer blen ...",
              "deal_type": "equity_funding", "target": "Allied Chemicals", "country": "ET", "amount_usd": 17e6, "sources": []}
    assert deals.reclassify(stored) == {"deal_type": "debt_financing", "round": None}


def test_secured_financing_that_is_a_named_equity_round_stays_equity():
    from src.engines import deals
    for headline in ("PowerGen secures $55 million for its new financing round",
                     "Acme secures seed financing of $2M", "Zed secures growth financing from Partech"):
        assert deals.round_kind(headline) != "debt_financing", headline


def test_a_development_lender_backing_a_private_equity_manager_is_a_fund_commitment():
    from src.engines import deals
    stored = {"headline": "EBRD Backs Helios With $75 Million to Fuel African Growth", "deal_type": "equity_funding",
              "target": "Helios", "buyer": "EBRD", "investors": ["EBRD"], "amount_usd": 75e6, "sources": []}
    assert deals.reclassify(stored) == {"deal_type": "fund_raise", "round": None}


def test_backing_an_operating_company_or_buying_a_stake_in_a_manager_portfolio_stays_equity():
    from src.engines import deals
    base = {"deal_type": "equity_funding", "buyer": "EBRD", "investors": ["EBRD"], "amount_usd": 75e6, "sources": []}
    assert deals.reclassify({**base, "headline": "EBRD backs Jumia with $75 million", "target": "Jumia"}) is None
    assert deals.reclassify({**base, "headline": "Helios acquires 49% stake in Merec", "target": "Merec"}) is None
    # A private-equity manager backing a company is an investment, not a commitment to the manager.
    assert deals.reclassify({**base, "headline": "Helios backs Zed with $5 million", "target": "Zed",
                             "buyer": "Helios", "investors": ["Helios"]}) is None


def test_a_status_phrase_is_not_a_target_and_the_headline_is_not_a_deal():
    from src.engines import deals
    t = "S&P Global Acquires African Rating Agency Previously Identified as Potential Entrant to Ethiopian Market"
    assert deals.extract_deal(t, "", published="2026-12-14", publisher="Birr Metrics", country_hint="ET", africa_source=True) is None
    named = deals.extract_deal("Absa Acquires Kenyan Lender Jubilee Previously Reported Stake", "", published="2026-12-14",
                               publisher="x", country_hint="KE", africa_source=True)
    assert named and named["buyer"] == "Absa"


def test_a_stored_status_phrase_target_is_excluded_but_a_named_company_is_kept():
    from src.engines import deals
    stored = {"id": "x", "target": "Previously Identified", "buyer": "S&P Global", "deal_type": "acquisition",
              "headline": "S&P Global Acquires African Rating Agency Previously Identified as Potential Entrant to Ethiopian Market"}
    assert "status phrase" in deals.reclassify(stored)["excluded"]
    kept = {**stored, "target": "Jubilee", "headline": "Absa Acquires Jubilee"}
    assert "excluded" not in (deals.reclassify(kept) or {})


def test_clause_and_programme_targets_are_not_recorded_as_companies():
    from src.engines import deals
    for title, country in [("CBK Takes Over Popular Kenyan Bank After It Faced Cash Shortage", "KE"),
                           ("MTN Ghana Invests In Ghanaian Entrepreneurs Through Business Pitch Competition", "GH")]:
        assert deals.extract_deal(title, "", published="2026-12-10", publisher="x", country_hint=country, africa_source=True) is None
    stored = {"id": "1", "target": "After It Faced Cash Shortage", "buyer": "CBK", "deal_type": "acquisition",
              "headline": "CBK Takes Over Popular Kenyan Bank After It Faced Cash Shortage"}
    assert "clause or programme" in deals.reclassify(stored)["excluded"]


def test_a_target_cut_from_the_middle_of_the_headline_is_the_asset_after_the_verb():
    from src.engines import deals
    assert deals.fix_target("Gas Acquires Liberia Deepwater Prospect") == ("Liberia Deepwater Prospect", False)
    stored = {"id": "2", "target": "Gas Acquires Liberia Deepwater Prospect", "buyer": "Bounty Oil & Gas", "deal_type": "acquisition",
              "headline": "Bounty Oil & Gas Acquires Liberia Deepwater Prospect, Secures $3.5 Million Placement"}
    assert deals.reclassify(stored)["target"] == "Liberia Deepwater Prospect"
    kept = {"id": "3", "target": "Kavango Resources Completes Nara Gold Project", "buyer": "Kavango Resources", "deal_type": "acquisition",
            "headline": "Kavango Resources Completes Nara Gold Project Acquisition in Zimbabwe"}
    assert deals.reclassify(kept)["target"] == "Nara Gold Project"


def test_italian_company_suffix_keeps_its_capitals():
    from src.engines import deals
    fixed = deals.reclassify({"id": "4", "target": "B.F S.P.a", "buyer": "ARUM S.P.a", "deal_type": "acquisition",
                              "headline": "ARUM S.P.A acquires B.F S.P.A, Competition Authority of Kenya approves"})
    assert fixed["target"] == "B.F S.P.A" and fixed["buyer"] == "ARUM S.P.A"


def test_a_running_total_is_not_the_size_of_the_round():
    from src.engines import deals
    assert deals.deal_amount("Terra Industries raises $18M, closing its $52 million seed round") == (18000000.0, "USD")
    assert deals.deal_amount("Acme raises $5M") == (5000000.0, "USD")
    stored = {"id": "t", "target": "Terra Industries", "deal_type": "equity_funding", "round": "seed", "amount": 52e6,
              "amount_usd": 52e6, "currency": "USD", "announced": "2026-08-17",
              "headline": "Terra Industries raises $18M, closing its $52 million seed round"}
    assert deals.reclassify(stored)["amount_usd"] == 18000000.0


def test_a_lender_that_only_lends_backing_a_company_is_a_debt_facility_not_an_equity_round():
    from src.engines import deals
    stored = {"id": "c", "target": "Complete Farmer", "buyer": "Symbiotics", "deal_type": "equity_funding", "amount_usd": 5e6,
              "headline": "Symbiotics Backs Ghana's Agritech Complete Farmer with $5M to Boost Smallholder Farmer Connectivity"}
    assert deals.reclassify(stored)["deal_type"] == "debt_financing"
    equity = {**stored, "headline": "Symbiotics takes an equity stake in Complete Farmer"}
    assert "deal_type" not in (deals.reclassify(equity) or {})


def test_one_series_a_reported_again_months_later_under_a_longer_name_is_one_deal():
    from src.engines import deals
    first = {"id": "1", "announced": "2026-08-18", "deal_type": "equity_funding", "target": "Jem", "round": "series a",
             "amount_usd": 8.4e6, "buyer": None, "country": "ZA",
             "headline": "SA HR startup Jem raises $8.4m Series A funding round to support product expansion"}
    later = {**first, "id": "2", "announced": "2026-11-23", "target": "Jem HR",
             "headline": "Jem HR Closes $8.4M Series A To Scale Deskless Workforce Platform Across Africa"}
    assert deals.strong_same_report(first, later)
    other_round = {**later, "round": "series b", "amount_usd": 20e6}
    assert not deals.strong_same_report(first, other_round)


def test_a_physical_facility_in_a_raise_headline_is_not_a_loan():
    from src.engines import deals
    h = "Nigeria's Terra raises $18M, opens an office in London and facility in Ghana"
    got = deals.extract_deal(h, "", published="2026-08-17", publisher="x", country_hint="NG", africa_source=True)
    assert got and got["deal_type"] == "equity_funding"
    stored = {"id": "a", "target": "Terra", "deal_type": "debt_financing", "amount_usd": 18e6, "headline": h}
    assert deals.reclassify(stored) == {"deal_type": "equity_funding"}
    seed = {"id": "b", "target": "Terra Industries", "deal_type": "debt_financing", "round": "seed", "amount_usd": 18e6,
            "headline": "Terra Industries raises $18M, closing its $52 million seed round"}
    assert deals.reclassify(seed) == {"deal_type": "equity_funding"}
    real = {"id": "c", "target": "Dangote", "deal_type": "debt_financing", "amount_usd": 5e7, "headline": "Dangote secures $50M loan facility"}
    assert not deals.reclassify(real)


def test_terrahaptix_is_terra_industries_under_its_old_name():
    from src.engines import deals
    old = {"id": "1", "announced": "2026-01-12", "deal_type": "equity_funding", "target": "Terrahaptix", "amount_usd": 11.75e6,
           "country": "NG", "headline": "Terrahaptix Raises $11.75m for Cross-Border Security, Counter-Terrorism"}
    new = {**old, "id": "2", "target": "Terra Industries", "amount_usd": 12e6, "round": "seed",
           "headline": "Terra Industries raises $12M to become 'Africa's first neo-prime'"}
    assert deals.strong_same_report(old, new)


def test_credit_facility_headline_is_not_a_physical_facility():
    from src.engines import deals
    stored = {"deal_type": "equity_funding", "target": "Zenith Bank", "country": "ET",
              "headline": "Zenith Bank Secures 450 Million Dollars In Credit Facility"}
    assert deals.reclassify(stored)["deal_type"] == "debt_financing"
    # and the debt type is stable: it is not read back as an equity round on the next pass
    assert deals.reclassify({**stored, "deal_type": "debt_financing"}) is None


def test_secures_money_in_credit_is_debt_but_a_credit_product_round_is_not():
    from src.engines import deals
    assert deals.round_kind("Uganda-based SolarNow secures $9 million in credit to expand across the country") == "debt_financing"
    assert deals.round_kind("Acme raises $5M in debt to expand") == "debt_financing"
    assert deals.round_kind("Acme raises $5M seed round in new credit scoring push") is None


def test_merged_duplicate_follows_the_rules_for_its_type():
    from src import hosted_market
    kept = {"id": "k1", "deal_type": "equity_funding", "target": "Terra Industries", "country": "NG", "announced": "2026-08-17",
            "headline": "Terra raises $18M seed", "amount_usd": 18000000, "sources": []}
    dup = {"id": "d1", "deal_type": "debt_financing", "target": "Terra", "country": "NG", "announced": "2026-08-17",
           "merged_into": "k1", "amount_usd": 18000000, "sources": [],
           "headline": "Nigeria’s Terra raises $18M, opens an office in London and facility in Ghana"}
    out = hosted_market._reclassify_stored({"k1": kept, "d1": dup}, {})
    assert out["d1"]["deal_type"] == "equity_funding" and out["d1"]["merged_into"] == "k1"


def test_commercial_paper_abbreviation_is_debt():
    from src.engines import deals
    assert deals.round_kind("Sycamore Raises N6.89bn via CP, Offer Oversubscribed by 230%") == "debt_financing"
    assert deals.round_kind("Acme raises $4M seed from CP Ventures") is None


def test_equity_investors_from_other_coverage_do_not_stay_on_a_commercial_paper_issue():
    from src.engines import deals
    stored = {"deal_type": "equity_funding", "target": "Sycamore", "country": "NG", "round": "seed",
              "headline": "Sycamore Raises N6.89bn via CP, Offer Oversubscribed by 230%",
              "investors": ["Coatue"], "lead_investors": ["Coatue"], "investor_evidence": [{"name": "Coatue"}],
              "parties_checked": {"v": 2, "status": "investors_found", "via": "other_coverage"}}
    change = deals.reclassify(stored)
    assert change["deal_type"] == "debt_financing" and change["investors"] == []
    # investors read from the record's own article are kept
    own = {**stored, "parties_checked": {"v": 2, "status": "investors_found"}}
    assert "investors" not in deals.reclassify(own)


def test_borrowed_investors_are_cleared_from_a_record_already_stored_as_debt():
    from src.engines import deals
    stored = {"deal_type": "debt_financing", "target": "Sycamore", "country": "NG",
              "headline": "Sycamore Raises N6.89bn via CP, Offer Oversubscribed by 230%",
              "investors": ["Coatue"], "parties_checked": {"v": 2, "status": "investors_found", "via": "other_coverage"}}
    assert deals.reclassify(stored) == {"investors": [], "lead_investors": [], "investor_evidence": []}
    assert deals.reclassify({**stored, "investors": []}) is None


def _re(headline, **fields):
    deal = {"deal_type": "equity_funding", "target": "Acme", **fields}
    return dl._reclassify_type(deal, headline)


def test_lending_institution_figure_is_debt_not_equity():
    r = _re("NNPC gets $1bn from Afreximbank")
    assert r and r["deal_type"] == "debt_financing"
    r = _re("OPIC injects $200M into Union Bank")
    assert r and r["deal_type"] == "debt_financing"


def test_lending_institution_with_equity_or_investment_wording_is_left_alone():
    assert _re("Afreximbank takes equity stake in Acme") is None
    assert _re("Afreximbank invests $50m in Acme") is None
    assert _re("Acme raises Series A led by AfDB") is None
    assert _re("IFC invests $30m in Acme") is None


def test_sovereign_and_person_targets_are_not_companies():
    for t in ("Ruto", "Musawa", "The Arab Republic of Egypt", "État du Niger", "Republic of Kenya"):
        assert dl.not_a_deal("Some headline", t, "debt_financing"), t
    for t in ("Eurobond", "Pourquoi TGCC", "2036 Eurobond"):
        assert dl.not_a_deal("Some headline", t, "debt_financing"), t


def test_ordinary_company_targets_are_kept():
    for t in ("Rutopia Farms", "Bondi Capital", "Kuda", "Republic Bank", "Notes Africa"):
        assert dl.not_a_deal("Acme raises $5m", t, "equity_funding") is None, t


def test_lender_needs_a_facility_word_to_make_a_record_debt():
    assert _re("AfDB backs Hyphen with $10M green hydrogen project") is None
    r = _re("Veenocks Gets $117m from Afreximbank for Porcelain Tiles Production")
    assert r and r["deal_type"] == "debt_financing"


def test_lender_backing_a_vc_house_is_a_fund_close_not_a_loan():
    d = {"deal_type": "debt_financing", "target": "Breega", "investors": ["AfDB"]}
    r = dl._reclassify_type(d, "Breega Nets $8.5m From AfDB as Development Bank Ramps Up VC Appetite")
    assert r and r["deal_type"] == "fund_raise"
    d = {"deal_type": "debt_financing", "target": "Acme", "investors": ["AfDB"]}
    assert dl._reclassify_type(d, "AfDB approves $20m loan for Acme venture") is None


def test_lender_bloc_and_asset_targets_are_not_borrowing_companies():
    for t in ("Guyana", "CARICOM", "Port of Cotonou"):
        assert dl.not_a_deal("Some headline", t, "debt_financing"), t
    # A lender captured as the target hides a real borrower: it is not dropped.
    for t in ("Afreximbank", "AFC and Afreximbank", "AfDB", "Africa Finance Corporation"):
        assert dl.not_a_deal("UBA gets $150m trade finance facility from Afreximbank", t, "debt_financing") is None, t
    for t in ("Afrimax", "Guyana Gold Holdings", "Portfolio Capital", "AFC Holdings Nigeria", "Boadicea Foods"):
        assert dl.not_a_deal("Acme gets $5m loan", t, "debt_financing") is None, t


def test_exclusion_written_by_the_lender_target_rule_is_lifted():
    from src import hosted_market as hm
    stored = {"id": "a1", "deal_type": "debt_financing", "target": "Afreximbank", "headline": "UBA gets $150m trade finance facility from Afreximbank",
              "excluded": "reclassified: the target is a development lender, a foreign state or a regional bloc, not a borrowing company"}
    out: dict = {}
    hm._restore_wrongly_excluded({"a1": stored}, out)
    assert "a1" in out and "excluded" not in out["a1"]
    reviewed = {**stored, "id": "a2", "reviewed_on": "2026-12-01"}
    other = {**stored, "id": "a3", "excluded": "reclassified: something else"}
    bloc = {**stored, "id": "a4", "target": "CARICOM", "headline": "Afreximbank backs CARICOM partners with US$1.5B"}
    out = {}
    hm._restore_wrongly_excluded({"a2": reviewed, "a3": other, "a4": bloc}, out)
    assert out == {}


def _fix(target, headline):
    return dl.lender_target_fix({"deal_type": "debt_financing", "target": target, "headline": headline})


def test_borrower_replaces_the_lender_as_target():
    cases = [
        ("Afreximbank", "Parallex Bank secures $10m trade finance facility from Afreximbank", "Parallex Bank"),
        ("Afreximbank", "UBA Gets $150m Trade Finance Facility From Afreximbank", "UBA"),
        ("Afreximbank", "Ecobank Signs $250m Loan Facility With Afreximbank, AFC", "Ecobank"),
        ("DEG", "UBA, DEG sign $50m term loan to support SMEs in Nigeria", "UBA"),
        ("Proparco", "Sterling Bank, Proparco Sign $30m Facility to Boost Renewable Energy, Agricultural SMEs", "Sterling Bank"),
        ("AfDB", "AfDB and CRDB Bank of Tanzania sign US$120 million loan agreement to finance infrastructure and SMEs", "CRDB Bank of Tanzania"),
        ("EIB", "EIB and ECOWAS Bank sign €100m loan agreement", "ECOWAS Bank"),
        ("FMO", "FMO and TDB extend US$394mn loan to ETG for African agriculture", "ETG"),
        ("AFC", "FG Gold, AFC and Afreximbank Achieve Financial Close on US$330 Million Senior Debt Financing for Baomahun Gold Project", "FG Gold"),
        ("Afreximbank", "Afreximbank signs term sheet for US$3million facility for Mediwood Studios’ expansion", "Mediwood Studios"),
        ("IFC", "IFC and ALCB Fund Invest in West Africa’s First Gender Bond, Issued by Ecobank Côte d’Ivoire", "Ecobank Côte d’Ivoire"),
        ("DEG and Proparco", "Africa Finance Corporation closes EUR 150 million syndicated loan with DEG and Proparco", "Africa Finance Corporation"),
        ("KfW", "Afreximbank signs EUR250 million loan agreement with KfW, acting on behalf of German Federal Ministry", "Afreximbank"),
    ]
    for target, headline, expected in cases:
        assert _fix(target, headline) == {"target": expected}, headline


def test_government_borrower_is_excluded_and_lender_borrowers_stay():
    for target, headline in (("BADEA", "Rwanda, BADEA sign $11m loan agreement | The New Times"),
                             ("AfDB", "Ghana, AfDB sign $81.67m loan agreement to finance Eastern corridor road phase 1"),
                             ("European Investment Bank", "Ethiopia, European Investment Bank Sign 110 Million Euro Loan")):
        assert "excluded" in (_fix(target, headline) or {}), headline
    for target, headline in (("Africa Finance Corporation", "Africa Finance Corp raises record $2 billion syndicated loan"),
                             ("Afreximbank", "Afreximbank backs Tanzanian SMEs with $10m export finance facility"),
                             ("Afreximbank", "China Development Bank Provides $400 Million Loan Facility to Afreximbank for African SMEs"),
                             ("Afreximbank", "RBZ Working With Afreximbank To Get US$500 million Nostro Stabilisation")):
        assert _fix(target, headline) is None, headline


def test_lender_programme_with_no_borrower_is_excluded():
    assert "excluded" in (_fix("AfDB", "AfDB signs R82bn loan to ease Africa’s fertiliser and energy crisis") or {})


def test_company_targets_are_never_retargeted():
    assert _fix("UBA", "UBA Gets $150m Trade Finance Facility From Afreximbank") is None
    assert dl.lender_target_fix({"deal_type": "equity_funding", "target": "Afreximbank", "headline": "UBA Gets $150m from Afreximbank"}) is None


def test_purpose_phrases_and_countries_are_not_borrowers_after_to_or_for():
    assert _fix("Afreximbank", "Afreximbank signs US$1.45B financing for Angola’s first large fertilizer plant") is None
    assert _fix("Proparco", "Sterling Bank, Proparco Sign $30m Facility to Boost Renewable Energy, Agricultural SMEs") == {"target": "Sterling Bank"}


def test_fg_is_a_government_only_on_its_own():
    assert dl.not_a_deal("FG Gold gets a loan", "FG Gold", "debt_financing") is None
    assert dl.not_a_deal("FG secures $500m loan", "FG", "debt_financing")
    assert dl.not_a_deal("Tinubu Govt secures $500m loan from World Bank", "Tinubu Govt", "debt_financing")


def test_valuation_is_not_the_amount_raised():
    h = "Nigerian founder Dozy Mmobuosi’s Tingo moves to raise $500 million, market cap soars above $7.6 billion"
    assert dl.deal_amount(h) == (500e6, "USD")


def test_a_thousand_or_million_out_is_corrected_from_the_headline():
    d = {"deal_type": "debt_financing", "target": "Intravenous Infusions", "amount": 3.2e6, "currency": "USD",
         "amount_usd": 3.2e6, "announced": "2026-03-01", "headline": "Intravenous Infusions secures $ 3.2 billion facility for expansion drive"}
    r = dl.reclassify(d)
    assert r and r["amount"] == 3.2e9 and r["amount_usd"] == 3.2e9
    other = {**d, "amount": 2.0e6, "amount_usd": 2.0e6}
    assert not (dl.reclassify(other) or {}).get("amount")


def test_plans_spending_donations_and_state_loans_are_not_deals():
    for h, t in (("Aliko Dangote raises Africa investment plan to USD 70 billion by 2030", "Aliko Dangote"),
                 ("MTN invests N1.8bn in CSI programmes in 2022", "MTN"),
                 ("Cabinet approves UGX 41 Billion loan for Karamoja health facilities", "Karamoja")):
        assert dl.not_a_deal(h, t, "equity_funding"), h
    assert dl.round_kind("Ethiopian Diaspora In U.S. Raises Over $1.7mln For GERD") == "public"
    assert dl.not_a_deal("Kuda raises $25m to expand its investment programme", "Kuda", "equity_funding") is None


def test_backer_committing_to_a_fund_is_a_fund_raise():
    r = _re("British International Investment backs Allianz $1bn blended finance fund", target="Allianz")
    assert r and r["deal_type"] == "fund_raise"
    assert _re("Acme raises $5m seed funding to build a fund-raising platform") is None
    assert _re("Investors back Acme with $5m Series A") is None


def _conf(quote, **kw):
    return {"status": "conflict", "flags": [{"check": "article_describes_debt", "quote": quote}], **kw}


def test_article_evidence_retypes_equity_to_debt_only_when_it_is_about_this_deal():
    debt = {"deal_type": "equity_funding", "target": "Renaissance Energy", "round": None,
            "confirmation": _conf("Renaissance Africa Energy Company Ltd. says it has secured a $4.3-billion financing facility")}
    r = dl._reclassify_type(debt, "Renaissance Energy secures $4.3bn to empower local oil contractors")
    assert r and r["deal_type"] == "debt_financing" and r["confirmation"] == {}
    cases = [
        ("Access Bank", "Access Bank Raises N351bn Via Rights Issue From Capital Market", "Access Bank will invest to grow its loan book"),
        ("Moove", "Mobility fintech Moove raises $8 million to expand its fleet in Ghana", "This follows Moove’s $20M financing facility from Absa announced in June 2022."),
        ("Caledonia", "Caledonia raises $150m for Zimbabwe gold project", "CALEDONIA Mining secured $150m through a seven-year convertible bond offering"),
        ("JUMO", "JUMO raises $120m led by Fidelity, Visa and Kingsway", "JUMO’s lending platform is highly attractive in access to credit"),
        ("WIOCC", "WIOCC raises $65m from investors", "This new lending follows on from a $100m debt package for WIOCC"),
        ("Acme", "Acme raises $5m", "Another company signed a loan"),
    ]
    for target, headline, quote in cases:
        d = {"deal_type": "equity_funding", "target": target, "confirmation": _conf(quote)}
        assert dl._reclassify_type(d, headline) is None, target


def test_split_or_mixed_confirmation_never_retypes():
    d = {"deal_type": "equity_funding", "target": "Acme",
         "confirmation": {"status": "conflict", "flags": [{"check": "article_describes_debt", "quote": "Acme secured a loan"},
                                                           {"check": "split_round", "quote": "x"}]}}
    assert dl._reclassify_type(d, "Acme raises $5m") is None
