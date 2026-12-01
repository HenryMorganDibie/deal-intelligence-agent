"""The Excel workbook recalculated by LibreOffice must agree with the engine, across realistic cases: six real JSE
companies seeded from their published statements (with a peer set and precedents), and constructed cases that
exercise loss carryforwards, a revolver, each terminal method, a ten-year horizon, an LBO and a bank."""
import csv
import json
import shutil
import subprocess
from datetime import date
from pathlib import Path

import pytest

from src.engines import financial_model as fm
from src.engines import model_workbook as mw
from src.engines import peer_beta as pb

pytestmark = pytest.mark.skipif(not shutil.which("soffice"), reason="LibreOffice is needed to recalculate the workbook")

FIX = Path(__file__).parent / "fixtures" / "real_financials"
REAL = json.loads((FIX / "jse_statements.json").read_text())["companies"]
WEEKLY = json.loads((FIX / "jse_weekly_returns.json").read_text())
COE = {"country": "ZA", "risk_free_usd": 0.042, "mature_equity_premium": 0.046, "country_premium": 0.03,
       "local_inflation": 0.045, "us_inflation": 0.025}


def real_peers() -> list[dict]:
    """Peers with their real measured betas and real latest statements. Market cap is not in the fixtures, so it is
    set at twice book equity: a test assumption that only has to be the same on both sides."""
    market = {w: float(x) for w, x in WEEKLY["market"].items()}
    out = []
    for sym, ticker in (("SHP", "SHP.JO"), ("TBS", "TBS.JO"), ("VOD", "VOD.JO")):
        latest = REAL[ticker]["annual"][max(REAL[ticker]["annual"])]
        beta = pb.dimson_beta({w: float(x) for w, x in WEEKLY["peers"][sym].items()}, market)
        out.append({"name": REAL[ticker]["name"] or ticker, "exchange": "jse", "symbol": sym,
                    "levered_beta": beta["beta"], "mcap": 2 * latest["total_equity"], "debt": latest["total_debt"],
                    "cash": latest["cash"], "ebitda": latest["ebitda"], "revenue": latest["revenue"],
                    "tax_rate": latest["income_tax"] / latest["profit_before_tax"]})
    for p in out:
        p["ev"] = p["mcap"] + p["debt"] - p["cash"]
        p["ev_ebitda"] = p["ev"] / p["ebitda"]
    return out


PRECEDENTS = [
    {"target": "Stake case", "date": "2026-03-01", "country": "ZA", "value_usd": 120e6, "stake_pct": 40,
     "implied_value_usd": 300e6, "basis": "price over the 40% stake bought"},
    {"target": "Valued case", "date": "2025-08-01", "country": "KE", "implied_value_usd": 900e6, "basis": "reported valuation"},
]


def seeded_real(ticker: str) -> dict:
    c = REAL[ticker]
    profile = {"name": c["name"] or ticker, "country": "ZA", "identity": {"sector": "Retail"},
               "market": {"price": 100.0, "shares_outstanding": 500_000_000},
               "financials": {"source": c["source"], "currency": "ZAR", "annual": c["annual"],
                              "period": {"end": max(c["annual"])}}}
    raw = fm.seed_from_profile(profile, COE, [], today=date(2026, 12, 1), capital_peers=real_peers(),
                               precedent_deals=PRECEDENTS, usd_rate=18.0)["inputs"]
    raw["monte_carlo"] = {"runs": 100}
    return raw


