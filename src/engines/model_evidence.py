"""
The evidence around a financial model: how complete and internally consistent the historical statements are, where
each operating assumption comes from and how it compares with the company's own record, what a peer set says about
beta and capital structure, how the model's value compares with precedent transactions, and how well the forecasting
method would have predicted the company's own recent years (a walk-forward backtest).

None of this changes the valuation. It tells the reader how far to trust it, and every figure says where it came from.
"""
from __future__ import annotations

import math
from typing import Any, Optional

# The lines a full set of statements gives; completeness is measured against these.
CORE_LINES = ("revenue", "cogs", "opex", "da", "interest_expense", "tax", "net_income", "cash", "receivables",
              "inventory", "ppe", "payables", "debt", "equity", "capex")
LINE_LABELS = {"revenue": "Revenue", "cogs": "Cost of sales", "opex": "Operating costs", "da": "Depreciation and amortisation",
               "interest_expense": "Interest expense", "tax": "Tax", "net_income": "Net income", "cash": "Cash",
               "receivables": "Receivables", "inventory": "Inventory", "ppe": "PP&E", "payables": "Payables",
               "debt": "Debt", "equity": "Equity", "capex": "Capex"}
INCOME_TOLERANCE = 0.02          # unexplained income-statement items, as a share of revenue
BALANCE_TOLERANCE = 0.005        # balance-sheet gap, as a share of total assets
COMPLETE_ENOUGH = 0.8


def _q(values: list[float], q: float) -> Optional[float]:
    v = sorted(x for x in values if x is not None and math.isfinite(x))
    if not v:
        return None
    pos = (len(v) - 1) * q
    lo = math.floor(pos)
    hi = min(lo + 1, len(v) - 1)
    return v[lo] + (v[hi] - v[lo]) * (pos - lo)


def _has(provided: dict, year: int, *keys: str) -> bool:
    got = provided.get(year) or ()
    return all(k in got for k in keys)


# ── 1. Historical statements: completeness and reconciliation ────────────────

def review_historicals(hist: list[dict], provided: dict[int, list[str]], reported: Optional[dict] = None) -> dict:
    """Per year: which core lines were given, whether the income statement ties to the reported net income, whether
    the balance sheet balances, and how much of the change in cash the reported flows explain."""
    years, issues = [], []
    given_total = 0
    prev: Optional[dict] = None
    for h in hist:
        y = h["year"]
        got = set(provided.get(y) or ())
        missing = [k for k in CORE_LINES if k not in got]
        given_total += len(CORE_LINES) - len(missing)
        row: dict[str, Any] = {"year": y, "provided": len(CORE_LINES) - len(missing), "of": len(CORE_LINES),
                               "missing": [LINE_LABELS[k] for k in missing]}
        rev = h["revenue"]
        if _has(provided, y, "revenue", "net_income") and (got & {"cogs", "opex"}):
            computed = (rev - h["cogs"] - h["opex"] - h["da"] - h["interest_expense"] + h["interest_income"] - h["tax"])
            gap = h["net_income"] - computed
            row["income_computed"], row["income_gap"] = computed, gap
            row["income_gap_pct"] = gap / rev if rev else None
            if rev and abs(gap / rev) > INCOME_TOLERANCE:
                issues.append(f"{y}: net income differs from the lines given by {gap:,.0f} ({gap / rev:+.1%} of revenue); "
                              "other income, associates, minorities' share or exceptional items are not split out")
        residual = not ({"other_noncurrent_assets", "other_noncurrent_liabilities"} <= got)
        totals = (reported or {}).get(y)
        if totals:
            # The detail includes a residual line, so test the totals the statements reported instead.
            assets = totals["total_assets"]
            claims = totals["total_liabilities"] + totals["equity"] + totals.get("minority_interest", 0.0)
            row["total_assets"], row["balance_gap"], row["balance_basis"] = assets, assets - claims, "reported totals"
            row["balance_gap_pct"] = (assets - claims) / assets if assets else None
            if assets and abs((assets - claims) / assets) > BALANCE_TOLERANCE:
                issues.append(f"{y}: reported total assets exceed liabilities, equity and minorities by "
                              f"{assets - claims:,.0f} ({(assets - claims) / assets:+.1%} of assets)")
        elif not residual and "equity" in got and (got & {"cash", "receivables", "inventory", "ppe"}):
            assets = (h["cash"] + h["receivables"] + h["inventory"] + h["other_current_assets"] + h["ppe"]
                      + h["other_noncurrent_assets"])
            claims = (h["payables"] + h["other_current_liabilities"] + h["debt"] + h["revolver"]
                      + h["other_noncurrent_liabilities"] + h["equity"])
            row["total_assets"], row["balance_gap"], row["balance_basis"] = assets, assets - claims, "lines given"
            row["balance_gap_pct"] = (assets - claims) / assets if assets else None
            if assets and abs((assets - claims) / assets) > BALANCE_TOLERANCE:
                issues.append(f"{y}: assets exceed liabilities and equity by {assets - claims:,.0f} "
                              f"({(assets - claims) / assets:+.1%} of assets)")
        if prev is not None and _has(provided, y, "cash", "net_income") and _has(provided, prev["year"], "cash"):
            nwc = lambda r: r["receivables"] + r["inventory"] + r["other_current_assets"] - r["payables"] - r["other_current_liabilities"]  # noqa: E731
            expected = (h["net_income"] + h["da"] - h["capex"] - (nwc(h) - nwc(prev)) - h["dividends"]
                        + (h["debt"] + h["revolver"] - prev["debt"] - prev["revolver"]))
            actual = h["cash"] - prev["cash"]
            row["cash_change"], row["cash_explained"] = actual, expected
            row["cash_unexplained"] = actual - expected
            row["cash_unexplained_pct"] = (actual - expected) / rev if rev else None
        years.append(row)
        prev = h
    completeness = given_total / (len(CORE_LINES) * len(hist)) if hist else 0.0
    return {"years": years, "completeness": completeness, "issues": issues,
            "income_ties": all(abs(r.get("income_gap_pct") or 0) <= INCOME_TOLERANCE for r in years),
            "balance_ties": all(abs(r.get("balance_gap_pct") or 0) <= BALANCE_TOLERANCE for r in years),
            "income_tested": sum(1 for r in years if "income_gap" in r),
            "balance_tested": sum(1 for r in years if "balance_gap" in r),
            "note": "Income statement: revenue less cost of sales, operating costs, D&A, net interest and tax, against "
                    "the reported net income. Balance sheet: assets against liabilities plus equity. Cash: the change "
                    "in cash against net income plus D&A, less capex, working-capital investment and dividends, plus "
                    "net borrowing; the remainder is acquisitions, disposals, share issues, leases and FX."}


