import io
import math
import shutil
import subprocess
import zipfile
from datetime import date

import pytest

from src.engines import financial_model as fm
from src.engines import model_workbook as mw


def flat(**over):
    """Revenue 1,000, no growth, EBIT 150, no debt, no working capital: FCFF is 105 every year."""
    raw = {
        "company": "Flat Co", "currency": "NGN", "years": 5, "valuation_date": "2025-12-31",
        "base_period_end": "2025-12-31", "mid_year": False,
        "historicals": [{"year": 2025, "revenue": 1000, "cogs": 500, "opex": 300, "da": 50, "cash": 100,
                         "ppe": 500, "equity": 600}],
        "drivers": {"revenue_growth": 0, "gross_margin": 0.5, "opex_pct": 0.3, "da_pct": 0.05, "capex_pct": 0.05,
                    "dso": 0, "dio": 0, "dpo": 0, "tax_rate": 0.3, "interest_rate_debt": 0.1},
        "capital": {"risk_free": 0.04, "erp": 0.05, "marginal_tax": 0.3, "wacc_override": 0.10},
        "terminal": {"method": "gordon", "growth": 0.0, "exit_multiple": 5},
        "bridge": {"shares_basic": 100, "price": 10},
        "monte_carlo": {"runs": 200},
    }
    for k, v in over.items():
        if isinstance(v, dict) and isinstance(raw.get(k), dict):
            raw[k] = {**raw[k], **v}
        else:
            raw[k] = v
    return raw


def rich():
    return {
        "company": "Acme", "currency": "NGN", "years": 5, "valuation_date": "2026-06-30", "base_period_end": "2025-12-31",
        "historicals": [{"year": 2024, "revenue": 900},
                        {"year": 2025, "revenue": 1000, "cogs": 600, "opex": 200, "da": 30, "cash": 100,
                         "receivables": 120, "inventory": 80, "ppe": 400, "payables": 90, "debt": 300, "equity": 310}],
        "drivers": {"revenue_growth": [0.15, 0.13, 0.11, 0.09, 0.07], "gross_margin": 0.4, "opex_pct": 0.2,
                    "da_pct": 0.03, "capex_pct": 0.04, "dso": 44, "dio": 48, "dpo": 55, "tax_rate": 0.3,
                    "interest_rate_debt": 0.18, "payout_ratio": 0.3, "debt_repayment": 50, "min_cash_pct": 0.05},
        "capital": {"basis": "local", "risk_free": 0.042, "erp": 0.046, "crp": 0.06, "unlevered_beta": 0.8,
                    "target_debt_weight": 0.25, "marginal_tax": 0.3, "country_default_spread": 0.04,
                    "local_inflation": 0.2, "us_inflation": 0.025},
        "terminal": {"method": "gordon", "growth": 0.08, "ronic": 0.25, "exit_multiple": 6},
        "bridge": {"shares_basic": 100, "price": 9, "options": [{"count": 5, "strike": 3}]},
        "comps": [{"name": "A", "ev_ebitda": 5, "pe": 8}, {"name": "B", "ev_ebitda": 7, "pe": 11},
                  {"name": "C", "ev_ebitda": 6}],
        "precedents": [{"name": "T", "ev_ebitda": 8}],
        "lbo": {"entry_multiple": 6, "exit_multiple": 6, "leverage": 3, "interest_rate": 0.2, "hold_years": 5},
        "monte_carlo": {"runs": 300},
    }


def test_flat_perpetuity_matches_closed_form():
    out = fm.build(flat())
    assert all(abs(y["fcff"] - 105) < 1e-9 for y in out["projection"]["years"])
    assert out["dcf"]["enterprise_value"] == pytest.approx(1050)          # 105 / 10%
    assert out["bridge"]["equity_value"] == pytest.approx(1150)           # plus cash 100
    assert out["bridge"]["per_share"] == pytest.approx(11.5)
    assert out["bridge"]["upside"] == pytest.approx(0.15)


