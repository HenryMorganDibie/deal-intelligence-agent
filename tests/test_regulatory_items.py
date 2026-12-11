"""Regulator filings reach the deal pipeline as headline items, behind the same gates as press reports."""
from datetime import date

from src.engines import deals as deals_mod, market_feed as mf, merger_filings as filings


def _snap(monkeypatch, rows):
    monkeypatch.setattr(filings, "load", lambda path=None: {"filings": rows})


def _row(**kw):
    base = {"id": "x", "authority": filings.KENYA, "date": "2026-12-15", "markets": ["KE"], "url": "https://u",
            "excerpt": "", "outcome": "approved_unconditionally", "acquirer": "SIGNATURE LEAF LIMITED",
            "target": "MASTERMIND TOBACCO (K) LIMITED"}
    return {**base, **kw}


def test_kenya_approval_becomes_a_deal_dated_no_later_than_today(monkeypatch):
    _snap(monkeypatch, [_row(excerpt="approved the acquisition of certain assets of Mastermind Tobacco")])
    items = mf.regulatory_items(today=date(2026, 12, 10))
    assert items[0]["date"] == "2026-12-10" and items[0]["publisher"] == filings.KENYA
    assert "assets" in items[0]["title"] and "approves" in items[0]["title"]
    deal = mf.to_deals(items)[0]
    assert deal["country"] == "KE" and deal["sources"][0]["publisher"] == filings.KENYA


def test_unapproved_unnamed_and_foreign_only_filings_are_left_out(monkeypatch):
    _snap(monkeypatch, [
        _row(outcome=None), _row(target=None),
        _row(authority=filings.NIGERIA, markets=["NG"], acquirer="Webuild S.p.A.", target="Trevi S.p.A."),
        _row(acquirer="22 Plus Invest Limited"), _row(target="Entire Issued Share Capital Of Crossroads Limited"),
        _row(date="2025-01-01"),
    ])
    assert mf.regulatory_items(today=date(2026, 12, 10)) == []


def test_nigerian_notification_with_local_parties_is_kept(monkeypatch):
    _snap(monkeypatch, [_row(authority=filings.NIGERIA, markets=["NG"], date="2026-12-04", outcome=None,
                             acquirer="Iwosan Healthcare Systems Limited", target="FCC Healthcare Limited")])
    deal = mf.to_deals(mf.regulatory_items(today=date(2026, 12, 10)))[0]
    assert (deal["buyer"], deal["target"], deal["country"]) == ("Iwosan Healthcare Systems Limited", "FCC Healthcare Limited", "NG")


def test_an_approval_of_a_deal_already_held_resolves_to_it(monkeypatch):
    _snap(monkeypatch, [_row(acquirer="CABLE EXPERTS LIMITED", target="EAST AFRICAN CABLES PLC")])
    existing = {"e8e21eef6727e0d3": {"id": "e8e21eef6727e0d3", "buyer": "Cable Experts", "target": "East African Cables",
                                     "deal_type": "acquisition", "stage": "announced", "announced": "2026-05-20",
                                     "country": "KE", "countries": ["KE"], "investors": [], "sources": [],
                                     "headline": "Cable Experts Acquires East African Cables in Rescue Deal"}}
    new = deals_mod.resolve_duplicates(mf.to_deals(mf.regulatory_items(today=date(2026, 12, 10))), existing)
    assert [d["id"] for d in new] == ["e8e21eef6727e0d3"]


def _comesa(title, excerpt, date_="2026-12-04", parties=()):
    return {"id": "comesa:1", "authority": filings.COMESA, "date": date_, "title": title, "excerpt": excerpt,
            "parties": list(parties), "markets": ["EG", "ET", "KE"], "url": "https://c"}


