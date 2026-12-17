import pytest

from src.engines import deals


def R(**k):
    return {"deal_type": "debt_financing", "investors": [], "buyer": None, "sector": None, "country": None, **k}


DUPLICATES = [
    (R(announced="2026-11-30", country="AO", sector="agriculture", target="AMUFERT S.A", buyer="Afreximbank",
       investors=["Afreximbank"], amount_usd=1.45e9, headline="Afreximbank and AMUFERT S.A. Sign US$1.45 Billion Financing"),
     R(announced="2026-12-02", country="AO", sector="agriculture", target="Afreximbank", amount_usd=1.45e9,
       headline="Afreximbank signs US$1.45B financing for Angola's first large fertilizer plant")),
    (R(announced="2026-11-13", country="EG", sector="energy", target="Shokeir Wind Energy", amount_usd=588e6,
       headline="Egypt's Shokeir Wind Energy signs $588mln loan deal"),
     R(announced="2026-11-16", country="EG", sector="energy", target="Orascom", amount_usd=588e6,
       headline="Orascom secures $588 million loans for 900MW wind farm")),
    (R(announced="2026-12-10", country="EG", sector="energy", target="AMEA Power", investors=["ILX Funds", "Commercial International Bank"],
       amount_usd=326e6, headline="AMEA Power secures US$326 million financing for Egypt's first standalone BESS projects"),
     R(announced="2026-12-11", country="EG", target="Egypt Battery Storage", investors=["ILX Funds", "Commercial International Bank"],
       amount_usd=326e6, headline="Egypt Battery Storage Gets $326 Million Financing")),
    (R(announced="2026-11-05", sector="banking", target="CGF Bourse", buyer="Shelter Afrique Development Bank Successfully",
       investors=["Shelter Afrique Development Bank Successfully"], amount_usd=103105454,
       headline="Shelter Afrique Development Bank Successfully Closes Its Sustainable Bond Issuance of 60 Billion FCFA with CGF"),
     R(announced="2026-11-10", sector="real_estate", target="Shelter Afrique Development Bank", amount_usd=103105454,
       headline="ShafDB secures FCFA 60bn for affordable housing")),
    (R(announced="2026-12-10", country="KE", sector="mobility", target="Greenwheels Africa", amount_usd=12e6,
       headline="Greenwheels Africa Raises $12M Debt to Double Its Electric Motorcycle Fleet"),
     R(announced="2026-12-14", country="KE", sector="mobility", target="Africa Go Green Fund", buyer="Greenwheels Africa",
       investors=["Greenwheels Africa"], amount_usd=12e6, headline="Greenwheels Africa Secures USD 12 M Debt From Africa Go Green Fund")),
]

DIFFERENT = [
    (R(announced="2026-11-05", country="NG", sector="banking", target="BOI", buyer="AFD", investors=["AFD"], amount_usd=60e6,
       headline="AFD signs $60 million loan deals with BOI, Sterling Bank"),
     R(announced="2026-11-03", country="NG", sector="agriculture", target="Johnvents", amount_usd=59.5e6,
       headline="Johnvents raises $59.5M in oversubscribed Nigerian cocoa debt sale")),
    (R(announced="2026-12-09", country="NG", target="FCMB", amount_usd=40e6, headline="FCMB lands $40M IFC facility"),
     R(announced="2026-12-07", country="NG", sector="mobility", target="Shekel Mobility", amount_usd=40e6,
       headline="Shekel Mobility secures $40M to expand auto dealer financing")),
    (R(announced="2026-11-07", country="NG", sector="banking", target="NEXIM", buyer="Afreximbank", investors=["Afreximbank"],
       amount_usd=30e6, headline="NEXIM secures $30m Afreximbank facility"),
     R(announced="2026-10-31", country="NG", sector="energy", target="Sterling Bank", buyer="Boost Renewable Energy",
       investors=["Boost Renewable Energy", "Proparco"], amount_usd=30e6, headline="Sterling Bank, Proparco Sign $30m Facility")),
    # Same figure, different countries or far apart in time.
    (R(announced="2026-11-05", country="NG", target="A Ltd", amount_usd=200e6, headline="A Ltd secures $200m loan"),
     R(announced="2026-11-06", country="KE", target="B Ltd", amount_usd=200e6, headline="B Ltd secures $200m loan")),
    (R(announced="2026-11-01", country="NG", sector="energy", target="A Ltd", amount_usd=200e6, headline="A Ltd secures $200m loan"),
     R(announced="2026-11-20", country="NG", sector="energy", target="B Ltd", amount_usd=200e6, headline="B Ltd secures $200m loan")),
]