def test_mid_year_convention_brings_every_flow_forward_half_a_year():
    out = fm.build(flat(mid_year=True))
    assert out["dcf"]["enterprise_value"] == pytest.approx(1050 * 1.1 ** 0.5)


def test_stub_period_counts_only_the_rest_of_the_first_year():
    out = fm.build(flat(valuation_date="2026-07-02"))
    first = out["dcf"]["rows"][0]
    assert first["fraction"] == pytest.approx(182 / 365)
    assert first["fcff"] == pytest.approx(105 * 182 / 365)


def test_exit_multiple_and_cross_checks():
    out = fm.build(flat(terminal={"method": "exit_multiple", "exit_multiple": 5}))
    ebitda = 200
    pv = sum(105 / 1.1 ** t for t in range(1, 6))
    assert out["dcf"]["enterprise_value"] == pytest.approx(pv + ebitda * 5 / 1.1 ** 5)
    assert out["dcf"]["implied_exit_multiple"] == pytest.approx(1050 / ebitda)   # perpetuity TV / EBITDA
    tv = ebitda * 5
    assert out["dcf"]["implied_perpetuity_growth"] == pytest.approx((tv * 0.1 - 105) / (tv + 105))


def test_value_driver_with_zero_growth_equals_nopat_over_wacc():
    out = fm.build(flat(terminal={"method": "value_driver", "growth": 0.0, "ronic": 0.2}))
    assert out["dcf"]["enterprise_value"] == pytest.approx(1050)


def test_three_statements_balance_and_reconcile():
    out = fm.build(rich())
    for y in out["projection"]["years"]:
        assert abs(y["balance_check"]) < 1e-6
        flows = y["cash_from_operations"] + y["cash_from_investing"] + y["cash_from_financing"]
        assert y["net_change_cash"] == pytest.approx(flows)
    names = {c["name"]: c for c in out["checks"]}
    assert names["Balance sheet balances every year"]["passed"]
    assert names["Cash flow statement reconciles to the balance sheet"]["passed"]


def test_unbalanced_opening_balance_sheet_is_plugged_and_reported():
    raw = flat()
    raw["historicals"][0]["equity"] = 900                                    # 300 more claims than assets
    out = fm.build(raw)
    assert out["projection"]["opening"]["balancing_item"] == pytest.approx(300)
    gap = next(c for c in out["checks"] if c["name"].startswith("Base-year balance sheet"))
    assert not gap["passed"] and gap["severity"] == "warning"


def test_tax_losses_shield_profit_until_used():
    raw = flat(drivers={"nol_opening": 250})
    out = fm.build(raw)
    y1, y2 = out["projection"]["years"][:2]
    assert y1["ebt"] == pytest.approx(150)
    assert y1["tax"] == 0 and y1["nol_closing"] == pytest.approx(100)
    assert y2["tax"] == pytest.approx(50 * 0.3) and y2["nol_closing"] == 0


def test_revolver_draws_to_keep_minimum_cash_and_repays_later():
    raw = flat(drivers={"min_cash_pct": 0.5, "payout_ratio": 0.0})        # minimum cash 500 against 100 opening
    out = fm.build(raw)
    y1 = out["projection"]["years"][0]
    assert y1["revolver_draw"] > 0 and y1["cash"] == pytest.approx(500)
    later = out["projection"]["years"][-1]
    assert later["revolver"] < y1["revolver"]
    assert all(abs(y["balance_check"]) < 1e-6 for y in out["projection"]["years"])


def test_wacc_build_relevers_beta_and_converts_to_local_currency():
    out = fm.build(rich())
    w = out["cost_of_capital"]
    assert w["levered_beta"] == pytest.approx(0.8 * (1 + 0.7 / 3))
    ke_usd = 0.042 + w["levered_beta"] * 0.046 + 0.06
    assert w["cost_of_equity_usd"] == pytest.approx(ke_usd)
    assert w["cost_of_equity"] == pytest.approx((1 + ke_usd) * 1.2 / 1.025 - 1)
    rating, spread = fm.synthetic_rating(w["interest_cover"])
    assert w["synthetic_rating"] == rating
    assert w["pretax_cost_of_debt"] == pytest.approx((1 + 0.042 + spread + 0.04) * 1.2 / 1.025 - 1)
    assert w["wacc"] == pytest.approx(0.75 * w["cost_of_equity"] + 0.25 * w["pretax_cost_of_debt"] * 0.7)


