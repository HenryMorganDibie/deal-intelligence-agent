"""Rules corrected after the 27 December 2026 blind audit of 100 sampled records (50 live, 50 excluded).

The audit found real deals excluded for a field error and records kept that were not deals. Each case below is a record
from that sample, with its opposite beside it so the rule does not widen.
"""
from src.engines import deal_quality, deals
from src.hosted_market import _restore_wrongly_excluded


def _deal(headline, target, deal_type="equity_funding", **extra):
    base = {"id": "t", "headline": headline, "target": target, "deal_type": deal_type, "buyer": None, "seller": None,
            "investors": [], "country": None, "countries": [], "amount": None, "currency": None, "stage": "announced",
            "sector": None, "stake_pct": None, "announced": "2026-06-01"}
    return {**base, **extra}


def _excluded(change):
    return bool(change) and "excluded" in change


# A company the reviewed list wrongly held as a phrase -----------------------------------------------------------------

def test_pineapple_is_a_company_not_a_phrase():
    d = _deal("SA insurtech Pineapple raises $5.6M Serie A to shift focus towards auto insurance", "Pineapple",
              country="ZA", countries=["ZA"], amount=5.6e6, currency="USD")
    assert not _excluded(deals.reclassify(d))
    # the list still holds the phrases it was written for
    assert deals.resolve_company("Customer Database")[1] == "phrases_products_and_generic"
    assert deals.resolve_company("First Gender Bond")[1] == "phrases_products_and_generic"


# African placement by demonym ------------------------------------------------------------------------------------------

def test_a_hyphenated_african_demonym_places_a_company_like_the_plain_one():
    # the headline also names a foreign market, which made the gate read it as foreign
    assert deals.history_exclusion("Nigerian-born Moove receives $10 million for India expansion",
                                   ["Nigerian-born Moove"], ["Techpoint Africa"]) is None
    assert deals.history_exclusion("Kenyan-born, London-based fintech raises $20m") is None
    assert deals.history_exclusion("Egyptian-founded startup raises $20m from Saudi investors") is None
    # the plain demonym already placed a story before this rule
    assert deals.history_exclusion("Egyptian fintech raises $20m from Saudi investors") is None
    # a foreign story with no African word at all is still held, as is a foreign "-born" company
    assert "no African market" in deals.history_exclusion("Microsoft to buy Skype for $8.5 billion")
    assert "no African market" in deals.history_exclusion("Indian-born Acme raises $20m from Saudi investors")
    assert "no African market" in deals.history_exclusion("London-based Acme acquires Dubai-based Zeta for $30 million")


# Descriptions of people and generic single words ------------------------------------------------------------------------

def test_a_description_of_a_person_or_a_generic_word_is_not_a_company():
    d = _deal("Moroccan Firm Acquires Stake In Insurance Company Owned By Nigerian Billionaire", "Nigerian Billionaire",
              "acquisition", country="MA", countries=["MA", "NG"], sector="insurance")
    assert _excluded(deals.reclassify(d))
    d = _deal("World Raises Ksh240M For Ailing Kenyan Baby", "World", country="KE", countries=["KE"], amount=240e6, currency="KES")
    assert _excluded(deals.reclassify(d))
    d = _deal("Fintech Sul-Africana Capta 6 M$ e Expande Pagamentos Digitais Para África", "Sul-Africana",
              country="MZ", countries=["MZ"], amount=6e6, currency="USD")
    assert _excluded(deals.reclassify(d))
    # companies whose names contain the same words stay
    assert deals.is_company_name("WorldRemit")
    assert deals.is_company_name("World Wide Technologies")
    assert deals.is_company_name("Tycoon Brands Ltd")
    assert not deals.is_company_name("Nigerian Billionaire")


# A licence list is an asset, kept when companies buy and sell it ---------------------------------------------------------

def test_a_plural_licence_reference_is_an_asset_deal_not_a_non_company_target():
    d = _deal("Chevron Sells 40% Stake in OMLs 86, 88 to Conoil", "OMLs", "exit", country="NG", countries=["NG"],
              buyer="Conoil", seller="Chevron", stake_pct=40)
    fix = deal_quality.asset_fix(d)
    assert fix and fix["asset_type"] == "licence" and fix["asset"] == "OMLs 86, 88"
    assert not _excluded(deals.reclassify(d))
    # the singular and the "and" forms
    assert deal_quality.asset_fix(_deal("Chevron Sells 40% Stake in OML 86 to Conoil", "OML", "exit", buyer="Conoil", seller="Chevron"))
    assert deal_quality.asset_fix(_deal("Shell sells OML 18 and 24 stakes to Renaissance", "OML", "exit", buyer="Renaissance", seller="Shell"))


