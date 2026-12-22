import pytest

from src.engines import investors as inv


def _deal(i, investors, deal_type="equity_funding", target=None):
    return {"id": f"d{i}", "deal_type": deal_type, "investors": investors, "target": target or f"Startup {i}",
            "announced": f"2026-0{1 + i % 9}-01", "amount_usd": 1_000_000}


@pytest.fixture(autouse=True)
def fresh():
    inv._VARIANTS, inv._LEARNED_FOR = {}, None
    yield
    inv._VARIANTS, inv._LEARNED_FOR = {}, None


def names(board):
    return {row["name"]: row["deal_count"] for row in board}


def test_spellings_of_one_firm_are_one_investor():
    deals = [_deal(1, ["Ribbit Capital"]), _deal(2, ["Ribbit Capital"]), _deal(3, ["Ribbit"]),
             _deal(4, ["YCombinator"]), _deal(5, ["DFS Labs"]), _deal(6, ["DFS Lab"]),
             _deal(7, ["Novastar Ventures"]), _deal(8, ["Novastar fund"])]
    board = names(inv.leaderboard(deals, limit=50))
    assert board["Ribbit Capital"] == 3 and "Ribbit" not in board          # most-used spelling wins
    assert sum(1 for n in board if n.lower().startswith("dfs lab")) == 1
    assert sum(1 for n in board if n.startswith("Novastar")) == 1


def test_registry_name_is_kept_for_a_known_investor():
    deals = [_deal(1, ["Y Combinator"]), _deal(2, ["YCombinator"]), _deal(3, ["YCombinator"])]
    board = names(inv.leaderboard(deals, limit=50))
    assert board == {"Y Combinator": 3}


def test_name_search_matches_canonical_names_and_observed_variants():
    deals = [_deal(1, ["Ribbit Capital"]), _deal(2, ["Ribbit"]), _deal(3, ["Novastar Ventures"])]
    assert names(inv.leaderboard(deals, query="Ribbit")) == {"Ribbit Capital": 2}
    assert names(inv.leaderboard(deals, query="novastar")) == {"Novastar Ventures": 1}


def test_ordinary_words_and_different_firms_are_not_merged():
    deals = [_deal(1, ["Play"]), _deal(2, ["Play Ventures"]), _deal(3, ["ReNew"]), _deal(4, ["Renew Capital"]),
             _deal(5, ["Village Capital"]), _deal(6, ["Village Global"]),
             _deal(7, ["Africa Infrastructure Fund"]), _deal(8, ["African Infrastructure Investment Managers"])]
    board = names(inv.leaderboard(deals, limit=50))
    for n in ("Play", "Play Ventures", "ReNew", "Renew Capital", "Village Capital", "Village Global",
              "Africa Infrastructure Fund", "African Infrastructure Investment Managers"):
        assert n in board, n


def test_profile_and_portfolio_follow_the_merged_name():
    deals = [_deal(1, ["Ribbit Capital"], target="Kuda"), _deal(2, ["Ribbit"], target="Chipper Cash")]
    p = inv.profile(deals, "Ribbit")
    assert p["name"] == "Ribbit Capital" and p["deal_count"] == 2
    assert {row["company"] for row in inv.portfolio(deals, "Ribbit")} == {"Kuda", "Chipper Cash"}


def _acq(i, buyer, target="Some Insurer"):
    return {"id": f"a{i}", "deal_type": "acquisition", "buyer": buyer, "target": target, "announced": "2026-03-01"}


def test_a_company_and_its_investment_arm_are_linked_not_merged():
    deals = [_acq(1, "Old Mutual"), _acq(2, "Old Mutual"), _acq(3, "Old Mutual"),
             _deal(1, ["Old Mutual Private Equity"]), _deal(2, ["Old Mutual Private Equity"])]
    board = names(inv.leaderboard(deals, limit=50))
    assert board["Old Mutual"] == 3 and board["Old Mutual Private Equity"] == 2
    assert inv.profile(deals, "Old Mutual")["related"] == [{"name": "Old Mutual Private Equity", "relation": "investment arm"}]
    assert inv.profile(deals, "Old Mutual Private Equity")["related"] == [{"name": "Old Mutual", "relation": "parent company"}]


