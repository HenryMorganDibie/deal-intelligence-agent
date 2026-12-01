"""The evidence behind a financial model, tested on real published statements and real stored prices where possible:
historical reconciliation, the assumption register, peer betas and capital structure, precedents and the backtest."""
import json
from datetime import date
from pathlib import Path

import pytest

from src import model_peers as mp
from src.engines import financial_model as fm
from src.engines import model_evidence as ev
from src.engines import peer_beta as pb

FIX = Path(__file__).parent / "fixtures" / "real_financials"
REAL = json.loads((FIX / "jse_statements.json").read_text())["companies"]
WEEKLY = json.loads((FIX / "jse_weekly_returns.json").read_text())
COE = {"country": "ZA", "risk_free_usd": 0.042, "mature_equity_premium": 0.046, "country_premium": 0.03,
       "local_inflation": 0.045, "us_inflation": 0.025}


def seeded(ticker: str, **kw) -> dict:
    c = REAL[ticker]
    profile = {"name": c["name"] or ticker, "country": "ZA", "identity": {"sector": "Consumer Defensive"},
               "market": {"price": 100.0, "shares_outstanding": 500_000_000},
               "financials": {"source": c["source"], "currency": "ZAR", "annual": c["annual"],
                              "period": {"end": max(c["annual"])}}}
    return fm.seed_from_profile(profile, COE, [], today=date(2026, 12, 1), **kw)


# ── Real companies ────────────────────────────────────────────────────────────

@pytest.mark.parametrize("ticker", sorted(REAL))
def test_real_statements_seed_a_complete_reconciled_model(ticker):
    out = fm.build(seeded(ticker)["inputs"])
    review = out["historical_review"]
    assert review["completeness"] == 1.0                      # every core line, every year
    assert review["balance_ties"] and review["balance_tested"] == len(review["years"])
    assert all(r["balance_basis"] == "reported totals" for r in review["years"])
    assert all(abs(y["balance_check"]) < 1e-9 * y["total_assets"] for y in out["projection"]["years"])
    assert out["validation"]["summary"]["revenue"]["n"] == len(review["years"]) - 2
    names = {c["name"] for c in out["checks"]}
    assert "Historical statements at least 80% complete" in names and "No placeholder assumptions left" in names


@pytest.mark.parametrize("ticker", ["SHP.JO", "BVT.JO", "VOD.JO", "MRP.JO"])
def test_clean_income_statements_tie_within_two_percent(ticker):
    review = fm.build(seeded(ticker)["inputs"])["historical_review"]
    assert review["income_ties"] and review["income_tested"] == len(review["years"])


def test_mtn_unsplit_items_are_flagged_not_hidden():
    # MTN's published net income sits well below revenue less the lines Yahoo splits out (hyperinflation, impairments,
    # minorities' share): the review reports each year's gap instead of forcing a tie.
    out = fm.build(seeded("MTN.JO")["inputs"])
    review = out["historical_review"]
    assert not review["income_ties"]
    worst = min(r["income_gap_pct"] for r in review["years"])
    assert worst < -0.1
    check = next(c for c in out["checks"] if c["name"].startswith("Historical income statements"))
    assert not check["passed"] and check["severity"] == "warning" and "not split out" in check["detail"]


def test_drivers_are_the_companys_own_averages_with_their_source():
    s = seeded("SHP.JO")
    a, c = s["inputs"]["assumptions"], REAL["SHP.JO"]["annual"]
    years = sorted(c)[-3:]
    gm = sum(1 - c[y]["cost_of_sales"] / c[y]["revenue"] for y in years) / 3
    assert s["inputs"]["drivers"]["gross_margin"][0] == pytest.approx(gm, abs=1e-4)
    dso = sum(c[y]["receivables"] / c[y]["revenue"] * 365 for y in years) / 3
    assert s["inputs"]["drivers"]["dso"][0] == pytest.approx(dso, abs=0.1)
    assert a["gross_margin"]["basis"].startswith("Company average, 3 year(s)") and "Yahoo" in a["gross_margin"]["source"]
    assert a["dso"]["basis"].startswith("Company average")
    assert s["inputs"]["historicals_estimated"] == {y[:4]: ["other_noncurrent_assets", "other_noncurrent_liabilities"]
                                                    for y in sorted(c)}
    # Shoprite's statements carry no dividends line, so the payout is a labelled placeholder.
    assert a["payout_ratio"]["basis"] == "Placeholder" and "payout_ratio" in s["placeholders"]