# A bond named as the target takes the issuer the headline names ---------------------------------------------------------

def test_a_bond_target_becomes_its_issuer_and_a_sovereign_issue_stays_excluded():
    d = _deal("IFC Invests in Sub-Saharan Africa’s First Gender Bond Listed by Tanzania’s NMB Bank", "First Gender Bond",
              "debt_financing", buyer="IFC", investors=["IFC"], country="TZ", countries=["TZ"])
    assert deals.reclassify(d) == {"target": "NMB Bank"}
    # no issuer named: still excluded
    d = _deal("IFC Invests in the First Gender Bond", "First Gender Bond", "debt_financing", buyer="IFC", investors=["IFC"],
              country="TZ", countries=["TZ"])
    assert _excluded(deals.reclassify(d))
    # a state or treasury issuing the bond is public finance
    d = _deal("Eurobond issued by Government of Ghana attracts $1bn orders", "Eurobond", "debt_financing", country="GH", countries=["GH"])
    assert _excluded(deals.reclassify(d))


# Stale exclusions are lifted when the current rules no longer write them ------------------------------------------------

def _stored(headline, reason, target, publisher="Techpoint Africa", **extra):
    return {"id": extra.pop("id", "r1"), "headline": headline, "excluded": reason, "target": target, "buyer": None,
            "seller": None, "investors": [], "deal_type": "equity_funding", "country": None, "countries": [],
            "sources": [{"publisher": publisher}], **extra}


def test_restore_lifts_a_historical_gate_exclusion_the_gate_no_longer_writes():
    gate = "historical quality gate: no African market in the headline or its source"
    moove = _stored("Nigerian-born Moove receives $10 million for India expansion", gate, "Nigerian-born Moove", id="moove")
    skype = _stored("Microsoft to buy Skype for $8.5 billion", gate, "Skype", publisher="Reuters", id="skype")
    asset = _stored("Nigerian Singer Kizz Daniel Acquires Luxurious Seafront Mansion",
                    "historical quality gate: asset purchase, not a company transaction", "Mansion", id="mansion")
    reviewed = _stored("Nigerian-born Moove receives $10 million for India expansion", gate, "Nigerian-born Moove",
                       id="kept", reviewed_on="2026-12-01")
    existing = {r["id"]: r for r in (moove, skype, asset, reviewed)}
    out: dict = {}
    _restore_wrongly_excluded(existing, out)
    assert set(out) == {"moove"}
    assert "excluded" not in out["moove"]


def test_restore_lifts_a_target_exclusion_when_the_reviewed_list_or_asset_rules_changed():
    phrases = "reviewed: the target is not a company (phrases)"
    none = "reclassified: the target names no company (a place, a project, an asset or a sentence)"
    pineapple = _stored("SA insurtech Pineapple raises $5.6M Serie A to shift focus towards auto insurance", phrases,
                        "Pineapple", id="pineapple", country="ZA", countries=["ZA"])
    omls = _stored("Chevron Sells 40% Stake in OMLs 86, 88 to Conoil", none, "OMLs", id="omls", deal_type="exit",
                   buyer="Conoil", seller="Chevron", country="NG", countries=["NG"])
    still_phrase = _stored("Firm raises money for Customer Database", phrases, "Customer Database", id="phrase")
    other = _stored("Rwanda, Abu Dhabi Fund sign $25m loan agreement", "reviewed: a loan with no named borrower or lender",
                    None, id="other", deal_type="debt_financing")
    existing = {r["id"]: r for r in (pineapple, omls, still_phrase, other)}
    out: dict = {}
    _restore_wrongly_excluded(existing, out)
    assert set(out) == {"pineapple", "omls"}
    assert all("excluded" not in r for r in out.values())


# "Buy Out" in two words, and a trailing clause on a name -------------------------------------------------------------------

def test_a_two_word_buy_out_names_the_company_bought_not_the_word_out():
    e = deals.extract_deal("Dimension Data Completes Access Kenya Buy Out", "", published="2020-01-01")
    assert (e["target"], e["buyer"], e["deal_type"]) == ("Access Kenya", "Dimension Data", "acquisition")
    e = deals.extract_deal("Dimension Data Completes Access Kenya Buy-Out", "", published="2020-01-01")
    assert e["target"] == "Access Kenya"
    # the one-word form kept working
    assert deals.extract_deal("Dimension Data completes Access Kenya buyout", "", published="2020-01-01")["target"] == "Access Kenya"