def test_synthetic_rating_table():
    assert fm.synthetic_rating(None)[0] == "AAA"
    assert fm.synthetic_rating(10)[0] == "AAA"
    assert fm.synthetic_rating(3.5)[0] == "A-"
    assert fm.synthetic_rating(0.1)[0] == "D"


def test_treasury_stock_method_dilutes_only_in_the_money_options():
    shares, ps = fm.diluted_shares(100, [{"count": 10, "strike": 5}, {"count": 10, "strike": 50}], 1000)
    # Per share p solves p (100 + 10 (1 - 5/p)) = 1000, so 110p - 50 = 1000 and p = 1050 / 110
    assert ps == pytest.approx(1050 / 110)
    assert shares == pytest.approx(110 - 50 / (1050 / 110))


def test_sensitivity_grid_centre_is_the_base_case():
    out = fm.build(rich())
    s = out["sensitivities"]
    assert s["wacc_by_growth"][2][2] == pytest.approx(out["per_share_by_method"]["gordon"])
    assert s["growth_by_margin"][2][2] == pytest.approx(out["bridge"]["per_share"])
    assert s["wacc_by_growth"][0][2] > s["wacc_by_growth"][4][2]          # lower WACC, higher value


def test_scenarios_are_probability_weighted():
    out = fm.build(rich())
    sc = out["scenarios"]
    assert [r["name"] for r in sc["rows"]] == ["Bear", "Base", "Bull"]
    bear, base, bull = (r["per_share"] for r in sc["rows"])
    assert bear < base < bull
    assert sc["weighted_per_share"] == pytest.approx(0.3 * bear + 0.4 * base + 0.3 * bull)


def test_monte_carlo_is_reproducible_and_centred_on_the_base_case():
    a, b = fm.build(rich())["monte_carlo"], fm.build(rich())["monte_carlo"]
    assert a["percentiles"] == b["percentiles"]
    assert a["percentiles"]["5"] < a["percentiles"]["50"] < a["percentiles"]["95"]
    base = fm.build(rich())["per_share_by_method"]["gordon"]
    assert abs(a["percentiles"]["50"] / base - 1) < 0.15
    assert sum(a["histogram"]["counts"]) <= a["valid"]


def test_comparables_apply_interquartile_multiples():
    out = fm.build(rich())
    ev = next(r for r in out["relative"]["comps"] if r["multiple"] == "ev_ebitda")
    assert (ev["low"], ev["median"], ev["high"]) == (5.5, 6, 6.5)
    ebitda_ltm = 1000 - 600 - 200
    equity = 6 * ebitda_ltm + 100 - 300
    assert ev["per_share_median"] == pytest.approx(fm.diluted_shares(100, [{"count": 5, "strike": 3}], equity)[1])


def test_lbo_returns_and_irr_grid():
    out = fm.build(rich())
    L = out["lbo"]
    assert L["entry_ev"] == pytest.approx(6 * 200)
    assert L["entry_equity"] == pytest.approx(1200 * 1.02 - 600)
    assert L["irr"] == pytest.approx(L["moic"] ** (1 / 5) - 1)
    assert L["irr_grid"][0][2] > L["irr_grid"][2][0]                       # cheaper entry, richer exit
    # Cash left after the debt is repaid belongs to the sponsor at exit.
    last = L["schedule"][-1]
    assert L["exit_equity"] == pytest.approx(L["exit_ev"] - last["debt"] + last["cash"])
    flows = sum(r["levered_fcf"] for r in L["schedule"])
    assert last["cash"] - last["debt"] == pytest.approx(flows - L["entry_debt"])