def constructed(**over) -> dict:
    raw = {
        "company": "Case Co", "currency": "NGN", "years": 5, "valuation_date": "2026-06-30", "base_period_end": "2025-12-31",
        "historicals": [
            {"year": 2023, "revenue": 800, "cogs": 500, "opex": 180, "da": 25, "interest_expense": 30, "tax": 20,
             "net_income": 45, "cash": 60, "receivables": 90, "inventory": 70, "ppe": 350, "payables": 70, "debt": 280,
             "equity": 220, "capex": 40},
            {"year": 2024, "revenue": 900, "cogs": 560, "opex": 190, "da": 28, "interest_expense": 32, "tax": 27,
             "net_income": 63, "cash": 80, "receivables": 100, "inventory": 75, "ppe": 380, "payables": 80, "debt": 300,
             "equity": 255, "capex": 45},
            {"year": 2025, "revenue": 1000, "cogs": 600, "opex": 200, "da": 30, "interest_expense": 35, "tax": 40,
             "net_income": 95, "cash": 100, "receivables": 120, "inventory": 80, "ppe": 400, "payables": 90, "debt": 300,
             "equity": 310, "capex": 50}],
        "drivers": {"revenue_growth": [0.15, 0.13, 0.11, 0.09, 0.07], "gross_margin": 0.4, "opex_pct": 0.2,
                    "da_pct": 0.03, "capex_pct": 0.04, "dso": 44, "dio": 48, "dpo": 55, "tax_rate": 0.3,
                    "interest_rate_debt": 0.18, "payout_ratio": 0.3, "debt_repayment": 50, "min_cash_pct": 0.05},
        "capital": {"basis": "local", "risk_free": 0.042, "erp": 0.046, "crp": 0.06, "unlevered_beta": 0.8,
                    "target_debt_weight": 0.25, "marginal_tax": 0.3, "country_default_spread": 0.04,
                    "local_inflation": 0.2, "us_inflation": 0.025},
        "terminal": {"method": "gordon", "growth": 0.08, "ronic": 0.25, "exit_multiple": 6},
        "bridge": {"shares_basic": 100, "price": 9},
        "monte_carlo": {"runs": 100},
    }
    for k, v in over.items():
        raw[k] = {**raw[k], **v} if isinstance(v, dict) and isinstance(raw.get(k), dict) else v
    return raw


CASES = {
    **{t: (lambda t=t: seeded_real(t)) for t in sorted(REAL)},
    "loss-making with tax losses and a revolver": lambda: constructed(
        drivers={"gross_margin": 0.18, "opex_pct": 0.22, "min_cash_pct": 0.1, "nol_opening": 400},
        terminal={"method": "exit_multiple", "exit_multiple": 5}),
    "value driver over ten years": lambda: constructed(
        years=10, drivers={"revenue_growth": [0.2, 0.18, 0.16, 0.14, 0.12, 0.1, 0.09, 0.08, 0.08, 0.08]},
        terminal={"method": "value_driver", "growth": 0.08, "ronic": 0.22}),
    "LBO with options and leases": lambda: constructed(
        lbo={"entry_multiple": 6, "exit_multiple": 6.5, "leverage": 3, "interest_rate": 0.2, "hold_years": 5},
        bridge={"shares_basic": 100, "price": 9, "leases": 40, "options": [{"count": 5, "strike": 3}]}),
    "bank": lambda: constructed(bank={"book_equity": 300, "roe": 0.2, "payout": 0.4, "growth": 0.08}),
    "debt tranches and leases": lambda: constructed(
        debt_schedule={"tranches": [{"name": "Bond", "amount": 200, "rate": 0.14, "maturity_years": 3, "amortisation": "bullet"},
                                    {"name": "Term loan", "amount": 100, "rate": 0.18, "maturity_years": 4, "amortisation": "straight"}]},
        leases={"balance": 60, "rate": 0.12, "years": 4}),
    **{f"Nairobi: {co}": (lambda co=co: nairobi(co)) for co in ("East_African_Breweries", "Safaricom")},
}


def nairobi(co: str) -> dict:
    """A Kenyan company seeded from its NSE filings (text fixtures), with history, interim and schedules."""
    from tests.test_nse_statements import history_for
    h = history_for(co)
    profile = {"name": co, "country": "KE", "identity": {"sector": "x"}, "market": {"price": 30.0, "shares_outstanding": 2e9},
               "financials": {"source": "NSE Kenya filings", "currency": "KES", "annual": h["annual"], "interim": h["interim"],
                              "period": {"end": max(h["annual"]), "months": 12}}}
    coe = {**COE, "country": "KE", "country_premium": 0.06, "local_inflation": 0.05}
    raw = fm.seed_from_profile(profile, coe, [], today=date(2026, 12, 1))["inputs"]
    raw["monte_carlo"] = {"runs": 100}
    return raw