def test_comesa_notice_and_decision_wording_gives_buyer_and_target():
    assert mf.comesa_parties("Notice of Inquiry into the Proposed Acquisition by Ola Energy Holdings Limited of "
                             "TotalEnergies Marketing Ethiopia S.C. It is hereby notified in terms of") == \
        ("Ola Energy Holdings Limited", "TotalEnergies Marketing Ethiopia S.C.")
    assert mf.comesa_parties("Notice of Inquiry into the Proposed Acquisition of Delivery Hero SE by Uber "
                             "Technologies Inc. via Uber International Technologies II Corporation. It is hereby") == \
        ("Uber Technologies Inc", "Delivery Hero SE")
    assert mf.comesa_parties("Notice of Inquiry into the Proposed Merger involving Joint Control by Forward I S.à.r.l. "
                             "and Nestlé S.A. of WPB JVco S.à.r.l It is hereby") is None
    assert mf.comesa_parties("Regarding the Proposed Acquisition by Mara BidCo Ltd of the entire issued and to be "
                             "issued share capital of CAB Payments Holdings Plc ECONOMIC SECTOR: Banking") == \
        ("Mara BidCo Ltd", "CAB Payments Holdings Plc")


def test_comesa_filing_with_an_african_party_becomes_a_deal_but_a_global_one_does_not(monkeypatch):
    _snap(monkeypatch, [
        _comesa("Website Notice - Ola and Total", "4 December 2026 Notice of Inquiry into the Proposed Acquisition by "
                "Ola Energy Holdings Limited of TotalEnergies Marketing Ethiopia S.C. It is hereby notified"),
        _comesa("Website Notice - EQT and Intertek", "Notice of Inquiry into the Proposed Acquisition by EQT Fund "
                "Management S.a.r.l of Intertek Group Plc It is hereby notified"),
    ])
    items = mf.regulatory_items(today=date(2026, 12, 10))
    assert [i["title"] for i in items] == [
        "Ola Energy Holdings Limited to acquire TotalEnergies Marketing Ethiopia S.C., "
        "notified to the COMESA competition commission"]
    assert items[0]["country_hint"] == "ET" and items[0]["publisher"] == filings.COMESA
    assert mf.to_deals(items)[0]["country"] == "ET"


def test_comesa_decision_uses_the_title_spelling_when_the_scan_misreads_a_letter(monkeypatch):
    _snap(monkeypatch, [_comesa("Panel decision - SII Rail - Traxtion", "Decision of the Panel Regarding the Proposed "
                                "Acquisition by Sll Rail Investments GP Proprietary Limited of Traxtion (Mauritius) "
                                "Limited ECONOMIC SECTOR: Transport", parties=["SII Rail", "Traxtion"])])
    (item,) = mf.regulatory_items(today=date(2026, 12, 10))
    assert item["title"].startswith("SII Rail Investments GP to acquire Traxtion (Mauritius) Limited")
    assert "COMESA competition commission decision" in item["title"]


def _nacc(acquirer, target, stage="under_review", **kw):
    return {"id": "nacc:1", "authority": filings.NAMIBIA, "date": "2026-11-18", "markets": ["NA"], "url": "https://n",
            "excerpt": "", "stage": stage, "acquirer": acquirer, "target": target, "title": f"{acquirer} / {target}", **kw}


def test_namibian_filing_becomes_a_deal_with_the_stage_in_its_wording(monkeypatch):
    _snap(monkeypatch, [_nacc("ARC AF Holdings (RF) (Pty) Ltd", "Alexander Forbes Group Holdings Limited"),
                        _nacc("African Critical Elements Limited", "Lepidico Holdings (Canada) Inc", stage="determined")])
    items = mf.regulatory_items(today=date(2026, 12, 10))
    assert items[0]["title"] == ("ARC AF Holdings to acquire Alexander Forbes Group Holdings Limited, "
                                 "notified to Namibia's competition commission")
    assert items[1]["title"].endswith("Namibian Competition Commission decision")
    assert {d["country"] for d in mf.to_deals(items)} == {"NA"}