# ── 2. Operating assumptions against the company's record ────────────────────

# key, label, kind ("pct" or "days"), tolerance outside the historical range before it is flagged
REGISTER = (("revenue_growth", "Revenue growth", "pct", 0.05), ("gross_margin", "Gross margin", "pct", 0.02),
            ("opex_pct", "Operating costs (% of revenue)", "pct", 0.02), ("da_pct", "D&A (% of revenue)", "pct", 0.01),
            ("capex_pct", "Capex (% of revenue)", "pct", 0.02), ("dso", "Receivable days", "days", 10.0),
            ("dio", "Inventory days", "days", 10.0), ("dpo", "Payable days", "days", 10.0),
            ("tax_rate", "Tax rate", "pct", 0.05), ("payout_ratio", "Payout ratio", "pct", 0.10),
            ("interest_rate_debt", "Interest rate on debt", "pct", 0.03))


def historical_metrics(hist: list[dict], provided: dict) -> dict[str, list[tuple[int, float]]]:
    """Each driver as the company actually reported it, year by year, from the lines it gave."""
    out: dict[str, list[tuple[int, float]]] = {k: [] for k, *_ in REGISTER}
    prev = None
    for h in hist:
        y, rev = h["year"], h["revenue"]
        if rev > 0:
            if prev is not None and prev["revenue"] > 0 and _has(provided, prev["year"], "revenue"):
                out["revenue_growth"].append((y, rev / prev["revenue"] - 1))
            if _has(provided, y, "cogs"):
                out["gross_margin"].append((y, 1 - h["cogs"] / rev))
            if _has(provided, y, "opex"):
                out["opex_pct"].append((y, h["opex"] / rev))
            if _has(provided, y, "da"):
                out["da_pct"].append((y, h["da"] / rev))
            if _has(provided, y, "capex"):
                out["capex_pct"].append((y, h["capex"] / rev))
            if _has(provided, y, "receivables"):
                out["dso"].append((y, h["receivables"] / rev * 365))
            # Days on cost of sales; on revenue where no cost of sales is reported, as the projection does.
            cost = h["cogs"] if (_has(provided, y, "cogs") and h["cogs"] > 0) else rev
            if _has(provided, y, "inventory"):
                out["dio"].append((y, h["inventory"] / cost * 365))
            if _has(provided, y, "payables"):
                out["dpo"].append((y, h["payables"] / cost * 365))
        ebt = h["net_income"] + h["tax"]
        if _has(provided, y, "tax", "net_income") and ebt > 0:
            out["tax_rate"].append((y, h["tax"] / ebt))
        if _has(provided, y, "dividends", "net_income") and h["net_income"] > 0:
            out["payout_ratio"].append((y, h["dividends"] / h["net_income"]))
        if prev is not None and _has(provided, y, "interest_expense") and _has(provided, prev["year"], "debt") and prev["debt"] > 0:
            out["interest_rate_debt"].append((y, h["interest_expense"] / prev["debt"]))
        prev = h
    return out