def test_backtest_on_shoprite_beats_repeating_last_year():
    v = fm.build(seeded("SHP.JO")["inputs"])["validation"]
    rev = v["summary"]["revenue"]
    assert rev["mape"] < 0.05 and rev["mape"] < rev["naive_mape"]
    # The first walk-forward forecast, by hand: 2025 revenue from 2023-2024 compound growth.
    a = REAL["SHP.JO"]["annual"]
    r23, r24, r25 = a["2023-06-30"]["revenue"], a["2024-06-30"]["revenue"], a["2025-06-30"]["revenue"]
    row = next(r for r in v["rows"] if r["year"] == 2025 and r["metric"] == "revenue")
    assert row["forecast"] == pytest.approx(r24 * r24 / r23) and row["error"] == pytest.approx(r24 * r24 / r23 / r25 - 1)


# ── Peer betas on real stored prices ─────────────────────────────────────────

def _series(sym):
    return {w: float(v) for w, v in WEEKLY["peers"][sym].items()}


MARKET = {w: float(v) for w, v in WEEKLY["market"].items()}


def test_real_jse_betas_are_measured_and_ordered_sensibly():
    b = {s: pb.dimson_beta(_series(s), MARKET) for s in WEEKLY["peers"]}
    assert all(x.get("beta") is not None for x in b.values()), b
    assert b["AGL"]["beta"] > 1.3 > b["SHP"]["beta"]          # a miner above a grocer
    assert 0.9 < b["SBK"]["beta"] < 1.4                        # a large bank near the market
    assert all(x["weeks"] >= 150 for x in b.values())


def test_a_bad_close_cannot_produce_a_beta():
    glitch = _series("VOD")
    weeks = sorted(glitch)
    glitch[weeks[60]], glitch[weeks[61]] = -0.990239, 102.653469   # the unadjusted close stored for Vodacom in Jan 2025
    assert pb.dimson_beta(glitch, MARKET)["beta"] == pytest.approx(pb.dimson_beta(_series("VOD"), MARKET)["beta"], abs=0.08)


def test_dimson_recovers_a_lagged_beta_exactly():
    weeks = sorted(MARKET)
    stock = {w: 1.2 * MARKET[w] + 0.3 * MARKET[weeks[i - 1]] for i, w in enumerate(weeks) if i > 0}
    out = pb.dimson_beta(stock, MARKET)
    assert out["raw_beta"] == pytest.approx(1.5, abs=1e-6) and out["beta"] == pytest.approx(0.67 * 1.5 + 0.33)
    plain = pb.ols([stock[w] for w in weeks[1:]], [[MARKET[w] for w in weeks[1:]]])[0][1]
    assert plain < 1.45                                        # an ordinary regression misses the lagged part


def test_thin_and_short_histories_are_refused_with_a_reason():
    weeks = sorted(MARKET)
    assert "weeks" in pb.dimson_beta({w: MARKET[w] for w in weeks[:30]}, MARKET)["reason"]
    stale = {w: (MARKET[w] if i % 2 else 0.0) for i, w in enumerate(weeks)}
    assert "did not move" in pb.dimson_beta(stale, MARKET)["reason"]