def test_namibian_shelf_companies_farms_and_global_deals_are_left_out(monkeypatch):
    _snap(monkeypatch, [
        _nacc("Manmar Investments One Eight One (Proprietary) Limited", "PP Holdings (Proprietary) Limited"),
        _nacc("Eindpaal-Stillerus Nature Reserve", "Farm Stillerus No. 694"),
        _nacc("Isotope Bidco Limited", "Intertek Group Plc", stage="determined"),
        _nacc("Boliden AB", "Nexa Resources S.A."),
    ])
    assert mf.regulatory_items(today=date(2026, 12, 10)) == []


def test_a_buyer_with_a_bracketed_word_and_a_comma_before_ltd_is_read_whole(monkeypatch):
    """"Chinalco (Xiong'an) Mining Co., Ltd" used to be read as the buyer "Ltd"."""
    _snap(monkeypatch, [_nacc("Chinalco (Xiong’an) Mining Co., Ltd", "Opuwo Cobalt Holdings (Proprietary) Limited")])
    deal = mf.to_deals(mf.regulatory_items(today=date(2026, 12, 10)))[0]
    assert deal["buyer"] == "Chinalco Xiong’an Mining Co. Ltd" and deal["target"] == "Opuwo Cobalt Holdings"


def test_a_hotel_brand_is_not_read_as_the_seller_and_protea_is_not_tea(monkeypatch):
    _snap(monkeypatch, [_nacc("Frans Indongo Investment Trust", "Protea Hotel by Marriott Pelican Bay")])
    deal = mf.to_deals(mf.regulatory_items(today=date(2026, 12, 10)))[0]
    assert deal["target"] == "Protea Hotel Pelican Bay" and deal["sector"] == "hospitality"
    assert deals_mod.classify_sector("Protea Hotel") != "agriculture"
    assert deals_mod.classify_sector("Kenya tea estate sold") == "agriculture"


def test_comesa_deal_is_placed_in_the_country_the_notice_gives_for_the_target(monkeypatch):
    row = _comesa("Website Notice - Binga HoldCo Limited and Stratton Africa Holdings Limited",
                  "Notice of Inquiry into the Proposed Acquisition by Binga HoldCo Limited of Stratton Africa "
                  "Holdings Limited It is hereby notified", parties=["Binga HoldCo Limited", "Stratton Africa Holdings Limited"])
    _snap(monkeypatch, [{**row, "target_home": "Mauritius"}])
    (item,) = mf.regulatory_items(today=date(2026, 12, 10))
    assert item["title"].startswith("Binga HoldCo Limited to acquire Stratton Africa Holdings Limited (Mauritius)")
    deal = mf.to_deals([item])[0]
    assert deal["country"] == "MU" and deal["target"] == "Stratton Africa Holdings Limited"


def test_target_home_reads_the_incorporation_country_from_a_notice():
    text = ("The Target Firm is a private company incorporated as a Global Business Licence company in Mauritius. "
            "The Target Firm is active in the production and supply of wheat flour.")
    assert filings.target_home(text) == "Mauritius" and filings.target_home("no such wording") is None


def test_comesa_notice_without_a_sector_takes_one_from_the_targets_stated_activity(monkeypatch):
    text = "The Target Firm is active in the production and supply of wheat flour, maize, pasta, and bran. In the Common Market"
    assert filings.target_activity(text) == "the production and supply of wheat flour, maize, pasta, and bran"
    row = _comesa("Website Notice - Binga HoldCo Limited and Stratton Africa Holdings Limited",
                  "Notice of Inquiry into the Proposed Acquisition by Binga HoldCo Limited of Stratton Africa Holdings "
                  "Limited It is hereby notified", parties=["Binga HoldCo Limited", "Stratton Africa Holdings Limited"])
    _snap(monkeypatch, [{**row, "target_home": "Mauritius",
                         "target_activity": "the production and supply of wheat flour, maize, pasta, and bran"}])
    deal = mf.to_deals(mf.regulatory_items(today=date(2026, 12, 10)))[0]
    assert deal["sector"] == "manufacturing" and deal["country"] == "MU"