def test_a_clause_after_the_company_is_cut_but_a_name_with_and_in_it_is_kept():
    assert deals.clean_company_name("Ajiraworks and Appoints Founder Catherine Ochako") == "Ajiraworks"
    assert deals.clean_company_name("Johnson and Johnson") == "Johnson and Johnson"
    assert deals.clean_company_name("Standard Chartered and Names Holdings") == "Standard Chartered and Names Holdings"
    assert deals.clean_company_name("Hires and Appointments Ltd") == "Hires and Appointments Ltd"
    d = _deal("JuiceMe Acquires Ajiraworks and Appoints Founder Catherine Ochako as Global Director", "Ajiraworks and Appoints Founder Catherine Ochako",
              "acquisition", buyer="JuiceMe")
    assert not _excluded(deals.reclassify(d))
    # a word stripped from the front leaves a fragment, so the record stays excluded
    d = _deal("Pure Fishing Acquires Popular South African Fishin", "Popular South African Fishin", "acquisition", buyer="Pure Fishing")
    assert _excluded(deals.reclassify(d))


# Foreign words that are a destination or an investor do not make an African company foreign --------------------------------

def test_a_foreign_expansion_or_investor_does_not_make_an_african_company_foreign():
    outlet = ["Techpoint Africa"]
    assert deals.history_exclusion("Fintech startup, Migo secures $20 million series B funding as it expands to Brazil", [], outlet) is None
    assert deals.history_exclusion("Helios Towers secures $30 million anchor commitment from British International Investment", [], outlet) is None
    # a foreign company, or a foreign deal reported by an African outlet, is still held
    for h in ("Indian-born Acme raises $20m from Saudi investors", "US startup Acme raises $5m from London investors",
              "Ibeto buys U.S. oil firm, plans listing in US"):
        assert "no African market" in deals.history_exclusion(h, [], ["Nigerian Voice"]), h


def test_a_lender_financing_and_a_stake_are_not_aid_or_an_asset_purchase():
    assert deals.history_exclusion("Saliou Mboup’s Carrefour Medical gets $21 million IFC boost", [], ["Billionaires.Africa"]) is None
    assert deals.history_exclusion("Dannex acquires majority stake in Artyon drugs", [], ["Modern Ghana"]) is None
    assert "grant, aid" in deals.history_exclusion("Famine relief gets $5 million boost from donors", [], ["Techpoint Africa"])
    assert "asset purchase" in deals.history_exclusion("Jackie Appiah Acquires Posh Car", [], ["Modern Ghana"])
    assert "asset purchase" in deals.history_exclusion("Singer Sean Tizzle Acquires New Chevrolet Camaro RS", [], ["Modern Ghana"])


def test_a_parenthesised_country_in_a_company_name_does_not_break_extraction():
    e = deals.extract_deal("Swala Oil and Gas (Tanzania) Plc Debut on the Dar es Salaam Stock Exchange", "", published="2020-01-01")
    assert (e["target"], e["deal_type"], e["country"]) == ("Swala Oil and Gas Plc", "ipo", "TZ")
    e = deals.extract_deal("Acme (Kenya) Ltd acquires Beta Holdings", "", published="2020-01-01")
    assert (e["target"], e["buyer"]) == ("Beta Holdings", "Acme Ltd")


def test_a_born_in_prefix_is_dropped_so_the_company_matches_its_other_records():
    assert deals.clean_company_name("Nigerian-born Moove") == "Moove"
    assert deals.clean_company_name("Kenya-based Charm Industries") == "Charm Industries"
    assert deals.clean_company_name("Born Free Foods") == "Born Free Foods"
    assert deals.clean_company_name("Newborn Health") == "Newborn Health"
    d = _deal("Nigerian-born Moove receives $10 million for India expansion", "Nigerian-born Moove", country="NG", countries=["NG"])
    assert deals.reclassify(d) == {"target": "Moove"}


# Two records of one deal ------------------------------------------------------------------------------------------------

def _rep(id, target, buyer, deal_type, headline, announced, urls, country="NG", **extra):
    return {"id": id, "target": target, "buyer": buyer, "seller": None, "investors": [], "deal_type": deal_type,
            "headline": headline, "announced": announced, "country": country, "countries": [country], "amount_usd": None,
            "sources": [{"url": u, "title": headline, "date": announced, "publisher": "x"} for u in urls], **extra}