@pytest.mark.parametrize("a,b", DUPLICATES)
def test_one_loan_reported_under_two_names_is_the_same_report(a, b):
    assert deals.strong_same_report(a, b) and deals.strong_same_report(b, a)


@pytest.mark.parametrize("a,b", DIFFERENT)
def test_two_facilities_of_a_similar_size_stay_separate(a, b):
    assert not deals.strong_same_report(a, b) and not deals.strong_same_report(b, a)


def test_the_borrower_is_kept_when_the_arranger_was_stored_as_the_target():
    from src import hosted_market as hm
    a = {**DUPLICATES[4][0], "id": "g", "headline": DUPLICATES[4][0]["headline"], "sources": [{"url": "https://a.example/1"}]}
    b = {**DUPLICATES[4][1], "id": "f", "sources": [{"url": "https://b.example/2"}, {"url": "https://b.example/3"}]}
    out = hm._reclassify_stored({"g": a, "f": b}, {})
    kept = [d for d in out.values() if not d.get("merged_into")]
    assert len(kept) == 1 and kept[0]["target"] == "Greenwheels Africa"


@pytest.mark.parametrize("keep_id,drop_id", [("a", "z"), ("z", "a")])
def test_the_borrower_is_kept_when_the_other_report_named_the_lender_as_target(keep_id, drop_id):
    from src import hosted_market as hm
    borrower, lender = DUPLICATES[0]
    one = {**borrower, "id": keep_id, "sources": [{"url": "https://a.example/1"}]}
    two = {**lender, "id": drop_id, "sources": [{"url": "https://b.example/2"}, {"url": "https://b.example/3"}]}
    out = hm._reclassify_stored({keep_id: one, drop_id: two}, {})
    kept = [d for d in out.values() if not d.get("merged_into")]
    assert len(kept) == 1 and kept[0]["target"] == "AMUFERT S.A"


def test_a_loan_already_folded_under_its_lender_regains_the_borrower():
    from src import hosted_market as hm
    borrower, lender = DUPLICATES[0]
    survivor = {**lender, "id": "k", "sources": [{"url": "https://b.example/2"}]}
    folded = {**borrower, "id": "f", "merged_into": "k", "sources": [{"url": "https://a.example/1"}]}
    out = hm._reclassify_stored({"k": survivor, "f": folded}, {})
    assert out["k"]["target"] == "AMUFERT S.A"


def test_folded_loans_with_no_target_do_not_break_the_repair():
    from src import hosted_market as hm
    borrower, lender = DUPLICATES[0]
    survivor = {**lender, "id": "k", "target": None}
    folded = {**borrower, "id": "f", "merged_into": "k"}
    orphan = {**borrower, "id": "o", "target": None, "merged_into": "k"}
    hm._reclassify_stored({"k": survivor, "f": folded, "o": orphan}, {})
    hm._reclassify_stored({"k": {**lender, "id": "k"}, "o": orphan}, {})


def test_fund_vehicle_close_and_its_later_equity_report_are_one_deal():
    fund = {"deal_type": "fund_raise", "announced": "2026-03-19", "country": "KE", "sector": "agriculture", "investors": [],
            "target": "Sistema.bio", "amount_usd": 53e6,
            "headline": "Kenya's Sistema.bio Secures USD 53 M For FarmCarbon Climate Finance Fund"}
    equity = {"deal_type": "equity_funding", "announced": "2026-07-07", "country": None, "sector": "energy", "investors": [],
              "target": "Sistema.bio", "amount_usd": 53e6,
              "headline": "Sistema.bio raises $53m to make cheap clean energy affordable for smallholder farmers across Africa"}
    assert deals.strong_same_report(fund, equity) and deals.strong_same_report(equity, fund)


def test_same_company_two_different_equity_sized_raises_stay_separate():
    fund = {"deal_type": "fund_raise", "announced": "2026-03-19", "country": "KE", "investors": [], "target": "Sistema.bio",
            "amount_usd": 53e6, "headline": "Sistema.bio launches a $53m fund"}
    other = {"deal_type": "equity_funding", "announced": "2026-07-07", "country": "KE", "investors": [], "target": "Sistema.bio",
             "amount_usd": 3.5e6, "headline": "Sistema.bio secures $3.5 million from Novastar Ventures"}
    small_a = {**fund, "amount_usd": 5e6}
    small_b = {**other, "amount_usd": 5e6}
    assert not deals.strong_same_report(fund, other)
    assert not deals.strong_same_report(small_a, small_b)