def test_irr_helper():
    assert fm.irr([-100, 0, 0, 133.1]) == pytest.approx(0.1, abs=1e-6)
    assert fm.irr([100, 50]) is None


def test_bank_excess_return_model():
    raw = rich()
    raw["bank"] = {"book_equity": 1000, "roe": 0.2, "payout": 0.5, "cost_of_equity": 0.15, "growth": 0.05}
    B = fm.build(raw)["bank"]
    assert B["justified_pb"] == pytest.approx((0.2 - 0.05) / (0.15 - 0.05))
    # With ROE constant and growth equal to the retention-driven growth (ROE x retention = 10%), the excess-return
    # value stays close to the justified P/B on opening book; it is above book because ROE exceeds the cost of equity.
    assert B["equity_value_excess_return"] > 1000
    assert B["per_share_excess_return"] == pytest.approx(B["equity_value_excess_return"] / 100)


def test_invalid_inputs_raise_model_errors():
    with pytest.raises(fm.ModelError, match="revenue"):
        fm.build(flat(historicals=[{"year": 2025, "revenue": 0}]))
    with pytest.raises(fm.ModelError, match="local inflation"):
        fm.build(flat(capital={"basis": "local"}))
    with pytest.raises(fm.ModelError, match="years"):
        fm.build(flat(years=20))
    out = fm.build(flat(terminal={"growth": 0.12}))                        # g above WACC
    assert out["dcf"]["enterprise_value"] is None
    assert not next(c for c in out["checks"] if c["name"] == "Terminal growth below WACC")["passed"]


def test_output_is_json_safe():
    import json
    json.dumps(fm.build(rich()), allow_nan=False)


def test_seed_from_a_yahoo_style_profile():
    profile = {
        "name": "Seed Co", "country": "ZA", "identity": {"sector": "Consumer Defensive"},
        "market": {"price": 50.0, "shares_outstanding": 1_000_000},
        "financials": {"source": "Yahoo Finance annual statements", "currency": "ZAR",
                       "period": {"end": "2025-06-30", "months": 12},
                       "annual": {"2025-06-30": {"revenue": 1_100_000, "gross_profit": 440_000, "operating_profit": 132_000,
                                                 "ebitda": 165_000, "profit_before_tax": 120_000, "income_tax": 33_000,
                                                 "profit_after_tax": 87_000, "total_assets": 900_000,
                                                 "total_liabilities": 500_000, "total_equity": 400_000,
                                                 "total_debt": 200_000, "cash": 80_000, "capex": -44_000},
                                  "2023-06-30": {"revenue": 900_000}}},
    }
    coe = {"country": "ZA", "risk_free_usd": 0.042, "mature_equity_premium": 0.046, "country_premium": 0.03,
           "local_inflation": 0.05, "us_inflation": 0.025}
    seeded = fm.seed_from_profile(profile, coe, [{"name": "Peer", "pe": 12, "pb": 2}], today=date(2026, 1, 15))
    raw = seeded["inputs"]
    assert raw["drivers"]["revenue_growth"][0] == pytest.approx((1.1e6 / 9e5) ** 0.5 - 1, abs=1e-4)
    assert raw["drivers"]["gross_margin"][0] == pytest.approx(0.4)
    assert raw["drivers"]["da_pct"][0] == pytest.approx(0.03)
    assert raw["capital"]["basis"] == "local" and raw["capital"]["marginal_tax"] == 0.27
    assert raw["comps"] == [{"name": "Peer", "pe": 12, "pb": 2}]
    out = fm.build(raw)                                                    # the draft runs as it stands
    assert out["bridge"]["per_share"] and all(abs(y["balance_check"]) < 1e-6 for y in out["projection"]["years"])
    assert not out["projection"]["opening"]["balancing_item"]


def test_seed_needs_revenue():
    with pytest.raises(fm.ModelError):
        fm.seed_from_profile({"name": "X", "financials": {}}, None, [])