def test_market_index_weights_and_excludes_data_errors():
    rets = {f"S{i}": {"2026-01-05": 0.01 * i} for i in range(10)}
    rets["S9"]["2026-01-05"] = 3.0                              # a data error: left out
    eq = pb.market_index(rets)["2026-01-05"]
    assert eq == pytest.approx(sum(0.01 * i for i in range(9)) / 9)
    w = pb.market_index(rets, weights={f"S{i}": (100.0 if i == 8 else 1.0) for i in range(10)})["2026-01-05"]
    assert w > eq                                               # the heavy name pulls the index toward its return


# ── Peer capital structure, precedents and the gathering ─────────────────────

def test_peer_capital_unlevers_each_beta_at_its_own_structure():
    peers = [{"name": "A", "levered_beta": 1.2, "mcap": 800.0, "debt": 200.0, "cash": 50.0, "tax_rate": 0.25},
             {"name": "B", "levered_beta": 0.9, "mcap": 1000.0, "debt": 0.0},
             {"name": "C", "levered_beta": 1.5, "mcap": 500.0, "debt": 500.0},
             {"name": "D", "mcap": 400.0, "debt": 100.0}]
    pc = ev.peer_capital(peers, default_tax=0.3)
    a = pc["rows"][0]
    assert a["unlevered_beta"] == pytest.approx(1.2 / (1 + 0.75 * 0.25)) and a["debt_weight"] == pytest.approx(0.2)
    assert pc["rows"][2]["unlevered_beta"] == pytest.approx(1.5 / 1.7)
    assert pc["betas"] == 3 and pc["structures"] == 4
    assert pc["median_unlevered_beta"] == pytest.approx(sorted([1.2 / 1.1875, 0.9, 1.5 / 1.7])[1])


def test_seed_takes_beta_structure_and_exit_multiple_from_peers():
    peers = [{"name": f"P{i}", "exchange": "jse", "symbol": f"P{i}", "levered_beta": b, "mcap": 1000.0, "debt": d,
              "cash": 0.0, "ev_ebitda": m} for i, (b, d, m) in enumerate([(0.8, 250.0, 7.0), (1.0, 0.0, 8.0),
                                                                          (1.2, 500.0, 9.5), (0.9, 100.0, 6.5)])]
    s = seeded("SHP.JO", capital_peers=peers)
    raw, a = s["inputs"], s["inputs"]["assumptions"]
    pc = ev.peer_capital(peers, 0.27)
    assert raw["capital"]["unlevered_beta"] == pytest.approx(round(pc["median_unlevered_beta"], 3))
    assert raw["capital"]["target_debt_weight"] == pytest.approx(round(pc["median_debt_weight"], 4))
    assert raw["terminal"]["exit_multiple"] == pytest.approx(7.5)
    assert a["unlevered_beta"]["basis"] == "Peer median of 4 measured betas" and "exit_multiple" not in s["placeholders"]
    out = fm.build(raw)
    assert out["peer_capital"]["betas"] == 4
    assert any(r["multiple"] == "ev_ebitda" and r["peers"] == 4 for r in out["relative"]["comps"])
    beta_check = next(c for c in out["checks"] if c["name"].startswith("Unlevered beta within"))
    assert beta_check["passed"]


def test_peer_row_converts_currency_and_computes_ev_multiples():
    listing = {"name": "Peer", "exchange": "jse", "symbol": "PEE", "mcap": 1_800.0, "currency": "ZAR"}
    fund = {"currency": "USD", "debt": 20.0, "cash": 5.0, "ebitda": 25.0, "revenue": 100.0, "minority_interest": 0.0,
            "period": "2025-12-31", "tax_rate": 0.27, "source": "Yahoo"}
    row = mp.peer_row(listing, fund, {"beta": 1.1, "raw_beta": 1.15, "r2": 0.2, "weeks": 150, "zero_share": 0.0},
                      {"ZAR": 18.0})
    assert row["debt"] == pytest.approx(360.0) and row["ev"] == pytest.approx(1_800 + 360 - 90)
    assert row["ev_ebitda"] == pytest.approx(round(2_070 / 450, 2)) and row["levered_beta"] == 1.1