def assumption_register(m: dict) -> dict:
    """Every driver: the forecast's first and last year, the company's own historical range, where the figure came
    from, and a flag where the forecast leaves the company's record."""
    hist_m = historical_metrics(m["historicals"], m["hist_provided"])
    sources = m.get("assumptions") or {}
    rows, outside, placeholders = [], [], []
    for key, label, kind, tol in REGISTER:
        series = m["drivers"].get(key) or []
        if not series:
            continue
        values = [v for _, v in hist_m.get(key, [])]
        lo, hi = (min(values), max(values)) if values else (None, None)
        src = sources.get(key) or {}
        basis = src.get("basis") or "Entered by the user"
        flag = None
        if values and (series[0] < lo - tol or series[0] > hi + tol):
            flag = "outside the company's historical range"
            outside.append(label)
        if basis.lower().startswith("placeholder"):
            placeholders.append(label)
        rows.append({"key": key, "label": label, "kind": kind, "first": series[0], "last": series[-1],
                     "hist_avg": sum(values) / len(values) if values else None, "hist_low": lo, "hist_high": hi,
                     "hist_years": [y for y, _ in hist_m.get(key, [])], "basis": basis, "source": src.get("source"),
                     "detail": src.get("detail"), "flag": flag})
    for key, label in (("unlevered_beta", "Unlevered beta"), ("target_debt_weight", "Target debt / capital"),
                       ("risk_free", "Risk-free rate"), ("erp", "Equity risk premium"), ("crp", "Country risk premium"),
                       ("terminal_growth", "Terminal growth"), ("exit_multiple", "Exit EV/EBITDA")):
        src = sources.get(key)
        if not src:
            continue
        value = (m["terminal"]["growth"] if key == "terminal_growth" else m["terminal"]["exit_multiple"]
                 if key == "exit_multiple" else m["capital"].get(key))
        basis = src.get("basis") or "Entered by the user"
        if basis.lower().startswith("placeholder"):
            placeholders.append(label)
        rows.append({"key": key, "label": label, "kind": "x" if key == "exit_multiple" else "beta" if key == "unlevered_beta" else "pct",
                     "first": value, "last": value, "hist_avg": None, "hist_low": None, "hist_high": None,
                     "hist_years": [], "basis": basis, "source": src.get("source"), "detail": src.get("detail"),
                     "flag": None})
    return {"rows": rows, "outside_range": outside, "placeholders": placeholders}


# ── 3. Beta and capital structure from peers ─────────────────────────────────

def peer_capital(peers: list[dict], default_tax: float) -> Optional[dict]:
    """Each peer's beta unlevered at its own debt-to-equity (Hamada), and the set's median, interquartile range and
    capital structure. Peers without a measured beta still inform the capital structure."""
    if not peers:
        return None
    rows = []
    for p in peers:
        mcap, debt, cash = p.get("mcap"), p.get("debt"), p.get("cash")
        de = debt / mcap if (mcap and mcap > 0 and debt is not None) else None
        t = p.get("tax_rate") if p.get("tax_rate") is not None else default_tax
        bl = p.get("levered_beta")
        bu = bl / (1 + (1 - t) * de) if (bl is not None and de is not None) else None
        rows.append({**p, "debt_to_equity": de, "debt_weight": (debt / (debt + mcap)) if de is not None else None,
                     "net_debt": (debt - (cash or 0.0)) if debt is not None else None, "unlevered_beta": bu,
                     "tax_used": t})
    bus = [r["unlevered_beta"] for r in rows if r["unlevered_beta"] is not None]
    dws = [r["debt_weight"] for r in rows if r["debt_weight"] is not None]
    return {"rows": rows, "betas": len(bus), "median_unlevered_beta": _q(bus, 0.5), "q1_unlevered_beta": _q(bus, 0.25),
            "q3_unlevered_beta": _q(bus, 0.75), "median_debt_weight": _q(dws, 0.5), "structures": len(dws),
            "note": "Levered betas are estimated on three years of weekly returns against the exchange (its official all-share index where stored, as for Nairobi; otherwise every stored share weighted by current market cap), "
                    "with one lag and one lead of the market (Dimson) because thinly traded shares react late, then "
                    "shrunk toward 1 (Blume). Each is unlevered at the peer's own debt to market capitalisation."}