def test_workbook_is_a_valid_xlsx_with_formulas():
    data = mw.build_workbook(rich())
    z = zipfile.ZipFile(io.BytesIO(data))
    names = z.namelist()
    assert "xl/workbook.xml" in names and "xl/styles.xml" in names
    wbxml = z.read("xl/workbook.xml").decode()
    for sheet in ("Cover", "Model", "Valuation", "Sensitivity", "Scenarios", "Monte Carlo", "Comparables", "LBO",
                  "Football field", "Checks"):
        assert f'name="{sheet}"' in wbxml
    model = z.read("xl/worksheets/sheet2.xml").decode()
    assert "<f>" in model and "OPTAX" not in model and "Valuation!$B$" in model
    try:
        import openpyxl
    except ImportError:
        return
    wb = openpyxl.load_workbook(io.BytesIO(data))
    assert wb["Valuation"]["A1"].value.startswith("Acme")


@pytest.mark.skipif(not shutil.which("soffice"), reason="LibreOffice is needed to recalculate the workbook")
def test_workbook_formulas_recalculate_to_the_engine_values(tmp_path):
    raw = rich()
    path = tmp_path / "m.xlsx"
    path.write_bytes(mw.build_workbook(raw))
    subprocess.run(["soffice", "--headless", "--convert-to",
                    "csv:Text - txt - csv (StarCalc):44,34,UTF8,1,,0,false,true,false,false,false,-1",
                    str(path), "--outdir", str(tmp_path)], capture_output=True, timeout=120)
    csv = tmp_path / "m-Valuation.csv"
    if not csv.exists():
        pytest.skip("LibreOffice did not export the sheets")
    rows = {line.split(",")[0]: line.split(",")[1] for line in csv.read_text().splitlines() if "," in line}
    out = fm.build(raw)
    assert float(rows["Value per share"]) == pytest.approx(out["bridge"]["per_share"], rel=1e-9)
    assert float(rows["Enterprise value: exit multiple"]) == pytest.approx(out["dcf"]["enterprise_values"]["exit_multiple"], rel=1e-9)
    assert float(rows["Enterprise value: value driver"]) == pytest.approx(out["dcf"]["enterprise_values"]["value_driver"], rel=1e-9)
    model = (tmp_path / "m-Model.csv").read_text().splitlines()
    check = next(line for line in model if line.startswith("Check:") or line.startswith('"Check:'))
    assert all(float(v) == 0 for v in check.split(",")[1:] if v)


def test_api_model_and_workbook_routes():
    from fastapi.testclient import TestClient
    import api.index as api
    client = TestClient(api.app)
    r = client.post("/api/valuation/model", json=rich())
    assert r.status_code == 200 and r.json()["bridge"]["per_share"] > 0
    bad = client.post("/api/valuation/model", json={"historicals": []})
    assert bad.status_code == 422 and "historical" in bad.json()["detail"]
    x = client.post("/api/valuation/model/xlsx", json=rich())
    assert x.status_code == 200
    assert x.headers["content-type"].startswith("application/vnd.openxmlformats")
    assert 'filename="Acme-financial-model.xlsx"' in x.headers["content-disposition"]
    assert zipfile.is_zipfile(io.BytesIO(x.content))


def test_api_seed_route(monkeypatch):
    from fastapi.testclient import TestClient
    import api.index as api
    from src import hosted_market as hm_mod

    async def fake_company(**kw):
        return {"name": "Seed Co", "country": "NG", "identity": {"sector": "Industrial Goods"},
                "financials": {"source": "NGX", "currency": "NGN", "period": {"end": "2025-12-31"},
                               "items": {"revenue": {"current": 1000.0, "prior": 800.0},
                                         "operating_profit": {"current": 150.0, "prior": 100.0},
                                         "cost_of_sales": {"current": 600.0, "prior": 500.0},
                                         "total_assets": {"current": 1200.0, "prior": 1000.0},
                                         "total_equity": {"current": 600.0, "prior": 500.0}}}}
    monkeypatch.setattr(hm_mod, "company", fake_company)
    monkeypatch.setattr(hm_mod, "_market_snapshot", lambda: {"exchanges": {}})
    r = TestClient(api.app).get("/api/valuation/model/seed", params={"name": "Seed Co"})
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["inputs"]["historicals"][-1]["revenue"] == 1000.0
    assert body["inputs"]["drivers"]["revenue_growth"][0] == pytest.approx(0.25)
    assert math.isclose(body["inputs"]["capital"]["marginal_tax"], 0.30)