def test_gather_peers_with_stored_prices_and_statements():
    calls = []

    class R:
        status_code = 200

        def json(self):
            return {"market": WEEKLY["market"], "peers": {"SHP": WEEKLY["peers"]["SHP"], "AGL": WEEKLY["peers"]["AGL"]}}

    def rpc(fn, args):
        calls.append((fn, args))
        return R()
    fin = {"unit": "ZAR", "source": "Yahoo", "annual": {"2025-12-31": {"revenue": 100.0, "ebitda": 20.0, "total_debt": 30.0,
                                                                         "cash": 10.0, "profit_before_tax": 10.0, "income_tax": 2.7}}}
    listings = [{"exchange": "jse", "symbol": f"X{i}", "mcap": 10.0} for i in range(8)]
    peers = [{"name": "Shoprite", "exchange": "jse", "symbol": "SHP", "mcap": 200.0, "currency": "ZAR"},
             {"name": "Anglo", "exchange": "jse", "symbol": "AGL", "mcap": 400.0, "currency": "ZAR"},
             {"name": "Far Away", "exchange": "nse", "symbol": "FAR", "mcap": 50.0, "currency": "KES"}]
    mp._beta_cache.clear()
    mp._fund_cache.clear()
    rows = mp.gather_peers(peers, {}, rpc, lambda t: fin, today=date(2026, 12, 1), listings=listings)
    assert rows[0]["levered_beta"] > 0 and rows[1]["levered_beta"] > rows[0]["levered_beta"]
    assert rows[0]["ev_ebitda"] == pytest.approx((200 + 30 - 10) / 20)
    assert "ev_ebitda" not in rows[2]                          # Nairobi: no statements source for peers
    jse_call = next(a for f, a in calls if a["p_exchange"] == "jse")
    assert jse_call["p_weights"]["X0"] == 10.0 and sorted(jse_call["p_symbols"]) == ["AGL", "SHP"]


def test_choose_peers_prefers_the_home_exchange_then_size():
    rows = [{"name": "Self", "exchange": "jse", "symbol": "SLF", "mcap_usd": 9e9},
            {"name": "Abroad Big", "exchange": "egx", "symbol": "AB", "mcap_usd": 8e9},
            {"name": "Home Small", "exchange": "jse", "symbol": "HS", "mcap_usd": 1e8},
            {"name": "Home Big", "exchange": "jse", "symbol": "HB", "mcap_usd": 5e9},
            {"name": "Stale", "exchange": "jse", "symbol": "ST", "mcap_usd": 7e9, "stale": True}]
    out = mp.choose_peers(rows, {"name": "Self", "listing": {"exchange": "jse", "symbol": "SLF"}})
    assert [r["symbol"] for r in out] == ["HB", "HS", "AB"]


def test_precedent_deals_imply_full_values_only_from_reported_figures():
    deals = [
        {"id": "a1", "sector": "telecom", "deal_type": "acquisition", "target": "Tower Co", "country": "KE",
         "announced": "2026-05-01", "amount_usd": 60e6, "stake_pct": 30, "headline": "Buyer takes 30% of Tower Co"},
        {"id": "a2", "sector": "telecom", "deal_type": "acquisition", "target": "Fibre Co", "country": "NG",
         "announced": "2026-09-01", "amount_usd": 10e6, "headline": "Fibre Co sold at 8.5x EBITDA"},
        {"id": "a3", "sector": "telecom", "deal_type": "equity_funding", "target": "Not An Acquisition"},
        {"id": "a4", "sector": "banking", "deal_type": "acquisition", "target": "Other sector"},
        {"id": "a5", "sector": "telecom", "deal_type": "acquisition", "target": "Valued", "country": "KE",
         "announced": "2025-01-01", "implied_valuation_usd": 500e6},
    ]
    out = mp.precedent_deals(deals, "telecom", "KE")
    assert [d["target"] for d in out] == ["Tower Co", "Valued", "Fibre Co"]      # home market first, newest first
    assert out[0]["implied_value_usd"] == pytest.approx(200e6) and "30% stake" in out[0]["basis"]
    assert "implied_value_usd" not in out[2] and out[2]["ev_ebitda"] == 8.5      # no stake: no value is inferred
    assert mp.deal_sector("Communication Services") == "telecom" and mp.deal_sector("Consumer Defensive") == "manufacturing"
    bench = ev.precedent_benchmark(out, model_ev=3_600e6, usd_rate=18.0)
    assert bench["model_ev_usd"] == pytest.approx(200e6) and bench["model_rank"] == pytest.approx(0.5)
    assert bench["valued"] == 2 and bench["with_multiples"] == 1


