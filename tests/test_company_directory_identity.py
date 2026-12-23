"""Company identity, discovery filters, peers, export and funding timeline."""
from src.engines import company_directory as cd
from src.engines import company_profile as cp


def _deal(target, country="NG", sector="Fintech", amount=None, announced="2025-01-10", investors=(), deal_type="equity_funding",
          round_=None, i=[0]):
    i[0] += 1
    return {"id": f"d{i[0]}", "target": target, "country": country, "sector": sector, "amount_usd": amount,
            "announced": announced, "investors": list(investors), "deal_type": deal_type, "round": round_}


def test_spelling_variants_that_differ_only_in_spacing_are_one_company():
    rows = cd.private_companies([_deal("M-Kopa", "KE"), _deal("MKOPA", "KE", announced="2025-03-01"),
                                 _deal("Fly Namibia", "NA"), _deal("FlyNamibia", "NA", announced="2025-02-01")])
    assert len(rows) == 2
    assert all(r["deal_count"] == 2 for r in rows)
    assert all(r["aliases"] for r in rows)


def test_spacing_variants_in_different_countries_stay_apart():
    rows = cd.private_companies([_deal("Cash Plus", "MA"), _deal("CASHPLUS", "NG")])
    assert len(rows) == 2


def test_short_names_are_never_merged_on_spacing():
    assert len(cd.private_companies([_deal("A B"), _deal("AB", announced="2025-02-01")])) == 2


def test_missing_fields_are_listed_not_filled():
    (row,) = cd.private_companies([_deal("Tolaram Test", None, None)])
    assert {"country", "sector", "amount raised", "last round", "valuation"} <= set(row["missing"])


def _rows():
    return cd.private_companies([
        _deal("Alpha", "NG", amount=2_000_000, announced="2025-06-01", investors=["Partech Africa"], round_="Seed"),
        _deal("Beta", "NG", amount=30_000_000, announced="2024-01-01", investors=["Partech Africa", "TLcom"], round_="Series B"),
        _deal("Gamma", "KE", amount=None, announced="2025-09-01", investors=["TLcom"], round_="Seed")])


def test_discovery_filters():
    rows = _rows()
    names = lambda **kw: sorted(r["name"] for r in cd.query(rows, kind="private", **kw)["rows"])  # noqa: E731
    assert names(stage="seed") == ["Alpha", "Gamma"]
    assert names(investor="partech") == ["Alpha", "Beta"]
    assert names(min_raised=10_000_000) == ["Beta"]
    assert names(max_raised=5_000_000) == ["Alpha"]            # no reported amount is not "under five million"
    assert names(since="2025-07-01") == ["Gamma"]
    assert all("investors_all" not in r for r in cd.query(rows, kind="private")["rows"])


def test_peers_share_a_sector_and_rank_by_country_then_backers():
    rows = _rows()
    got = cd.peers(rows, "Alpha")
    assert [p["name"] for p in got][:2] == ["Beta", "Gamma"]
    assert got[0]["shared_investors"] == 1
    assert cd.peers(rows, "Unknown company") == []


def test_csv_export_guards_spreadsheet_formulas():
    rows = cd.private_companies([_deal("=HYPERLINK(1)", amount=1_000_000, investors=["Partech Africa"])])
    text = cd.to_csv(rows)
    lines = text.splitlines()
    assert lines[0].startswith("Company,Country")
    assert lines[1].startswith("'=HYPERLINK(1)") and "Partech Africa" in lines[1]


def test_funding_timeline_gaps_and_step_ups():
    rows = [_deal("X", amount=1_000_000, announced="2023-01-01", round_="Seed"),
            _deal("X", amount=5_000_000, announced="2024-01-01", round_="Series A", investors=["Partech Africa"]),
            _deal("X", amount=None, announced="2025-01-01", round_="Series B")]
    t = cp.funding_timeline(rows)
    assert [e["round"] for e in t] == ["Seed", "Series A", "Series B"]
    assert t[0]["days_since_previous"] is None and t[1]["days_since_previous"] == 365
    assert t[1]["step_up"] == 5.0 and t[2]["step_up"] is None
    assert "Partech Africa" in t[1]["investors"]


def test_wikidata_discovery_skips_an_ambiguous_name(monkeypatch):
    from src import company_web as cw

    def fake(params):
        if params["action"] == "wbsearchentities":
            return {"search": [{"id": "Q1"}, {"id": "Q2"}]}
        ent = lambda site: {"labels": {"en": {"value": "Equity"}}, "aliases": {}, "claims": {  # noqa: E731
            "P31": [{"mainsnak": {"datavalue": {"value": {"id": "Q4830453"}}}}],
            "P856": [{"mainsnak": {"datavalue": {"value": site}}}]}}
        return {"entities": {"Q1": ent("https://equity.example/"), "Q2": ent("https://other.example/")}}
    monkeypatch.setattr(cw, "_wikidata", fake)
    assert cw.wikidata_website("Equity", unique=True) is None
    assert cw.wikidata_website("Equity") == "https://equity.example/"