def test_one_deal_under_two_spellings_two_buyer_names_or_one_shared_article_is_one_record():
    same = [
        (_rep("a", "MonRemit", "NALA", "acquisition", "NALA Acquires UK Payments Firm MonRemit", "2026-12-14", ["u5"], "TZ"),
         _rep("b", "Mon Remit", "NALA", "acquisition", "NALA buys Mon Remit to run its UK payments", "2026-12-14", ["u6"], "TZ")),
        (_rep("a", "Seesail", "Payaza", "acquisition", "Payaza acquires Seesail", "2026-11-24", ["u3", "u4"], "GH"),
         _rep("b", "Seesail", "Shopaza", "acquisition", "Shopaza Acquires Ghanaian Commerce Platform Seesail", "2026-11-25", ["u4"], "GH")),
        (_rep("a", "Biddex", "Karim Naggar", "acquisition", "Karim Naggar Acquires Largest Stake in Biddex", "2026-11-30", ["u7", "u8"], "EG"),
         _rep("b", "Biddex", "Kayan Group Chairman Karim Naggar", "acquisition", "Kayan Group Chairman Karim Naggar Takes Big Stake in Biddex", "2026-12-22", ["u8"], "EG")),
    ]
    for a, b in same:
        assert deals.strong_same_report(a, b), a["target"]


def test_different_deals_are_not_folded_together():
    # one buyer, two targets, even when one article is cited for both
    assert not deals.strong_same_report(
        _rep("a", "Alpha Foods", "Acme Capital", "acquisition", "Acme Capital acquires Alpha Foods", "2026-12-01", ["u1"]),
        _rep("b", "Beta Foods", "Acme Capital", "acquisition", "Acme Capital acquires Beta Foods", "2026-12-02", ["u1"]))
    # one target, two rounds months apart with different investors
    assert not deals.strong_same_report(
        _rep("a", "Kuda", "Investor One", "equity_funding", "Investor One backs Kuda", "2026-01-01", ["u1"]),
        _rep("b", "Kuda", "Investor Two", "equity_funding", "Investor Two backs Kuda", "2026-09-01", ["u2"]))
    # different companies whose names only look alike
    assert not deals.strong_same_report(
        _rep("a", "Pay Tech", "Acme", "acquisition", "Acme buys Pay Tech", "2026-12-01", ["u1"]),
        _rep("b", "PayTech Africa", "Zeta", "acquisition", "Zeta buys PayTech Africa", "2026-12-01", ["u2"]))


def test_a_record_released_from_exclusion_is_merged_with_its_twin_in_the_same_pass():
    import src.hosted_market as hm
    gate = "historical quality gate: no African market in the headline or its source"
    h = "Nigerian-born Moove receives $10 million for India expansion"
    live = _rep("live", "Moove", None, "equity_funding", h, "2026-06-01", ["u1"], sources_publisher="x")
    held = {**_rep("held", "Nigerian-born Moove", None, "equity_funding", h, "2026-06-01", ["u2"]), "excluded": gate}
    held["sources"] = [{"url": "u2", "title": h, "date": "2026-06-01", "publisher": "Techpoint Africa"}]
    out = hm._reclassify_stored({"live": live, "held": held}, {})
    states = {i: out.get(i, {}).get("merged_into") for i in ("live", "held")}
    shown = [i for i in ("live", "held") if not (out.get(i) or {}).get("excluded") and not states[i]
             and not ({"live": live, "held": held}[i].get("excluded") and i not in out)]
    assert len(shown) == 1, (states, shown)


def test_a_parent_and_its_unit_fold_within_a_week_and_not_after_a_gap():
    a = _rep("a", "Seesail", "Payaza", "acquisition", "Payaza’s Shopaza acquires Seesail", "2026-11-24", ["u1"], "GH")
    b = _rep("b", "Seesail", "Shopaza", "acquisition", "Shopaza acquires Ghanaian platform Seesail", "2026-11-25", ["u2"], "GH")
    assert deals.strong_same_report(a, b)
    assert not deals.strong_same_report(a, {**b, "announced": "2026-12-20"})
    # two figures for one target are two deals even when both cite one article
    a2 = {**_rep("a", "Ventures Platform", "X", "equity_funding", "X backs Ventures Platform", "2026-08-26", ["u1"]), "amount_usd": 84e6}
    b2 = {**_rep("b", "Ventures Platform", "Y", "equity_funding", "Y backs Ventures Platform", "2026-08-26", ["u1"]), "amount_usd": 64e6}
    assert not deals.strong_same_report(a2, b2)