# ── Correlated simulation, volatility based scenarios, and share derivation ──────

def test_correlation_matrix_is_valid_and_the_cholesky_factor_reproduces_it():
    mat = fm.correlation_matrix(fm.DEFAULT_CORRELATION)
    low = fm.cholesky(mat)
    for i in range(4):
        for j in range(4):
            assert sum(low[i][k] * low[j][k] for k in range(4)) == pytest.approx(mat[i][j], abs=1e-9)


def test_inconsistent_correlations_are_refused():
    raw = rich()
    raw["monte_carlo"] = {"runs": 50, "correlation": {"growth_margin": 0.9, "growth_wacc": -0.9, "margin_wacc": 0.9}}
    with pytest.raises(fm.ModelError, match="correlation"):
        fm.build(raw)


def test_correlated_and_independent_runs_differ_and_both_are_reported():
    raw = rich()
    raw["monte_carlo"] = {"runs": 1000}
    cor = fm.build(raw)["monte_carlo"]
    raw["monte_carlo"] = {"runs": 1000, "independent": True}
    ind = fm.build(raw)["monte_carlo"]
    assert cor["correlated"] is True and ind["correlated"] is False
    assert cor["comparison"]["label"] == "Independent" and ind["comparison"]["label"] == "Correlated"
    # The comparison column of one run is the same simulation as the main column of the other.
    assert cor["comparison"]["mean"] == pytest.approx(ind["mean"], rel=1e-9)
    assert cor["comparison"]["sd"] == pytest.approx(ind["sd"], rel=1e-9)
    assert cor["sd"] != pytest.approx(ind["sd"], rel=1e-6)


def test_independent_with_zero_correlations_matches_the_independent_simulation():
    raw = rich()
    raw["monte_carlo"] = {"runs": 300, "independent": True}
    a = fm.build(raw)["monte_carlo"]
    raw["monte_carlo"] = {"runs": 300, "correlation": {k: 0.0 for k in fm.DEFAULT_CORRELATION}}
    b = fm.build(raw)["monte_carlo"]
    assert a["mean"] == pytest.approx(b["mean"], rel=1e-9) and a["sd"] == pytest.approx(b["sd"], rel=1e-9)


def test_default_scenarios_sit_at_the_10th_and_90th_percentiles_of_the_simulation_spreads():
    raw = rich()
    raw["monte_carlo"] = {"runs": 0, "growth_sd": 0.05, "margin_sd": 0.01, "wacc_sd": 0.02}
    rows = {r["name"]: r for r in fm.build(raw)["scenarios"]["rows"]}
    assert rows["Bear"]["growth_shift"] == pytest.approx(-1.2816 * 0.05, abs=1e-4)
    assert rows["Bull"]["margin_shift"] == pytest.approx(1.2816 * 0.01, abs=1e-4)
    assert rows["Bear"]["wacc_shift"] == pytest.approx(1.2816 * 0.02, abs=1e-4)
    assert [rows[n]["probability"] for n in ("Bear", "Base", "Bull")] == [0.3, 0.4, 0.3]


def _hist_profile(years, eps=None):
    annual = {f"{y}-12-31": {"revenue": r, "operating_profit": r * 0.2, "profit_after_tax": r * 0.1, "income_tax": r * 0.04,
                             "profit_before_tax": r * 0.14, "total_equity": r, "cash": r * 0.1}
              for y, r in years.items()}
    if eps:
        annual[f"{max(years)}-12-31"]["eps"] = eps
    return {"name": "Hist Co", "market": {"price": 10.0}, "financials": {"source": "test", "currency": "KES",
            "period": {"end": f"{max(years)}-12-31", "months": 12}, "annual": annual}}