def recalc(raw: dict, tmp: Path) -> dict[str, list[list[str]]]:
    path = tmp / "m.xlsx"
    path.write_bytes(mw.build_workbook(raw))
    subprocess.run(["soffice", "--headless", "--convert-to",
                    "csv:Text - txt - csv (StarCalc):44,34,UTF8,1,,0,false,true,false,false,false,-1",
                    str(path), "--outdir", str(tmp)], capture_output=True, timeout=180)
    sheets = {}
    for f in tmp.glob("m-*.csv"):
        sheets[f.stem[2:]] = list(csv.reader(f.read_text().splitlines()))
    if not sheets:
        pytest.skip("LibreOffice did not export the sheets")
    return sheets


def row(sheet: list[list[str]], label: str) -> list[str]:
    return next(r for r in sheet if r and r[0] == label)


def num(v: str) -> float:
    """A recalculated cell: percent-formatted cells come out with a % sign."""
    v = v.strip()
    return float(v[:-1]) / 100 if v.endswith("%") else float(v)


@pytest.mark.parametrize("case", list(CASES))
def test_workbook_recalculates_to_the_engine(case, tmp_path):
    raw = CASES[case]()
    out = fm.build(raw)
    sheets = recalc(raw, tmp_path)

    val = sheets["Valuation"]
    if out["bridge"]["per_share"] is None:                     # claims exceed EV: both withhold the figure
        assert row(val, "Value per share")[1].startswith("n/a")
    else:
        assert num(row(val, "Value per share")[1]) == pytest.approx(out["bridge"]["per_share"], rel=1e-9)
    for label, key in (("Enterprise value: exit multiple", "exit_multiple"), ("Enterprise value: value driver", "value_driver")):
        if out["dcf"]["enterprise_values"].get(key) is not None:
            assert num(row(val, label)[1]) == pytest.approx(out["dcf"]["enterprise_values"][key], rel=1e-9)
    model = sheets["Model"]
    check = next(r for r in model if r and r[0].startswith("Check:"))
    scale = max(abs(y["total_assets"]) for y in out["projection"]["years"])
    assert all(abs(num(v)) <= 1e-9 * scale for v in check[1:] if v)

    hist = sheets["Historicals"]
    review = out["historical_review"]
    inc = row(hist, "Income statement gap, % of revenue")
    bal = row(hist, "Balance sheet gap, % of assets")
    for j, y in enumerate(review["years"]):
        if y.get("income_gap_pct") is not None:
            assert num(inc[1 + j]) == pytest.approx(y["income_gap_pct"], abs=1e-12)
        if y.get("balance_gap_pct") is not None:
            assert num(bal[1 + j]) == pytest.approx(y["balance_gap_pct"], abs=1e-12)

    if out["peer_capital"]:
        peers = sheets["Peers"]
        pc = out["peer_capital"]
        assert num(row(peers, "Median unlevered beta")[1]) == pytest.approx(pc["median_unlevered_beta"], rel=1e-9)
        assert num(row(peers, "Unlevered beta, 25th percentile")[1]) == pytest.approx(pc["q1_unlevered_beta"], rel=1e-9)
        assert num(row(peers, "Median debt / capital")[1]) == pytest.approx(pc["median_debt_weight"], rel=1e-9)
        assert num(row(peers, "Median EV/EBITDA")[1]) == pytest.approx(
            sorted(p["ev_ebitda"] for p in raw["capital_peers"])[1], rel=1e-9)
    if out["precedent_benchmark"]:
        prec = sheets["Precedents"]
        assert num(row(prec, "Median value of 100% ($)")[6]) == pytest.approx(out["precedent_benchmark"]["median_implied_usd"], rel=1e-9)
    if out["debt_schedule"]:
        rep = row(sheets["Debt and leases"], "Total repayments")
        for i, x in enumerate(out["debt_schedule"]["repayment"]):
            assert num(rep[5 + i]) == pytest.approx(x, rel=1e-9, abs=1e-6)
    if out["leases"]:
        principal = row(sheets["Debt and leases"], "Lease: principal")
        for i, r in enumerate(out["leases"]["rows"]):
            assert num(principal[5 + i]) == pytest.approx(r["principal"], rel=1e-9)
    if out["validation"]:
        v = sheets["Validation"]
        for metric, s in out["validation"]["summary"].items():
            assert num(row(v, f"Mean absolute error: {metric}")[6]) == pytest.approx(s["mape"], rel=1e-9)