# ── 4. Precedent transactions ────────────────────────────────────────────────

def precedent_benchmark(deals: list[dict], model_ev: Optional[float], usd_rate: Optional[float]) -> Optional[dict]:
    """Precedent deals in the sector, with the value each implies for 100% of the target, and where the model's
    enterprise value would rank among them (in dollars)."""
    if not deals:
        return None
    vals = [d["implied_value_usd"] for d in deals if d.get("implied_value_usd")]
    model_usd = model_ev / usd_rate if (model_ev and usd_rate) else (model_ev if model_ev and usd_rate == 1 else None)
    rank = None
    if vals and model_usd:
        rank = sum(1 for v in vals if v <= model_usd) / len(vals)
    with_multiple = [d for d in deals if d.get("ev_ebitda") or d.get("ev_sales")]
    return {"deals": deals, "valued": len(vals), "median_implied_usd": _q(vals, 0.5), "q1_implied_usd": _q(vals, 0.25),
            "q3_implied_usd": _q(vals, 0.75), "model_ev_usd": model_usd, "model_rank": rank,
            "with_multiples": len(with_multiple),
            "note": "Deals in the same sector from the Deal Intelligence record. The value for 100% of the target is "
                    "the price divided by the stake bought, where both were reported. Multiples appear only where "
                    "the source reported them; none are estimated."}


# ── 5. Backtest: would the method have predicted the company's own years? ────

def backtest(hist: list[dict], provided: dict) -> Optional[dict]:
    """Walk forward through the company's own years: estimate the drivers from the years before (growth at the
    compound rate, margins and rates at their averages, as a seeded model does), forecast the next year, and compare
    with what the company reported. A naive forecast (last year repeated) is the benchmark to beat."""
    usable = [h for h in hist if h["revenue"] > 0 and _has(provided, h["year"], "revenue")]
    if len(usable) < 3:
        return None

    def ebitda(h: dict) -> Optional[float]:
        return h["revenue"] - h["cogs"] - h["opex"] if (_has(provided, h["year"], "opex") or _has(provided, h["year"], "cogs")) else None
    rows = []
    for i in range(2, len(usable)):
        train, actual, last = usable[:i], usable[i], usable[i - 1]
        span = train[-1]["year"] - train[0]["year"]
        growth = (train[-1]["revenue"] / train[0]["revenue"]) ** (1 / span) - 1 if span > 0 else 0.0
        rev_f = last["revenue"] * (1 + growth)
        margins = [ebitda(h) / h["revenue"] for h in train if ebitda(h) is not None]
        ni_margins = [h["net_income"] / h["revenue"] for h in train if _has(provided, h["year"], "net_income")]
        forecasts = {"revenue": (rev_f, actual["revenue"], last["revenue"])}
        if margins and ebitda(actual) is not None and ebitda(last) is not None:
            forecasts["ebitda"] = (rev_f * sum(margins) / len(margins), ebitda(actual), ebitda(last))
        if ni_margins and _has(provided, actual["year"], "net_income") and _has(provided, last["year"], "net_income"):
            forecasts["net_income"] = (rev_f * sum(ni_margins) / len(ni_margins), actual["net_income"], last["net_income"])
        for metric, (f, a, naive) in forecasts.items():
            if a:
                rows.append({"year": actual["year"], "metric": metric, "forecast": f, "actual": a,
                             "error": f / a - 1, "naive_error": naive / a - 1})
    summary = {}
    for metric in ("revenue", "ebitda", "net_income"):
        errs = [abs(r["error"]) for r in rows if r["metric"] == metric]
        naive = [abs(r["naive_error"]) for r in rows if r["metric"] == metric]
        if errs:
            summary[metric] = {"mape": sum(errs) / len(errs), "naive_mape": sum(naive) / len(naive), "n": len(errs)}
    return {"rows": rows, "summary": summary,
            "method": "Each year from the third is forecast from the years before it: revenue at the compound growth "
                      "rate to date, EBITDA and net income at their average margins. The error is forecast over "
                      "actual, less one; the naive forecast repeats the year before."}