# ── Reconciliation and register on constructed cases ─────────────────────────

def _raw(**hist_overrides):
    base = {"year": 2025, "revenue": 1000.0, "cogs": 600.0, "opex": 200.0, "da": 50.0, "interest_expense": 20.0,
            "tax": 39.0, "net_income": 91.0, "cash": 100.0, "receivables": 120.0, "inventory": 80.0, "ppe": 500.0,
            "other_current_assets": 0.0, "other_noncurrent_assets": 100.0, "payables": 90.0,
            "other_current_liabilities": 0.0, "debt": 300.0, "revolver": 0.0, "other_noncurrent_liabilities": 10.0,
            "equity": 500.0, "capex": 60.0}
    base.update(hist_overrides)
    prior = {**base, "year": 2024, "revenue": 900.0}
    return {"years": 5, "historicals": [prior, base], "drivers": {
        "revenue_growth": [0.1] * 5, "gross_margin": [0.4] * 5, "opex_pct": [0.2] * 5, "da_pct": [0.05] * 5,
        "capex_pct": [0.06] * 5, "tax_rate": [0.3] * 5, "interest_rate_debt": [0.07] * 5},
        "capital": {"risk_free": 0.04, "erp": 0.05, "marginal_tax": 0.3}, "terminal": {"growth": 0.03},
        "bridge": {"shares_basic": 100}}


def test_review_flags_income_and_balance_gaps_on_lines_given():
    out = fm.build(_raw(net_income=150.0, equity=560.0))
    r = out["historical_review"]
    y = r["years"][-1]
    assert y["income_gap"] == pytest.approx(150 - (1000 - 600 - 200 - 50 - 20 - 39))
    assert y["balance_gap"] == pytest.approx(-60.0) and y["balance_basis"] == "lines given"
    assert not r["income_ties"] and not r["balance_ties"] and len(r["issues"]) == 4


def test_missing_lines_lower_completeness_and_skip_tests():
    raw = _raw()
    for h in raw["historicals"]:
        for k in ("receivables", "inventory", "payables", "ppe", "capex"):
            h.pop(k)
    r = fm.build(raw)["historical_review"]
    assert r["completeness"] == pytest.approx(10 / 15)
    assert r["years"][-1]["missing"] == ["Receivables", "Inventory", "PP&E", "Payables", "Capex"]
    check = next(c for c in fm.build(raw)["checks"] if c["name"].startswith("Historical statements"))
    assert not check["passed"]


def test_register_flags_a_margin_outside_the_record_and_labelled_placeholders():
    raw = _raw()
    raw["drivers"]["gross_margin"] = [0.55] * 5                 # the company earned 40%
    raw["assumptions"] = {"dso": {"basis": "Placeholder", "detail": "replace from the notes"},
                          "gross_margin": {"basis": "Management guidance", "source": "FY25 results call"}}
    out = fm.build(raw)
    reg = out["assumptions"]
    gm = next(r for r in reg["rows"] if r["key"] == "gross_margin")
    assert gm["hist_high"] == pytest.approx(0.4) and gm["flag"] and gm["basis"] == "Management guidance"
    assert reg["outside_range"] == ["Gross margin"] and reg["placeholders"] == ["Receivable days"]
    failed = {c["name"] for c in out["checks"] if not c["passed"]}
    assert {"Forecast drivers within the company's historical range", "No placeholder assumptions left"} <= failed