def test_seed_measures_spreads_from_four_years_and_flags_defaults_for_fewer():
    coe = {"country": "KE", "risk_free_usd": 0.042, "mature_equity_premium": 0.046, "country_premium": 0.06,
           "local_inflation": 0.05, "us_inflation": 0.025}
    four = fm.seed_from_profile(_hist_profile({2022: 100.0, 2023: 130.0, 2024: 140.0, 2025: 180.0}), coe, [])
    assert four["inputs"]["monte_carlo"]["growth_sd"] not in (0.03, 0.0)
    assert "monte_carlo_spreads" not in four["placeholders"] or "margin" in str(four["notes"])
    two = fm.seed_from_profile(_hist_profile({2024: 100.0, 2025: 130.0}), coe, [])
    assert two["inputs"]["monte_carlo"]["growth_sd"] == 0.03 and "monte_carlo_spreads" in two["placeholders"]
    assert two["inputs"]["monte_carlo"]["wacc_sd"] == pytest.approx(0.015)          # a quarter of the 6% premium
    assert [r["probability"] for r in two["inputs"]["scenarios"]] == [0.3, 0.4, 0.3]


def test_seed_derives_shares_from_eps_when_no_share_count_is_given():
    seeded = fm.seed_from_profile(_hist_profile({2024: 100.0, 2025: 130.0}, eps=0.5), None, [])
    shares = seeded["inputs"]["bridge"]["shares_basic"]
    assert shares == round(130.0 * 0.1 / 0.5)
    assert any("derived from earnings per share" in n for n in seeded["notes"])
    none = fm.seed_from_profile(_hist_profile({2024: 100.0, 2025: 130.0}), None, [])
    assert none["inputs"]["bridge"]["shares_basic"] is None and "shares_basic" in none["placeholders"]


def test_terminal_growth_follows_local_inflation_instead_of_a_fixed_ceiling():
    coe = {"country": "NG", "risk_free_usd": 0.043, "mature_equity_premium": 0.045, "country_premium": 0.079,
           "local_inflation": 0.23, "us_inflation": 0.027}
    profile = _hist_profile({2024: 100.0, 2025: 130.0})
    seeded = fm.seed_from_profile(profile, coe, [])
    expected = fm.to_local(0.043, 0.23, 0.027) - 0.01
    assert seeded["inputs"]["terminal"]["growth"] == pytest.approx(expected, abs=1e-4) and expected > 0.08


def test_a_minority_line_that_is_a_profit_attribution_is_not_deducted_in_the_bridge():
    profile = _hist_profile({2024: 100.0, 2025: 130.0})
    for items in profile["financials"]["annual"].values():
        items.update({"total_assets": 500.0, "total_liabilities": 300.0, "total_equity": 200.0, "minority_interest": -20.0})
    seeded = fm.seed_from_profile(profile, None, [])
    assert "minority_interest" not in seeded["inputs"]["bridge"]
    assert any("profit attributed to minorities" in n for n in seeded["notes"])
    assert all(v["minority_interest"] == 0 for v in seeded["inputs"]["historicals_reported"].values())


def test_derived_shares_use_profit_attributable_to_owners_when_the_minority_line_is_a_loss_share():
    profile = _hist_profile({2024: 100.0, 2025: 130.0}, eps=0.6)
    for items in profile["financials"]["annual"].values():
        items.update({"total_assets": 500.0, "total_liabilities": 300.0, "total_equity": 200.0, "minority_interest": -20.0})
    profile["financials"]["annual"]["2025-12-31"].update({"profit_after_tax": 13.0, "eps": 0.6})
    seeded = fm.seed_from_profile(profile, None, [])
    assert seeded["inputs"]["bridge"]["shares_basic"] == round((13.0 + 20.0) / 0.6)