def test_a_short_name_that_only_invests_is_the_firm_itself():
    deals = [_deal(1, ["AgDevCo"]), _deal(2, ["AgDevCo"]), _deal(3, ["AgDevCo Ventures"])]
    assert names(inv.leaderboard(deals, limit=50)) == {"AgDevCo": 3}


def test_nationalities_bare_suffixes_and_brand_words_never_merge():
    deals = [_deal(1, ["Norwegian Investment Fund"]), _acq(2, "Norwegians"), _deal(3, ["Greenlight"]),
             _deal(4, ["Green Light"])]
    board = names(inv.leaderboard(deals, limit=50))
    assert "Norwegian Investment Fund" in board and "Greenlight" in board and "Green Light" in board
    assert inv.fold_key("Partners") is None and inv.fold_key("Partner") is None
    assert inv.fold_key("Norwegians") != inv.fold_key("Norwegian Investment Fund")


def test_reviewed_identities_merge_and_reviewed_lookalikes_stay_apart():
    deals = [_deal(1, ["Beco"]), _deal(2, ["Beco Capital"]), _acq(3, "Enko"), _deal(4, ["Enko Capital"]),
             _deal(5, ["Spark"]), _deal(6, ["Spark Capital"]), _deal(7, ["Variant"]), _deal(8, ["Variant Investments"])]
    board = names(inv.leaderboard(deals, limit=50))
    assert board["Beco Capital"] == 2 and "Beco" not in board
    assert board["Enko Capital"] == 2 and "Enko" not in board          # reviewed: overrides the parent/arm rule
    for n in ("Spark", "Spark Capital", "Variant", "Variant Investments"):
        assert board[n] == 1, n


def test_profiles_report_record_level_source_coverage_and_recent_sources():
    deals = [
        {**_deal(1, ["Ribbit Capital"]), "sources": [{"publisher": "News", "url": "https://example.com/a"}]},
        _deal(2, ["Ribbit"]),
    ]
    profile = inv.profile(deals, "Ribbit")
    assert profile["source_coverage"] == {"deals_with_sources": 1, "deal_records": 2, "pct": 50}
    sourced = next(row for row in profile["recent"] if row["id"] == "d1")
    assert sourced["sources"][0]["publisher"] == "News"


def test_fund_activity_distinguishes_manager_and_lp_relationships():
    deals = [
        {"id": "fund-1", "deal_type": "fund_raise", "target": "Example Manager", "investors": ["Anchor LP"],
         "announced": "2026-03-01", "sources": [{"publisher": "Source", "url": "https://example.com/fund"}]},
    ]
    assert inv.fund_activity(deals, "Example Manager")[0]["relation"] == "manager"
    lp = inv.fund_activity(deals, "Anchor LP")[0]
    assert lp["relation"] == "LP / anchor" and lp["fund_or_manager"] == "Example Manager"


def test_published_portfolio_is_separate_and_filters_page_furniture():
    from src.engines.investor_portfolios import for_investor

    firms = {"TLcom Capital": {"url": "https://example.com/portfolio",
                               "companies": ["Moniepoint", "LinkedIn", "Site footer"]}}
    rows = for_investor("TLcom", firms)
    assert [row["company"] for row in rows] == ["Moniepoint"]
    assert rows[0]["authority"] == "TLcom Capital"


def test_every_reviewed_entry_cites_a_specific_source():
    import json
    from pathlib import Path
    data = json.loads((Path(inv.__file__).resolve().parents[1] / "data" / "investor_identities.json").read_text())
    for e in data["same"]:
        assert e["evidence"] and e["source"].startswith("https://") and e["source"].rstrip("/").count("/") >= 3, e["use"]


def test_fit_ranks_reported_round_matches_and_explains_the_evidence():
    deals = [
        {**_deal(1, ["Aruwa Capital"], target="Solar One"), "sector": "energy", "country": "KE",
         "countries": ["KE"], "round": "Series A", "amount_usd": 10_000_000},
        {**_deal(2, ["Aruwa Capital"], target="Solar Two"), "sector": "energy", "country": "KE",
         "countries": ["KE"], "round": "Series A", "amount_usd": 8_000_000},
        {**_deal(3, ["Aruwa Capital"], target="Retail One"), "sector": "retail", "country": "NG",
         "countries": ["NG"], "round": "Seed", "amount_usd": 2_000_000},
        {**_deal(4, ["Venture Partners"], target="Retail Two"), "sector": "energy", "country": "NG",
         "countries": ["NG"], "round": "Seed", "amount_usd": 1_000_000},
    ]

    ranked = inv.fit(deals, sector="energy", country="KE", stage="series a",
                     target_round_usd=9_000_000, today="2026-12-01")

    assert ranked[0]["name"] == "Aruwa Capital Management"
    assert ranked[0]["fit_score"] > ranked[1]["fit_score"]
    assert {factor["key"] for factor in ranked[0]["factors"]} == {"sector", "country", "stage", "round_size", "activity"}
    assert "Median reported round" in next(f["evidence"] for f in ranked[0]["factors"] if f["key"] == "round_size")
    assert all(factor["deal_ids"] for factor in ranked[0]["factors"])
    assert {row["name"] for row in ranked} == {"Aruwa Capital Management", "Venture Partners"}


def test_fit_uses_only_equity_investor_participation():
    deals = [
        {**_deal(1, ["Aruwa Capital"], deal_type="acquisition", target="Company"), "sector": "energy",
         "country": "KE", "countries": ["KE"], "round": "Series A"},
    ]
    assert inv.fit(deals, sector="energy") == []


def test_portfolio_follow_on_events_keep_their_source_provenance():
    deals = [
        {**_deal(1, ["Aruwa Capital"], target="Kuda"), "sources": [
            {"publisher": "Funding source", "url": "https://example.com/round"}]},
        {"id": "exit-1", "deal_type": "acquisition", "buyer": "New Owner", "target": "Kuda",
         "announced": "2026-12-01", "sources": [
             {"publisher": "Exit source", "url": "https://example.com/exit"}]},
    ]

    company = inv.portfolio(deals, "Aruwa Capital")[0]

    assert company["sources"][0]["publisher"] == "Funding source"
    assert company["status"] == "exited"
    assert company["status_deal_id"] == "exit-1"
    assert company["status_sources"][0]["publisher"] == "Exit source"


def test_fit_reports_recent_activity_portfolio_overlap_and_latest_fund():
    deals = [
        {**_deal(1, ["Aruwa Capital"], target="Solar One"), "announced": "2026-09-01", "sector": "energy",
         "country": "KE", "countries": ["KE"]},
        {**_deal(2, ["Aruwa Capital"], target="Solar Two"), "announced": "2026-03-01", "sector": "energy",
         "country": "KE", "countries": ["KE"]},
        {**_deal(3, ["Aruwa Capital"], target="Solar One"), "announced": "2024-01-01", "sector": "energy",
         "country": "KE", "countries": ["KE"]},                       # a follow-on: the company is counted once
        {**_deal(4, ["Aruwa Capital"], target="Retail One"), "announced": "2026-02-01", "sector": "retail",
         "country": "KE", "countries": ["KE"]},
        {**_deal(5, ["Venture Partners"], target="Old Co"), "announced": "2022-05-01", "sector": "energy",
         "country": "KE", "countries": ["KE"]},
        {**_deal(6, [], deal_type="fund_raise", target="Aruwa Capital"), "announced": "2024-06-01"},
    ]
    ranked = {r["name"]: r for r in inv.fit(deals, sector="energy", country="KE", today="2026-12-01")}
    aruwa, other = ranked["Aruwa Capital Management"], ranked["Venture Partners"]

    assert aruwa["rounds_last_12m"] == 4 - 1                       # the January 2024 round is outside the window
    assert other["rounds_last_12m"] == 0
    assert aruwa["portfolio_overlap"] == {"companies": 2, "examples": ["Solar One", "Solar Two"],
                                          "basis": "sector and country"}
    assert other["portfolio_overlap"]["companies"] == 1
    assert aruwa["latest_fund"]["announced"] == "2024-06-01" and aruwa["latest_fund"]["phase"] == "investing"
    assert other["latest_fund"] is None


def test_fit_has_no_overlap_figure_when_only_round_size_is_asked():
    deals = [{**_deal(1, ["Aruwa Capital"], target="Solar One"), "sector": "energy", "country": "KE"}]
    row = inv.fit(deals, target_round_usd=1_000_000, today="2026-12-01")[0]
    assert row["portfolio_overlap"] is None
