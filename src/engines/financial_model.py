"""
Institutional financial model: a driver-based three-statement projection and the valuation built on it.

What it does, in the order the output is laid out:

  1. Three statements. Revenue, margins, working-capital days, capex, D&A, tax and financing drive an income statement,
     balance sheet and cash flow statement for 3 to 10 years. Interest is charged on opening balances, so the model has
     no circularity. Tax losses carry forward. A revolver draws when cash falls below the minimum balance and is repaid
     from surplus cash. The balance sheet balances by construction, and every year is checked.
  2. Free cash flow. FCFF (operating taxes on EBIT, with its own loss carryforward) and FCFE.
  3. Discount rate. CAPM cost of equity with a country risk premium scaled by the company's exposure (lambda), a beta
     relevered to the target capital structure (Hamada), and a cost of debt from a synthetic rating on interest cover,
     plus the country default spread. Rates built in dollars convert to the model currency through the inflation
     differential.
  4. DCF. A stub period to the first forecast year end, mid-year discounting, and three terminal values: perpetuity
     growth, the value-driver formula (growth earned at a return on new capital, RONIC) and an exit multiple. Each
     comes with its cross-check (implied exit multiple, implied perpetuity growth) and its share of enterprise value.
  5. Equity bridge. Cash, investments, debt, leases, minorities, preferred and pensions; diluted shares by the treasury
     stock method.
  6. Around the base case: sensitivity grids, probability-weighted scenarios, a Monte Carlo simulation, trading
     comparables and precedent transactions, an LBO returns case, and a football field of every method's range.
  7. Banks and insurers: an excess-return (residual income) model and a dividend discount model on book equity.

All amounts are in the model currency's units; shares are counts; rates are decimals (0.18 is 18%).
"""
from __future__ import annotations

import math
import random
from datetime import date
from typing import Any, Callable, Optional

MAX_YEARS = 10
MIN_YEARS = 3
MC_MAX_RUNS = 5000

# The four things the simulation shocks, in the order of the correlation matrix.
MC_VARS = ("growth", "margin", "wacc", "terminal")
# Correlations between the shocks. A few annual observations cannot estimate these, so they are stated judgements and
# every one can be edited: growth and margin move together (operating leverage); a downturn in growth and margin comes
# with a higher country risk and discount rate; a higher discount rate and higher terminal growth share an inflation
# driver; terminal growth leans on near-term growth.
DEFAULT_CORRELATION = {"growth_margin": 0.4, "growth_wacc": -0.3, "margin_wacc": -0.2,
                       "growth_terminal": 0.3, "margin_terminal": 0.1, "wacc_terminal": 0.4}
# Bear and bull sit at the 10th and 90th percentiles of the same spreads the simulation uses, weighted 30/40/30
# (Swanson's rule, the standard three-point approximation of a normal distribution).
SWANSON_Z = 1.2816
SWANSON_WEIGHTS = (0.3, 0.4, 0.3)


def correlation_matrix(corr: dict) -> list[list[float]]:
    """The 4x4 matrix in MC_VARS order from the pairwise values."""
    n = len(MC_VARS)
    mat = [[1.0 if i == j else 0.0 for j in range(n)] for i in range(n)]
    for a in range(n):
        for b in range(a + 1, n):
            v = float(corr.get(f"{MC_VARS[a]}_{MC_VARS[b]}", 0.0))
            mat[a][b] = mat[b][a] = v
    return mat


def cholesky(mat: list[list[float]]) -> list[list[float]]:
    """Lower triangular L with L x L-transpose equal to mat; ModelError when mat is not a valid correlation matrix."""
    n = len(mat)
    low = [[0.0] * n for _ in range(n)]
    for i in range(n):
        for j in range(i + 1):
            acc = mat[i][j] - sum(low[i][k] * low[j][k] for k in range(j))
            if i == j:
                if acc <= 1e-9:
                    raise ModelError("The simulation correlations are not consistent with each other (they do not form "
                                     "a valid correlation matrix). Reduce the largest ones.")
                low[i][j] = math.sqrt(acc)
            else:
                low[i][j] = acc / low[j][j]
    return low


def swanson_scenarios(mc: dict) -> list[dict]:
    """Bear, base and bull set from the simulation's own spreads: the 10th and 90th percentiles, weighted 30/40/30."""
    z = SWANSON_Z
    r = lambda x: round(x, 4)   # noqa: E731
    return [
        {"name": "Bear", "probability": SWANSON_WEIGHTS[0], "growth_shift": r(-z * mc["growth_sd"]),
         "margin_shift": r(-z * mc["margin_sd"]), "wacc_shift": r(z * mc["wacc_sd"])},
        {"name": "Base", "probability": SWANSON_WEIGHTS[1], "growth_shift": 0, "margin_shift": 0, "wacc_shift": 0},
        {"name": "Bull", "probability": SWANSON_WEIGHTS[2], "growth_shift": r(z * mc["growth_sd"]),
         "margin_shift": r(z * mc["margin_sd"]), "wacc_shift": r(-z * mc["wacc_sd"])},
    ]

# Synthetic rating from interest cover (EBIT / interest), with the default spread over the risk-free rate. Damodaran's
# table for large non-financial firms (approximate, January 2026); used only when no pre-tax cost of debt is given.
SYNTHETIC_RATINGS: tuple[tuple[float, str, float], ...] = (
    (8.5, "AAA", 0.0059), (6.5, "AA", 0.0070), (5.5, "A+", 0.0092), (4.25, "A", 0.0107), (3.0, "A-", 0.0121),
    (2.5, "BBB", 0.0147), (2.25, "BB+", 0.0174), (2.0, "BB", 0.0221), (1.75, "B+", 0.0314), (1.5, "B", 0.0361),
    (1.25, "B-", 0.0431), (0.8, "CCC", 0.0820), (0.65, "CC", 0.0864), (0.2, "C", 0.1134), (-math.inf, "D", 0.1512),
)

# Unlevered betas by industry (approximate global averages after cash correction). A starting point the user replaces
# with a peer set when one exists.
SECTOR_UNLEVERED_BETA: tuple[tuple[str, float], ...] = (
    (r"telecom", 0.75), (r"software|internet|technology|fintech", 1.15), (r"bank|financial", 0.55),
    (r"insur", 0.65), (r"oil|gas|energy|petroleum", 0.90), (r"utilit|power|electric", 0.55),
    (r"cement|building|construction material", 0.85), (r"food|beverage|brewer|consumer staple|tobacco", 0.65),
    (r"retail|consumer", 0.85), (r"health|pharma|hospital", 0.85), (r"mining|metal|gold", 0.95),
    (r"chemical|industrial|manufactur", 0.90), (r"transport|logistic|shipping|airline|aviation", 0.85),
    (r"real estate|property|reit", 0.60), (r"agri|farm|plantation", 0.70), (r"media|entertainment", 0.90),
)
DEFAULT_UNLEVERED_BETA = 0.85

# Statutory corporate income tax rates, used as the marginal rate when the user gives none.
STATUTORY_TAX = {"NG": 0.30, "KE": 0.30, "ZA": 0.27, "EG": 0.225, "GH": 0.25, "MA": 0.31, "CI": 0.25, "SN": 0.30,
                 "TZ": 0.30, "UG": 0.30, "RW": 0.28, "ZM": 0.30, "BW": 0.22, "MU": 0.15, "TN": 0.15, "NA": 0.30,
                 "ET": 0.30, "ZW": 0.2475, "MW": 0.30, "US": 0.21, "GB": 0.25}

DRIVER_KEYS = ("revenue_growth", "gross_margin", "opex_pct", "da_pct", "capex_pct", "dso", "dio", "dpo",
               "other_ca_pct", "other_cl_pct", "tax_rate", "interest_rate_debt", "interest_rate_cash", "payout_ratio",
               "debt_repayment", "new_debt", "min_cash_pct", "revolver_rate")
HIST_KEYS = ("revenue", "cogs", "opex", "da", "interest_expense", "interest_income", "tax", "net_income", "cash",
             "receivables", "inventory", "other_current_assets", "ppe", "other_noncurrent_assets", "payables",
             "other_current_liabilities", "debt", "revolver", "other_noncurrent_liabilities", "equity", "capex",
             "dividends")


# Descriptive fields a comparable or precedent row may carry, shown beside its multiples.
_ROW_TEXT = ("date", "buyer", "seller", "country", "source", "url", "record", "exchange", "symbol", "period", "basis")
_ROW_NUMBERS = ("stake_pct", "value_usd", "implied_value_usd", "mcap", "ev", "ebitda", "revenue", "net_debt")


class ModelError(ValueError):
    """An input the model cannot use; the message says which and why."""


# ── Helpers ───────────────────────────────────────────────────────────────────

def fade(start: float, end: float, years: int) -> list[float]:
    """A straight line from the first year's value to the last year's."""
    if years == 1:
        return [start]
    return [start + (end - start) * i / (years - 1) for i in range(years)]


def _num(v: Any, name: str, lo: float = -math.inf, hi: float = math.inf, default: Optional[float] = None) -> float:
    if v is None or v == "":
        if default is None:
            raise ModelError(f"{name} is required")
        return default
    try:
        x = float(v)
    except (TypeError, ValueError):
        raise ModelError(f"{name} must be a number") from None
    if not math.isfinite(x) or x < lo or x > hi:
        raise ModelError(f"{name} must be between {lo:g} and {hi:g}")
    return x


def _series(v: Any, n: int, name: str, lo: float, hi: float, default: Optional[float] = None) -> list[float]:
    """A scalar, or a list of up to n values (the last carries forward)."""
    if v is None or v == "" or v == []:
        if default is None:
            raise ModelError(f"{name} is required")
        return [default] * n
    vals = v if isinstance(v, (list, tuple)) else [v]
    out = [_num(x, f"{name} (year {i + 1})", lo, hi) for i, x in enumerate(vals[:n])]
    return out + [out[-1]] * (n - len(out))


def _pct(values: list[float], q: float) -> float:
    s = sorted(values)
    if not s:
        return math.nan
    k = (len(s) - 1) * q
    lo, hi = math.floor(k), math.ceil(k)
    return s[lo] + (s[hi] - s[lo]) * (k - lo)


def _median(values: list[float]) -> float:
    return _pct(values, 0.5)


def unlevered_beta_for(sector: Optional[str]) -> tuple[float, str]:
    import re
    text = (sector or "").lower()
    for pattern, beta in SECTOR_UNLEVERED_BETA:
        if re.search(pattern, text):
            return beta, f"Industry average for '{sector}'"
    return DEFAULT_UNLEVERED_BETA, "Market-wide default (no industry match)"


def synthetic_rating(coverage: Optional[float]) -> tuple[str, float]:
    if coverage is None or not math.isfinite(coverage):
        return SYNTHETIC_RATINGS[0][1], SYNTHETIC_RATINGS[0][2]
    for floor, rating, spread in SYNTHETIC_RATINGS:
        if coverage >= floor:
            return rating, spread
    return SYNTHETIC_RATINGS[-1][1], SYNTHETIC_RATINGS[-1][2]


def to_local(rate_usd: float, local_inflation: Optional[float], us_inflation: Optional[float]) -> float:
    """A dollar rate in a local currency: (1 + r) x (1 + local inflation) / (1 + US inflation) - 1."""
    if local_inflation is None or us_inflation is None:
        return rate_usd
    return (1 + rate_usd) * (1 + local_inflation) / (1 + us_inflation) - 1


def irr(cash_flows: list[float]) -> Optional[float]:
    """Internal rate of return by bisection; None when the flows do not change sign."""
    if not cash_flows or all(c >= 0 for c in cash_flows) or all(c <= 0 for c in cash_flows):
        return None
    npv = lambda r: sum(c / (1 + r) ** t for t, c in enumerate(cash_flows))   # noqa: E731
    lo, hi = -0.99, 10.0
    f_lo, f_hi = npv(lo), npv(hi)
    if f_lo * f_hi > 0:
        return None
    for _ in range(200):
        mid = (lo + hi) / 2
        f_mid = npv(mid)
        if abs(f_mid) < 1e-9:
            break
        if f_lo * f_mid < 0:
            hi = mid
        else:
            lo, f_lo = mid, f_mid
    return (lo + hi) / 2


# ── Inputs ────────────────────────────────────────────────────────────────────

def reported_totals(raw: dict) -> dict[int, dict]:
    """Totals the statements reported (assets, liabilities, equity, minorities), by year, for the balance-sheet test
    when the detailed lines include a residual."""
    out = {}
    for y, t in (raw.get("historicals_reported") or {}).items() if isinstance(raw.get("historicals_reported"), dict) else ():
        if str(y).isdigit() and isinstance(t, dict):
            vals = {k: float(t[k]) for k in ("total_assets", "total_liabilities", "equity", "minority_interest")
                    if isinstance(t.get(k), (int, float)) and math.isfinite(t[k])}
            if {"total_assets", "total_liabilities", "equity"} <= set(vals):
                out[int(y)] = vals
    return out


def normalise(raw: dict) -> dict:
    """Validated inputs with defaults filled. Raises ModelError on anything unusable."""
    if not isinstance(raw, dict):
        raise ModelError("inputs must be an object")
    years = int(_num(raw.get("years"), "years", MIN_YEARS, MAX_YEARS, 5))
    hist = [h for h in (raw.get("historicals") or []) if isinstance(h, dict)]
    if not hist:
        raise ModelError("at least one historical year (the base year) is required")
    hist = sorted(hist, key=lambda h: int(_num(h.get("year"), "historical year", 1900, 2100, 0)))
    clean_hist, provided = [], {}
    for h in hist[-6:]:
        row: dict = {"year": int(_num(h.get("year"), "historical year", 1900, 2100))}
        guessed = set((raw.get("historicals_estimated") or {}).get(str(row["year"])) or ())
        provided[row["year"]] = sorted(k for k in HIST_KEYS if h.get(k) not in (None, "") and k not in guessed)
        for k in HIST_KEYS:
            row[k] = _num(h.get(k), f"{k} ({row['year']})", -1e16, 1e16, 0.0)
        for k in ("cogs", "opex", "da", "interest_expense", "capex", "dividends"):
            row[k] = abs(row[k])            # costs are entered either sign; the model treats them as positive
        clean_hist.append(row)
    base = clean_hist[-1]
    if base["revenue"] <= 0:
        raise ModelError("base-year revenue must be positive")

    d = raw.get("drivers") or {}
    drivers = {
        "revenue_growth": _series(d.get("revenue_growth"), years, "revenue growth", -0.9, 3.0),
        "gross_margin": _series(d.get("gross_margin"), years, "gross margin", -1.0, 1.0),
        "opex_pct": _series(d.get("opex_pct"), years, "operating costs (% of revenue)", 0.0, 2.0),
        "da_pct": _series(d.get("da_pct"), years, "D&A (% of revenue)", 0.0, 1.0),
        "capex_pct": _series(d.get("capex_pct"), years, "capex (% of revenue)", 0.0, 2.0),
        "dso": _series(d.get("dso"), years, "receivable days", 0, 730, 45.0),
        "dio": _series(d.get("dio"), years, "inventory days", 0, 730, 45.0),
        "dpo": _series(d.get("dpo"), years, "payable days", 0, 730, 60.0),
        "other_ca_pct": _series(d.get("other_ca_pct"), years, "other current assets (% of revenue)", 0, 2.0, 0.0),
        "other_cl_pct": _series(d.get("other_cl_pct"), years, "other current liabilities (% of revenue)", 0, 2.0, 0.0),
        "tax_rate": _series(d.get("tax_rate"), years, "tax rate", 0.0, 0.6),
        "interest_rate_debt": _series(d.get("interest_rate_debt"), years, "interest rate on debt", 0.0, 1.0),
        "interest_rate_cash": _series(d.get("interest_rate_cash"), years, "interest rate on cash", 0.0, 1.0, 0.0),
        "payout_ratio": _series(d.get("payout_ratio"), years, "payout ratio", 0.0, 1.0, 0.0),
        "debt_repayment": _series(d.get("debt_repayment"), years, "debt repayment", 0, 1e16, 0.0),
        "new_debt": _series(d.get("new_debt"), years, "new borrowing", 0, 1e16, 0.0),
        "min_cash_pct": _series(d.get("min_cash_pct"), years, "minimum cash (% of revenue)", 0, 1.0, 0.0),
        "revolver_rate": _series(d.get("revolver_rate"), years, "revolver rate", 0, 1.0, 0.0),
    }
    if drivers["revolver_rate"] == [0.0] * years:
        drivers["revolver_rate"] = list(drivers["interest_rate_debt"])
    nol_opening = _num(d.get("nol_opening"), "tax losses brought forward", 0, 1e16, 0.0)

    c = raw.get("capital") or {}
    basis = c.get("basis") or "usd"
    if basis not in ("usd", "local"):
        raise ModelError("capital.basis must be 'usd' or 'local'")
    capital = {
        "basis": basis,
        "risk_free": _num(c.get("risk_free"), "risk-free rate", 0, 0.5),
        "erp": _num(c.get("erp"), "equity risk premium", 0, 0.25),
        "crp": _num(c.get("crp"), "country risk premium", 0, 0.4, 0.0),
        "lambda": _num(c.get("lambda"), "country risk exposure (lambda)", 0, 3, 1.0),
        "unlevered_beta": _num(c.get("unlevered_beta"), "unlevered beta", 0.05, 4, DEFAULT_UNLEVERED_BETA),
        "levered_beta": (_num(c.get("levered_beta"), "levered beta", 0.05, 6) if c.get("levered_beta") not in (None, "") else None),
        "size_premium": _num(c.get("size_premium"), "size premium", 0, 0.2, 0.0),
        "target_debt_weight": _num(c.get("target_debt_weight"), "target debt / capital", 0, 0.9, 0.0),
        "marginal_tax": _num(c.get("marginal_tax"), "marginal tax rate", 0, 0.6),
        "pretax_cost_of_debt": (_num(c.get("pretax_cost_of_debt"), "pre-tax cost of debt", 0, 1.0)
                                if c.get("pretax_cost_of_debt") not in (None, "") else None),
        "country_default_spread": _num(c.get("country_default_spread"), "country default spread", 0, 0.3, 0.0),
        "local_inflation": (_num(c.get("local_inflation"), "local inflation", -0.1, 2.0)
                            if c.get("local_inflation") not in (None, "") else None),
        "us_inflation": _num(c.get("us_inflation"), "US inflation", -0.05, 0.3, 0.025),
        "wacc_override": (_num(c.get("wacc_override"), "WACC override", 0.01, 1.0)
                          if c.get("wacc_override") not in (None, "") else None),
    }
    if basis == "local" and capital["local_inflation"] is None:
        raise ModelError("local inflation is required to convert dollar rates into the model currency")

    t = raw.get("terminal") or {}
    method = t.get("method") or "gordon"
    if method not in ("gordon", "value_driver", "exit_multiple"):
        raise ModelError("terminal.method must be gordon, value_driver or exit_multiple")
    terminal = {"method": method, "growth": _num(t.get("growth"), "terminal growth", -0.05, 0.3),
                "ronic": _num(t.get("ronic"), "return on new invested capital", 0.01, 2.0, 0.0) or None,
                "exit_multiple": _num(t.get("exit_multiple"), "exit EV/EBITDA", 0.5, 60, 6.0)}

    b = raw.get("bridge") or {}
    options = []
    for o in (b.get("options") or [])[:20]:
        if isinstance(o, dict):
            options.append({"count": _num(o.get("count"), "option count", 0, 1e14),
                            "strike": _num(o.get("strike"), "option strike", 0, 1e12)})
    bridge = {
        "cash": _num(b.get("cash"), "bridge cash", 0, 1e16, base["cash"]),
        "investments": _num(b.get("investments"), "non-operating investments", 0, 1e16, 0.0),
        "debt": _num(b.get("debt"), "bridge debt", 0, 1e16, base["debt"] + base["revolver"]),
        "leases": _num(b.get("leases"), "lease liabilities", 0, 1e16, 0.0),
        "minority_interest": _num(b.get("minority_interest"), "minority interest", 0, 1e16, 0.0),
        "preferred": _num(b.get("preferred"), "preferred equity", 0, 1e16, 0.0),
        "pensions": _num(b.get("pensions"), "pension deficit", 0, 1e16, 0.0),
        "shares_basic": _num(b.get("shares_basic"), "basic shares outstanding", 1, 1e14),
        "options": options,
        "price": _num(b.get("price"), "share price", 0, 1e12, 0.0) or None,
    }

    vdate_raw = raw.get("valuation_date") or date.today().isoformat()
    try:
        vdate = date.fromisoformat(str(vdate_raw)[:10])
    except ValueError:
        raise ModelError("valuation_date must be YYYY-MM-DD") from None
    pend_raw = raw.get("base_period_end") or f"{base['year']}-12-31"
    try:
        pend = date.fromisoformat(str(pend_raw)[:10])
    except ValueError:
        raise ModelError("base_period_end must be YYYY-MM-DD") from None

    mc_raw = raw.get("monte_carlo") or {}
    mc = {"runs": int(_num(mc_raw.get("runs"), "Monte Carlo runs", 0, MC_MAX_RUNS, 1000)),
          "seed": int(_num(mc_raw.get("seed"), "Monte Carlo seed", 0, 2**31, 7)),
          "growth_sd": _num(mc_raw.get("growth_sd"), "growth standard deviation", 0, 0.5, 0.03),
          "margin_sd": _num(mc_raw.get("margin_sd"), "margin standard deviation", 0, 0.5, 0.02),
          "wacc_sd": _num(mc_raw.get("wacc_sd"), "WACC standard deviation", 0, 0.2, 0.01),
          "terminal_sd": _num(mc_raw.get("terminal_sd"), "terminal growth standard deviation", 0, 0.1, 0.005)}
    cor_raw = mc_raw.get("correlation") if isinstance(mc_raw.get("correlation"), dict) else {}
    mc["correlation"] = {k: _num(cor_raw.get(k), f"correlation {k.replace('_', ' and ')}", -0.95, 0.95, d)
                         for k, d in DEFAULT_CORRELATION.items()}
    mc["independent"] = bool(mc_raw.get("independent"))
    cholesky(correlation_matrix(mc["correlation"]))          # refuses a set that cannot all hold at once

    scen = []
    for s in (raw.get("scenarios") or swanson_scenarios(mc))[:6]:
        if isinstance(s, dict):
            scen.append({"name": str(s.get("name") or "Scenario")[:30],
                         "probability": _num(s.get("probability"), "scenario probability", 0, 1, 0.0),
                         "growth_shift": _num(s.get("growth_shift"), "scenario growth shift", -0.5, 0.5, 0.0),
                         "margin_shift": _num(s.get("margin_shift"), "scenario margin shift", -0.5, 0.5, 0.0),
                         "wacc_shift": _num(s.get("wacc_shift"), "scenario WACC shift", -0.2, 0.2, 0.0)})

    def multiples(rows: Any, keys: tuple[str, ...]) -> list[dict]:
        out = []
        for r in (rows or [])[:40]:
            if not isinstance(r, dict):
                continue
            item = {"name": str(r.get("name") or "")[:80]}
            for k in keys:
                v = r.get(k)
                item[k] = _num(v, f"{k} for {item['name'] or 'peer'}", 0, 500) if v not in (None, "") else None
            for k in _ROW_TEXT:                  # where the figure came from, carried through for display
                if r.get(k) not in (None, ""):
                    item[k] = str(r[k])[:300]
            for k in _ROW_NUMBERS:
                if isinstance(r.get(k), (int, float)) and math.isfinite(r[k]):
                    item[k] = float(r[k])
            if any(item[k] for k in keys):
                out.append(item)
        return out

    def assumptions(v: Any) -> dict:
        out = {}
        for k, a in (v or {}).items() if isinstance(v, dict) else ():
            if isinstance(a, dict) and isinstance(k, str) and len(k) <= 40:
                out[k] = {f: str(a[f])[:300] for f in ("basis", "source", "detail") if a.get(f) not in (None, "")}
        return out

    def peers(v: Any) -> list[dict]:
        out = []
        for p in (v or [])[:30] if isinstance(v, list) else ():
            if not isinstance(p, dict):
                continue
            row = {k: str(p[k])[:120] for k in ("name", "exchange", "symbol", "source", "period", "beta_note") if p.get(k)}
            for k in ("levered_beta", "raw_beta", "beta_r2", "beta_weeks", "zero_weeks", "mcap", "debt", "cash",
                      "minority_interest", "tax_rate", "ebitda", "revenue", "ev", "ev_ebitda", "ev_sales", "pe", "pb"):
                if isinstance(p.get(k), (int, float)) and math.isfinite(p[k]):
                    row[k] = float(p[k])
            out.append(row)
        return out

    def precedent_deals(v: Any) -> list[dict]:
        out = []
        for d in (v or [])[:60] if isinstance(v, list) else ():
            if not isinstance(d, dict):
                continue
            row = {k: str(d[k])[:300] for k in _ROW_TEXT + ("target",) if d.get(k) not in (None, "")}
            for k in _ROW_NUMBERS + ("ev_ebitda", "ev_sales"):
                if isinstance(d.get(k), (int, float)) and math.isfinite(d[k]):
                    row[k] = float(d[k])
            out.append(row)
        return out

    lbo = None
    if isinstance(raw.get("lbo"), dict) and raw["lbo"].get("enabled", True):
        L = raw["lbo"]
        lbo = {"entry_multiple": _num(L.get("entry_multiple"), "LBO entry multiple", 0.5, 40),
               "exit_multiple": _num(L.get("exit_multiple"), "LBO exit multiple", 0.5, 40),
               "leverage": _num(L.get("leverage"), "LBO debt / EBITDA", 0, 10),
               "interest_rate": _num(L.get("interest_rate"), "LBO interest rate", 0, 1),
               "hold_years": int(_num(L.get("hold_years"), "LBO holding period", 1, years, min(5, years))),
               "fees_pct": _num(L.get("fees_pct"), "LBO transaction fees", 0, 0.2, 0.02),
               "sweep": _num(L.get("sweep"), "LBO cash sweep", 0, 1, 1.0)}

    from src.engines import debt_schedule as ds
    trs = ds.tranches((raw.get("debt_schedule") or {}).get("tranches") if isinstance(raw.get("debt_schedule"), dict) else None)
    sched = ds.debt_schedule(trs, years) if trs else None
    if sched:                                  # the tranches set the repayments and the interest rate
        drivers["debt_repayment"] = sched["repayment"]
        drivers["interest_rate_debt"] = sched["rate"]
    lease = ds.leases(raw.get("leases"), years)
    if lease and (raw.get("bridge") or {}).get("leases") in (None, ""):
        bridge["leases"] = lease["balance"]
    ltm_raw = raw.get("ltm") if isinstance(raw.get("ltm"), dict) else None
    ltm = None
    if ltm_raw and isinstance(ltm_raw.get("items"), dict):
        items = {k: float(v) for k, v in ltm_raw["items"].items()
                 if isinstance(v, (int, float)) and math.isfinite(v) and k in ds.LTM_FLOWS}
        if items.get("revenue"):
            ltm = {"period_end": str(ltm_raw.get("period_end") or "")[:10], "items": items,
                   "basis": str(ltm_raw.get("basis") or "")[:300], "source": str(ltm_raw.get("source") or "")[:500]}

    bank = None
    if isinstance(raw.get("bank"), dict) and raw["bank"].get("enabled", True):
        B = raw["bank"]
        bank = {"book_equity": _num(B.get("book_equity"), "book equity", 1, 1e16),
                "roe": _series(B.get("roe"), years, "return on equity", -0.5, 1.0),
                "payout": _series(B.get("payout"), years, "bank payout ratio", 0, 1.0),
                "cost_of_equity": (_num(B.get("cost_of_equity"), "bank cost of equity", 0.01, 1.0)
                                   if B.get("cost_of_equity") not in (None, "") else None),
                "growth": _num(B.get("growth"), "bank terminal growth", -0.05, 0.3, terminal["growth"])}

    return {"company": str(raw.get("company") or "")[:120], "currency": str(raw.get("currency") or "")[:3].upper(),
            "years": years, "historicals": clean_hist, "base": base, "drivers": drivers, "nol_opening": nol_opening,
            "capital": capital, "terminal": terminal, "bridge": bridge, "valuation_date": vdate,
            "base_period_end": pend, "mid_year": bool(raw.get("mid_year", True)), "scenarios": scen,
            "monte_carlo": mc, "comps": multiples(raw.get("comps"), ("ev_ebitda", "ev_sales", "pe", "pb")),
            "precedents": multiples(raw.get("precedents"), ("ev_ebitda", "ev_sales")), "lbo": lbo, "bank": bank,
            "sector": str(raw.get("sector") or "")[:80], "hist_provided": provided, "hist_reported": reported_totals(raw),
            "assumptions": assumptions(raw.get("assumptions")), "capital_peers": peers(raw.get("capital_peers")),
            "precedent_deals": precedent_deals(raw.get("precedent_deals")),
            "usd_rate": (_num(raw.get("usd_rate"), "local currency per dollar", 1e-6, 1e9)
                         if raw.get("usd_rate") not in (None, "") else None),
            "debt_schedule": sched, "leases": lease, "ltm": ltm}


# ── 1. Three statements ───────────────────────────────────────────────────────

def opening_balance_sheet(base: dict) -> dict:
    """The base year's balance sheet, with any gap between assets and liabilities plus equity booked to other
    non-current assets (or liabilities) so the projection starts balanced. The size of that gap is reported."""
    bs = {k: base[k] for k in ("cash", "receivables", "inventory", "other_current_assets", "ppe",
                               "other_noncurrent_assets", "payables", "other_current_liabilities", "debt", "revolver",
                               "other_noncurrent_liabilities", "equity")}
    assets = bs["cash"] + bs["receivables"] + bs["inventory"] + bs["other_current_assets"] + bs["ppe"] + bs["other_noncurrent_assets"]
    claims = (bs["payables"] + bs["other_current_liabilities"] + bs["debt"] + bs["revolver"]
              + bs["other_noncurrent_liabilities"] + bs["equity"])
    gap = claims - assets
    if gap >= 0:
        bs["other_noncurrent_assets"] += gap
    else:
        bs["other_noncurrent_liabilities"] += -gap
    bs["balancing_item"] = gap
    return bs


def project(m: dict, growth_shift: float = 0.0, margin_shift: float = 0.0) -> dict:
    """The three statements and free cash flows, year by year. Shifts move every year's revenue growth and gross
    margin by the same amount (used by scenarios, sensitivities and the simulation)."""
    d, n, base = m["drivers"], m["years"], m["base"]
    # A company that reports no cost of sales has its working-capital days measured on revenue, in every year and
    # every scenario (a per-year switch would jump when a scenario shifts the margin).
    days_on_revenue = base["cogs"] <= 0
    open_bs = opening_balance_sheet(base)
    prev = {**open_bs, "revenue": base["revenue"], "cogs": base["cogs"] or base["revenue"] * (1 - d["gross_margin"][0])}
    prev_nwc = (prev["receivables"] + prev["inventory"] + prev["other_current_assets"]
                - prev["payables"] - prev["other_current_liabilities"])
    nol, nol_u = m["nol_opening"], m["nol_opening"]
    t_marg = m["capital"]["marginal_tax"]
    years: list[dict] = []
    for i in range(n):
        y: dict = {"year": base["year"] + i + 1}
        g = d["revenue_growth"][i] + growth_shift
        gm = min(d["gross_margin"][i] + margin_shift, 1.0)
        y["revenue"] = prev["revenue"] * (1 + g)
        y["cogs"] = y["revenue"] * (1 - gm)
        y["gross_profit"] = y["revenue"] - y["cogs"]
        y["opex"] = y["revenue"] * d["opex_pct"][i]
        y["ebitda"] = y["gross_profit"] - y["opex"]
        y["da"] = y["revenue"] * d["da_pct"][i]
        y["ebit"] = y["ebitda"] - y["da"]
        y["interest_expense"] = d["interest_rate_debt"][i] * prev["debt"] + d["revolver_rate"][i] * prev["revolver"]
        y["interest_income"] = d["interest_rate_cash"][i] * prev["cash"]
        y["ebt"] = y["ebit"] - y["interest_expense"] + y["interest_income"]
        use = min(nol, y["ebt"]) if y["ebt"] > 0 else 0.0
        y["nol_used"] = use
        y["tax"] = max(y["ebt"] - use, 0.0) * d["tax_rate"][i]
        nol = nol - use + max(-y["ebt"], 0.0)
        y["nol_closing"] = nol
        y["net_income"] = y["ebt"] - y["tax"]

        y["receivables"] = y["revenue"] * d["dso"][i] / 365
        cost_base = y["revenue"] if days_on_revenue else y["cogs"]     # no cost of sales line: days on revenue
        y["inventory"] = cost_base * d["dio"][i] / 365
        y["payables"] = cost_base * d["dpo"][i] / 365
        y["other_current_assets"] = y["revenue"] * d["other_ca_pct"][i]
        y["other_current_liabilities"] = y["revenue"] * d["other_cl_pct"][i]
        nwc = (y["receivables"] + y["inventory"] + y["other_current_assets"] - y["payables"]
               - y["other_current_liabilities"])
        y["nwc"] = nwc
        y["change_nwc"] = nwc - prev_nwc
        y["capex"] = y["revenue"] * d["capex_pct"][i]
        y["ppe"] = prev["ppe"] + y["capex"] - y["da"]
        y["other_noncurrent_assets"] = prev["other_noncurrent_assets"]
        y["other_noncurrent_liabilities"] = prev["other_noncurrent_liabilities"]
        y["dividends"] = max(y["net_income"], 0.0) * d["payout_ratio"][i]
        y["debt"] = max(0.0, prev["debt"] - d["debt_repayment"][i] + d["new_debt"][i])
        y["change_debt"] = y["debt"] - prev["debt"]
        y["cash_from_operations"] = y["net_income"] + y["da"] - y["change_nwc"]
        y["cash_from_investing"] = -y["capex"]
        cash_pre = (prev["cash"] + y["cash_from_operations"] + y["cash_from_investing"] + y["change_debt"]
                    - y["dividends"])
        y["min_cash"] = y["revenue"] * d["min_cash_pct"][i]
        y["revolver_draw"] = max(0.0, y["min_cash"] - cash_pre)
        y["revolver_repay"] = min(prev["revolver"], max(0.0, cash_pre - y["min_cash"]))
        y["revolver"] = prev["revolver"] + y["revolver_draw"] - y["revolver_repay"]
        y["cash"] = cash_pre + y["revolver_draw"] - y["revolver_repay"]
        y["cash_from_financing"] = y["change_debt"] + y["revolver_draw"] - y["revolver_repay"] - y["dividends"]
        y["net_change_cash"] = y["cash"] - prev["cash"]
        y["equity"] = prev["equity"] + y["net_income"] - y["dividends"]
        y["total_assets"] = (y["cash"] + y["receivables"] + y["inventory"] + y["other_current_assets"] + y["ppe"]
                             + y["other_noncurrent_assets"])
        y["total_liabilities"] = (y["payables"] + y["other_current_liabilities"] + y["debt"] + y["revolver"]
                                  + y["other_noncurrent_liabilities"])
        y["balance_check"] = y["total_assets"] - y["total_liabilities"] - y["equity"]

        # Unlevered: operating taxes on EBIT at the marginal rate, with the losses an unlevered firm would carry.
        use_u = min(nol_u, y["ebit"]) if y["ebit"] > 0 else 0.0
        y["operating_taxes"] = max(y["ebit"] - use_u, 0.0) * t_marg
        nol_u = nol_u - use_u + max(-y["ebit"], 0.0)
        y["nopat"] = y["ebit"] - y["operating_taxes"]
        y["fcff"] = y["nopat"] + y["da"] - y["capex"] - y["change_nwc"]
        y["fcfe"] = (y["net_income"] + y["da"] - y["capex"] - y["change_nwc"] + y["change_debt"]
                     + y["revolver_draw"] - y["revolver_repay"])
        invested_open = prev_nwc + prev["ppe"] + prev["other_noncurrent_assets"] - prev["other_noncurrent_liabilities"]
        y["invested_capital"] = nwc + y["ppe"] + y["other_noncurrent_assets"] - y["other_noncurrent_liabilities"]
        y["roic"] = y["nopat"] / invested_open if invested_open > 0 else None
        y["ebitda_margin"] = y["ebitda"] / y["revenue"] if y["revenue"] else None
        y["net_debt"] = y["debt"] + y["revolver"] - y["cash"]
        y["interest_cover"] = y["ebit"] / y["interest_expense"] if y["interest_expense"] > 0 else None
        y["net_debt_to_ebitda"] = y["net_debt"] / y["ebitda"] if y["ebitda"] > 0 else None
        y["growth"] = g
        y["gross_margin"] = gm
        years.append(y)
        prev = y
        prev_nwc = nwc
    return {"opening": open_bs, "years": years}


# ── 3. Discount rate ──────────────────────────────────────────────────────────

def cost_of_capital(m: dict, proj: dict, wacc_shift: float = 0.0) -> dict:
    c = m["capital"]
    w = c["target_debt_weight"]
    de = w / (1 - w) if w < 1 else 0.0
    t = c["marginal_tax"]
    beta_l = c["levered_beta"] if c["levered_beta"] is not None else c["unlevered_beta"] * (1 + (1 - t) * de)
    ke_usd = c["risk_free"] + beta_l * c["erp"] + c["lambda"] * c["crp"] + c["size_premium"]
    first = proj["years"][0]
    coverage = first["ebit"] / first["interest_expense"] if first["interest_expense"] > 0 else None
    if c["pretax_cost_of_debt"] is not None:
        rating, spread = None, None
        kd_usd = None
        kd_pre = c["pretax_cost_of_debt"]
    else:
        rating, spread = synthetic_rating(coverage)
        kd_usd = c["risk_free"] + spread + c["country_default_spread"]
        kd_pre = kd_usd
    local = c["basis"] == "local"
    ke = to_local(ke_usd, c["local_inflation"], c["us_inflation"]) if local else ke_usd
    if c["pretax_cost_of_debt"] is None and local:
        kd_pre = to_local(kd_usd, c["local_inflation"], c["us_inflation"])
    kd_after = kd_pre * (1 - t)
    computed = (1 - w) * ke + w * kd_after
    wacc = (c["wacc_override"] if c["wacc_override"] is not None else computed) + wacc_shift
    return {"levered_beta": beta_l, "unlevered_beta": c["unlevered_beta"], "debt_to_equity": de,
            "cost_of_equity_usd": ke_usd, "cost_of_equity": ke, "interest_cover": coverage, "synthetic_rating": rating,
            "default_spread": spread, "pretax_cost_of_debt": kd_pre, "after_tax_cost_of_debt": kd_after,
            "equity_weight": 1 - w, "debt_weight": w, "wacc_computed": computed, "wacc": wacc,
            "basis": c["basis"], "overridden": c["wacc_override"] is not None}


# ── 4. DCF ────────────────────────────────────────────────────────────────────

def stub_fraction(m: dict) -> float:
    first_end = m["base_period_end"].replace(year=m["base_period_end"].year + 1)
    days = (first_end - m["valuation_date"]).days
    return min(1.0, max(0.0, days / 365.0))


def discounted(m: dict, proj: dict, wacc: float, growth: Optional[float] = None,
               exit_multiple: Optional[float] = None, method: Optional[str] = None) -> dict:
    t = m["terminal"]
    g = t["growth"] if growth is None else growth
    mult = t["exit_multiple"] if exit_multiple is None else exit_multiple
    method = method or t["method"]
    s = stub_fraction(m)
    rows, pv_sum = [], 0.0
    end_time = 0.0
    for i, y in enumerate(proj["years"]):
        frac = s if i == 0 else 1.0
        end_time = s + i
        time = end_time - (frac / 2 if m["mid_year"] else 0.0)
        df = 1 / (1 + wacc) ** time
        counted = y["fcff"] * frac
        pv = counted * df
        pv_sum += pv
        rows.append({"year": y["year"], "fraction": frac, "time": time, "discount_factor": df, "fcff": counted, "pv": pv})
    last = proj["years"][-1]
    perp_time = end_time - (0.5 if m["mid_year"] else 0.0)
    ok = wacc > g
    tv_gordon = last["fcff"] * (1 + g) / (wacc - g) if ok else None
    ronic = t["ronic"]
    tv_vd = (last["nopat"] * (1 + g) * (1 - g / ronic) / (wacc - g)) if ok and ronic else None
    tv_exit = last["ebitda"] * mult
    tvs = {"gordon": tv_gordon, "value_driver": tv_vd, "exit_multiple": tv_exit}
    times = {"gordon": perp_time, "value_driver": perp_time, "exit_multiple": end_time}
    pv_tv = {k: (v / (1 + wacc) ** times[k] if v is not None else None) for k, v in tvs.items()}
    ev = {k: (pv_sum + v if v is not None else None) for k, v in pv_tv.items()}
    implied_multiple = tv_gordon / last["ebitda"] if tv_gordon is not None and last["ebitda"] > 0 else None
    implied_growth = ((tv_exit * wacc - last["fcff"]) / (tv_exit + last["fcff"])) if (tv_exit + last["fcff"]) else None
    chosen = ev.get(method)
    return {"rows": rows, "stub": s, "pv_forecast": pv_sum, "terminal_values": tvs, "pv_terminal": pv_tv,
            "enterprise_values": ev, "method": method, "enterprise_value": chosen,
            "terminal_share": (pv_tv[method] / chosen) if chosen and pv_tv.get(method) is not None else None,
            "implied_exit_multiple": implied_multiple, "implied_perpetuity_growth": implied_growth,
            "terminal_growth": g, "exit_multiple": mult, "wacc": wacc}


# ── 5. Equity bridge ──────────────────────────────────────────────────────────

def diluted_shares(basic: float, options: list[dict], equity_value: float) -> tuple[float, float]:
    """Diluted shares and value per share, treasury stock method, iterated because the options in the money depend
    on the price they produce."""
    shares = basic
    per_share = equity_value / shares
    for _ in range(100):
        extra = sum(o["count"] * (1 - o["strike"] / per_share) for o in options if per_share > 0 and o["strike"] < per_share)
        new_shares = basic + extra
        new_ps = equity_value / new_shares
        if abs(new_ps - per_share) < 1e-9 * max(1.0, abs(per_share)):
            return new_shares, new_ps
        shares, per_share = new_shares, new_ps
    return shares, per_share


def equity_bridge(m: dict, enterprise_value: Optional[float]) -> dict:
    b = m["bridge"]
    if enterprise_value is None:
        return {"enterprise_value": None, "equity_value": None, "per_share": None}
    equity = (enterprise_value + b["cash"] + b["investments"] - b["debt"] - b["leases"] - b["minority_interest"]
              - b["preferred"] - b["pensions"])
    if equity <= 0:
        return {"enterprise_value": enterprise_value, "equity_value": equity, "per_share": None,
                "diluted_shares": b["shares_basic"], "note": "Claims exceed enterprise value; equity has no value on these inputs"}
    shares, ps = diluted_shares(b["shares_basic"], b["options"], equity)
    out = {"enterprise_value": enterprise_value, "cash": b["cash"], "investments": b["investments"], "debt": b["debt"],
           "leases": b["leases"], "minority_interest": b["minority_interest"], "preferred": b["preferred"],
           "pensions": b["pensions"], "equity_value": equity, "basic_shares": b["shares_basic"],
           "diluted_shares": shares, "per_share": ps}
    if b["price"]:
        out["price"] = b["price"]
        out["upside"] = ps / b["price"] - 1
    return out


def _per_share(m: dict, ev: Optional[float]) -> Optional[float]:
    return equity_bridge(m, ev).get("per_share")


# ── 6. Around the base case ───────────────────────────────────────────────────

def sensitivities(m: dict, proj: dict, wacc: float) -> dict:
    t = m["terminal"]
    w_steps = [wacc + k * 0.01 for k in (-2, -1, 0, 1, 2)]
    g_steps = [t["growth"] + k * 0.005 for k in (-2, -1, 0, 1, 2)]
    x_steps = [max(0.5, t["exit_multiple"] + k) for k in (-2, -1, 0, 1, 2)]
    perp = "value_driver" if t["method"] == "value_driver" else "gordon"
    wacc_growth = [[_per_share(m, discounted(m, proj, w, growth=g, method=perp)["enterprise_value"]) for g in g_steps]
                   for w in w_steps]
    wacc_exit = [[_per_share(m, discounted(m, proj, w, exit_multiple=x, method="exit_multiple")["enterprise_value"])
                  for x in x_steps] for w in w_steps]
    gs = [k * 0.01 for k in (-2, -1, 0, 1, 2)]
    ms = [k * 0.01 for k in (-2, -1, 0, 1, 2)]
    growth_margin = [[_per_share(m, discounted(m, project(m, growth_shift=a, margin_shift=b), wacc)["enterprise_value"])
                      for b in ms] for a in gs]
    return {"wacc": w_steps, "growth": g_steps, "exit_multiple": x_steps, "perpetuity_method": perp,
            "wacc_by_growth": wacc_growth, "wacc_by_exit_multiple": wacc_exit,
            "growth_shift": gs, "margin_shift": ms, "growth_by_margin": growth_margin}


def scenarios(m: dict) -> dict:
    rows = []
    for s in m["scenarios"]:
        p = project(m, s["growth_shift"], s["margin_shift"])
        w = cost_of_capital(m, p, s["wacc_shift"])
        dc = discounted(m, p, w["wacc"])
        rows.append({**s, "wacc": w["wacc"], "enterprise_value": dc["enterprise_value"],
                     "per_share": _per_share(m, dc["enterprise_value"]),
                     "revenue_final": p["years"][-1]["revenue"], "ebitda_margin_final": p["years"][-1]["ebitda_margin"]})
    total_p = sum(r["probability"] for r in rows)
    weighted = None
    if total_p > 0 and all(r["per_share"] is not None for r in rows if r["probability"] > 0):
        weighted = sum(r["per_share"] * r["probability"] for r in rows if r["probability"] > 0) / total_p
    return {"rows": rows, "probability_total": total_p, "weighted_per_share": weighted}


def _simulate(m: dict, runs: int, chol: list[list[float]], seed: int) -> tuple[list[float], int]:
    """Values per share from correlated shocks: independent standard normals, mixed by the Cholesky factor of the
    correlation matrix, then scaled by each variable's standard deviation."""
    spec = m["monte_carlo"]
    sds = (spec["growth_sd"], spec["margin_sd"], spec["wacc_sd"], spec["terminal_sd"])
    rng = random.Random(seed)
    base_w = cost_of_capital(m, project(m))["wacc"]
    values: list[float] = []
    failed = 0
    n = len(sds)
    for _ in range(runs):
        z = [rng.gauss(0, 1) for _ in range(n)]
        shock = [sds[i] * sum(chol[i][j] * z[j] for j in range(i + 1)) for i in range(n)]
        gs, ms, ws, ts = shock
        p = project(m, gs, ms)
        w = base_w + ws
        g = min(m["terminal"]["growth"] + ts, w - 0.01)
        if w <= 0.01:
            failed += 1
            continue
        ps = _per_share(m, discounted(m, p, w, growth=g)["enterprise_value"])
        if ps is None or not math.isfinite(ps):
            failed += 1
            continue
        values.append(ps)
    return values, failed


def monte_carlo(m: dict) -> Optional[dict]:
    spec = m["monte_carlo"]
    if spec["runs"] <= 0:
        return None
    ident = [[1.0 if i == j else 0.0 for j in range(len(MC_VARS))] for i in range(len(MC_VARS))]
    matrix = ident if spec["independent"] else correlation_matrix(spec["correlation"])
    values, failed = _simulate(m, spec["runs"], cholesky(matrix), spec["seed"])
    if not values:
        return {"runs": spec["runs"], "valid": 0, "failed": failed}
    mean = sum(values) / len(values)
    sd = math.sqrt(sum((v - mean) ** 2 for v in values) / max(1, len(values) - 1))
    lo, hi = _pct(values, 0.01), _pct(values, 0.99)
    bins = 24
    width = (hi - lo) / bins if hi > lo else 1.0
    counts = [0] * bins
    for v in values:
        if lo <= v <= hi:
            counts[min(bins - 1, int((v - lo) / width))] += 1
    price = m["bridge"]["price"]
    # The same simulation with independent shocks, so the effect of the correlations is visible on every run.
    other_matrix = correlation_matrix(spec["correlation"]) if spec["independent"] else ident
    ov, _ = _simulate(m, min(spec["runs"], 1000), cholesky(other_matrix), spec["seed"])
    comparison = None
    if ov:
        om = sum(ov) / len(ov)
        comparison = {"label": "Correlated" if spec["independent"] else "Independent", "mean": om,
                      "sd": math.sqrt(sum((v - om) ** 2 for v in ov) / max(1, len(ov) - 1)),
                      "p5": _pct(ov, 0.05), "p50": _pct(ov, 0.5), "p95": _pct(ov, 0.95)}
    return {"runs": spec["runs"], "valid": len(values), "failed": failed, "mean": mean, "sd": sd,
            "percentiles": {str(q): _pct(values, q / 100) for q in (5, 10, 25, 50, 75, 90, 95)},
            "probability_above_price": (sum(1 for v in values if v > price) / len(values)) if price else None,
            "histogram": {"start": lo, "width": width, "counts": counts}, "spec": spec,
            "correlated": not spec["independent"], "comparison": comparison}


def relative_valuation(m: dict, proj: dict) -> dict:
    base, y1 = m["base"], proj["years"][0]
    b = m["bridge"]
    net_claims = b["debt"] + b["leases"] + b["minority_interest"] + b["preferred"] + b["pensions"] - b["cash"] - b["investments"]
    ebitda_ltm = base["revenue"] - base["cogs"] - base["opex"] if base["cogs"] or base["opex"] else None
    metrics = {"ev_ebitda": ebitda_ltm, "ev_sales": base["revenue"], "pe": base["net_income"] or None,
               "pb": base["equity"] or None}
    basis = f"base year {base['year']}"
    L = m.get("ltm")
    if L:                                        # the latest twelve months, where an interim report gives them
        it = L["items"]
        ebitda = it.get("ebitda")
        if ebitda is None and it.get("operating_profit") is not None and it.get("depreciation") is not None:
            ebitda = it["operating_profit"] + abs(it["depreciation"])
        metrics.update({"ev_sales": it["revenue"]})
        if ebitda:
            metrics["ev_ebitda"] = ebitda
        if it.get("profit_after_tax"):
            metrics["pe"] = it["profit_after_tax"]
        basis = f"last twelve months to {L['period_end']}"
    forward = {"ev_ebitda": y1["ebitda"], "ev_sales": y1["revenue"], "pe": y1["net_income"], "pb": y1["equity"]}

    def apply(rows: list[dict], keys: tuple[str, ...]) -> list[dict]:
        out = []
        for k in keys:
            vals = [r[k] for r in rows if r.get(k)]
            if not vals or not metrics.get(k) or metrics[k] <= 0:
                continue
            q1, med, q3 = _pct(vals, 0.25), _median(vals), _pct(vals, 0.75)

            def ps(mult: float, metric: float) -> Optional[float]:
                if k in ("pe", "pb"):
                    return mult * metric / b["shares_basic"]
                return _per_share(m, mult * metric)
            out.append({"multiple": k, "peers": len(vals), "low": q1, "median": med, "high": q3,
                        "metric": metrics[k], "forward_metric": forward[k],
                        "per_share_low": ps(q1, metrics[k]), "per_share_median": ps(med, metrics[k]),
                        "per_share_high": ps(q3, metrics[k])})
        return out
    return {"net_claims": net_claims, "metric_basis": basis, "comps": apply(m["comps"], ("ev_ebitda", "ev_sales", "pe", "pb")),
            "precedents": apply(m["precedents"], ("ev_ebitda", "ev_sales")), "peers": m["comps"],
            "transactions": m["precedents"]}


def lbo(m: dict, proj: dict) -> Optional[dict]:
    spec = m["lbo"]
    if not spec:
        return None
    base = m["base"]
    ebitda0 = base["revenue"] - base["cogs"] - base["opex"]
    if ebitda0 <= 0:
        return {"error": "Base-year EBITDA is not positive, so an LBO cannot be sized on it"}

    def run(entry: float, exit_: float) -> dict:
        ev0 = entry * ebitda0
        fees = ev0 * spec["fees_pct"]
        debt = spec["leverage"] * ebitda0
        equity0 = ev0 + fees - debt
        schedule = []
        t = m["capital"]["marginal_tax"]
        cash = 0.0
        for y in proj["years"][:spec["hold_years"]]:
            interest = debt * spec["interest_rate"]
            levered_fcf = y["fcff"] - interest * (1 - t)
            if levered_fcf >= 0:
                # The sweep repays debt; what it does not take, and anything left once debt is gone, stays as cash.
                paydown = min(debt, levered_fcf * spec["sweep"])
                debt -= paydown
                cash += levered_fcf - paydown
            else:
                draw = min(cash, -levered_fcf)       # a shortfall is met from cash first, then by borrowing
                cash -= draw
                debt += -levered_fcf - draw
            schedule.append({"year": y["year"], "ebitda": y["ebitda"], "interest": interest, "levered_fcf": levered_fcf,
                             "debt": debt, "cash": cash, "debt_to_ebitda": debt / y["ebitda"] if y["ebitda"] > 0 else None,
                             "interest_cover": y["ebitda"] / interest if interest > 0 else None})
        exit_ebitda = proj["years"][spec["hold_years"] - 1]["ebitda"]
        exit_ev = exit_ * exit_ebitda
        equity_exit = exit_ev - debt + cash
        moic = equity_exit / equity0 if equity0 > 0 else None
        irr_v = (moic ** (1 / spec["hold_years"]) - 1) if moic and moic > 0 else None
        return {"entry_ev": ev0, "fees": fees, "entry_debt": spec["leverage"] * ebitda0, "entry_equity": equity0,
                "exit_ev": exit_ev, "exit_debt": debt, "exit_cash": cash, "exit_equity": equity_exit, "moic": moic, "irr": irr_v,
                "schedule": schedule}
    base_case = run(spec["entry_multiple"], spec["exit_multiple"])
    entries = [spec["entry_multiple"] + k for k in (-1, 0, 1)]
    exits = [spec["exit_multiple"] + k for k in (-1, 0, 1)]
    grid = [[run(e, x)["irr"] for x in exits] for e in entries]
    return {**base_case, "spec": spec, "ebitda_entry": ebitda0, "entry_multiples": entries, "exit_multiples": exits,
            "irr_grid": grid}


def bank_model(m: dict) -> Optional[dict]:
    """Excess return model: equity = book value + present value of returns above the cost of equity. Also a DDM on
    the same dividends, and the justified price-to-book."""
    spec = m["bank"]
    if not spec:
        return None
    ke = spec["cost_of_equity"]
    if ke is None:
        c = m["capital"]
        beta = c["levered_beta"] if c["levered_beta"] is not None else c["unlevered_beta"]
        ke_usd = c["risk_free"] + beta * c["erp"] + c["lambda"] * c["crp"] + c["size_premium"]
        ke = to_local(ke_usd, c["local_inflation"], c["us_inflation"]) if c["basis"] == "local" else ke_usd
    g = spec["growth"]
    if ke <= g:
        return {"error": "The cost of equity must exceed terminal growth"}
    book = spec["book_equity"]
    rows, pv_ri, pv_div = [], 0.0, 0.0
    for i in range(m["years"]):
        ni = spec["roe"][i] * book
        div = ni * spec["payout"][i]
        ri = ni - ke * book
        df = 1 / (1 + ke) ** (i + 1)
        pv_ri += ri * df
        pv_div += div * df
        rows.append({"year": m["base"]["year"] + i + 1, "opening_book": book, "roe": spec["roe"][i], "net_income": ni,
                     "dividends": div, "excess_return": ri, "discount_factor": df})
        book = book + ni - div
    roe_t = spec["roe"][-1]
    tv_ri = (roe_t - ke) * book * (1 + g) / (ke - g)
    df_n = 1 / (1 + ke) ** m["years"]
    equity_ri = spec["book_equity"] + pv_ri + tv_ri * df_n
    sustainable_payout = max(0.0, 1 - g / roe_t) if roe_t > 0 else 0.0
    tv_div = roe_t * book * sustainable_payout * (1 + g) / (ke - g) if roe_t > 0 else 0.0
    equity_ddm = pv_div + tv_div * df_n
    shares = m["bridge"]["shares_basic"]
    return {"cost_of_equity": ke, "growth": g, "rows": rows, "pv_excess_returns": pv_ri, "terminal_excess": tv_ri,
            "equity_value_excess_return": equity_ri, "per_share_excess_return": equity_ri / shares,
            "equity_value_ddm": equity_ddm, "per_share_ddm": equity_ddm / shares,
            "sustainable_payout": sustainable_payout,
            "justified_pb": (roe_t - g) / (ke - g), "implied_pb": equity_ri / spec["book_equity"]}


def checks(m: dict, proj: dict, w: dict, dc: dict, bridge: dict) -> list[dict]:
    out: list[dict] = []

    def add(name: str, passed: bool, detail: str, severity: str = "error") -> None:
        out.append({"name": name, "passed": bool(passed), "detail": detail, "severity": "ok" if passed else severity})
    worst = max(abs(y["balance_check"]) / max(1.0, abs(y["total_assets"])) for y in proj["years"])
    add("Balance sheet balances every year", worst < 1e-9, f"Largest gap {worst:.2e} of total assets")
    cf_gap = max(abs(y["net_change_cash"] - (y["cash_from_operations"] + y["cash_from_investing"] + y["cash_from_financing"]))
                 for y in proj["years"])
    add("Cash flow statement reconciles to the balance sheet", cf_gap < 1e-6 * max(1.0, abs(m["base"]["revenue"])),
        f"Largest difference {cf_gap:,.2f}")
    gap = proj["opening"]["balancing_item"]
    add("Base-year balance sheet balanced as entered", abs(gap) <= 0.005 * max(1.0, m["base"]["revenue"]),
        f"A gap of {gap:,.0f} was booked to other {'assets' if gap >= 0 else 'liabilities'} to open the model balanced",
        "warning")
    g, wacc = dc["terminal_growth"], dc["wacc"]
    add("Terminal growth below WACC", g < wacc, f"g {g:.2%} vs WACC {wacc:.2%}")
    rf = m["capital"]["risk_free"]
    nominal_cap = to_local(rf, m["capital"]["local_inflation"], m["capital"]["us_inflation"]) if m["capital"]["basis"] == "local" else rf
    add("Terminal growth at or below the long-run nominal rate", g <= nominal_cap + 1e-9,
        f"g {g:.2%} vs a {nominal_cap:.2%} ceiling (risk-free rate in the model currency)", "warning")
    share = dc.get("terminal_share")
    add("Terminal value under 75% of enterprise value", share is not None and share <= 0.75,
        f"Terminal value is {share:.0%} of enterprise value" if share is not None else "No terminal value", "warning")
    last = proj["years"][-1]
    add("Final-year free cash flow positive", last["fcff"] > 0, f"FCFF {last['fcff']:,.0f} in {last['year']}")
    roic = last.get("roic")
    add("Final-year ROIC at or above WACC", roic is not None and roic >= wacc,
        f"ROIC {roic:.1%} vs WACC {wacc:.1%}" if roic is not None else "ROIC not defined", "warning")
    if m["terminal"]["ronic"]:
        add("RONIC above terminal growth", m["terminal"]["ronic"] > g, f"RONIC {m['terminal']['ronic']:.1%}")
    ev = dc["enterprise_values"]
    if ev.get("gordon") and ev.get("exit_multiple"):
        diff = ev["exit_multiple"] / ev["gordon"] - 1
        add("Perpetuity and exit-multiple values within 25%", abs(diff) <= 0.25,
            f"Exit-multiple value is {diff:+.0%} against perpetuity growth; implied exit multiple "
            f"{dc['implied_exit_multiple']:.1f}x, implied growth {dc['implied_perpetuity_growth']:.2%}"
            if dc["implied_exit_multiple"] and dc["implied_perpetuity_growth"] is not None else f"{diff:+.0%}", "warning")
    neg_cash = [y["year"] for y in proj["years"] if y["cash"] < -1e-6]
    add("Cash never negative", not neg_cash, "Negative in " + ", ".join(map(str, neg_cash)) if neg_cash else "Cash stays positive")
    drawn = [y["year"] for y in proj["years"] if y["revolver_draw"] > 0]
    add("No revolver draw needed", not drawn, "Revolver drawn in " + ", ".join(map(str, drawn)) if drawn else "Funded from cash", "warning")
    lev = max((y["net_debt_to_ebitda"] or 0) for y in proj["years"])
    add("Net debt / EBITDA at or below 4x", lev <= 4, f"Peak {lev:.1f}x", "warning")
    if w.get("interest_cover") is not None:
        add("Year-1 interest cover at least 2x", w["interest_cover"] >= 2, f"{w['interest_cover']:.1f}x", "warning")
    add("Equity value positive", bridge.get("equity_value") is not None and bridge["equity_value"] > 0,
        bridge.get("note") or "Equity value positive")
    probs = sum(s["probability"] for s in m["scenarios"])
    if m["scenarios"]:
        add("Scenario probabilities sum to 100%", abs(probs - 1) < 1e-6, f"Sum {probs:.0%}", "warning")
    return out


def evidence_checks(m: dict, review: dict, register: dict, peer_cap: Optional[dict], validation: Optional[dict]) -> list[dict]:
    """Checks on the evidence behind the inputs: warnings, never errors, since the model still computes."""
    out: list[dict] = []

    def add(name: str, passed: bool, detail: str) -> None:
        out.append({"name": name, "passed": bool(passed), "detail": detail, "severity": "ok" if passed else "warning"})
    add("Historical statements at least 80% complete", review["completeness"] >= 0.8,
        f"{review['completeness']:.0%} of the core lines given across {len(review['years'])} year(s)")
    if review["income_tested"]:
        add("Historical income statements tie to net income (within 2% of revenue)", review["income_ties"],
            "; ".join(i for i in review["issues"] if "net income" in i) or f"{review['income_tested']} year(s) tie")
    if review["balance_tested"]:
        add("Historical balance sheets balance", review["balance_ties"],
            "; ".join(i for i in review["issues"] if "assets exceed" in i) or f"{review['balance_tested']} year(s) balance")
    add("Forecast drivers within the company's historical range", not register["outside_range"],
        "Outside: " + ", ".join(register["outside_range"]) if register["outside_range"] else "All within range or no history")
    add("No placeholder assumptions left", not register["placeholders"],
        "Placeholders: " + ", ".join(register["placeholders"]) if register["placeholders"] else "Every assumption has a basis")
    if peer_cap and peer_cap["q1_unlevered_beta"] is not None and peer_cap["betas"] >= 3:
        bu = m["capital"]["unlevered_beta"]
        lo, hi = peer_cap["q1_unlevered_beta"], peer_cap["q3_unlevered_beta"]
        add("Unlevered beta within the peer interquartile range", lo - 1e-9 <= bu <= hi + 1e-9,
            f"{bu:.2f} against peers {lo:.2f} to {hi:.2f} ({peer_cap['betas']} measured)")
    sched = m.get("debt_schedule")
    if sched:
        gap = sched["total"] - (m["base"]["debt"] + m["base"]["revolver"])
        add("Debt tranches add up to base-year debt", abs(gap) <= 0.02 * max(1.0, sched["total"]),
            f"Tranches {sched['total']:,.0f} against the balance sheet's {m['base']['debt'] + m['base']['revolver']:,.0f}")
    if m.get("leases"):
        add("Lease liability deducted in the equity bridge", m["bridge"]["leases"] >= m["leases"]["balance"] - 1e-6,
            f"Bridge leases {m['bridge']['leases']:,.0f} against a lease liability of {m['leases']['balance']:,.0f}")
    if validation and validation["summary"].get("revenue"):
        s = validation["summary"]["revenue"]
        add("Backtest: revenue forecast within 15% on average", s["mape"] <= 0.15,
            f"Mean absolute error {s['mape']:.1%} over {s['n']} year(s); repeating last year: {s['naive_mape']:.1%}")
    return out


def football_field(m: dict, sens: dict, scen: dict, mc: Optional[dict], rel: dict, bank: Optional[dict],
                   lbo_r: Optional[dict], bridge: dict) -> list[dict]:
    rows = []

    def add(label: str, lo: Optional[float], hi: Optional[float], mid: Optional[float] = None) -> None:
        if lo is None or hi is None or not math.isfinite(lo) or not math.isfinite(hi):
            return
        rows.append({"label": label, "low": min(lo, hi), "high": max(lo, hi), "mid": mid})
    inner = lambda grid: [v for r in grid[1:4] for v in r[1:4] if v is not None]   # noqa: E731
    wg = inner(sens["wacc_by_growth"])
    if wg:
        add("DCF, perpetuity growth (WACC ±1%, g ±0.5%)", min(wg), max(wg), sens["wacc_by_growth"][2][2])
    we = inner(sens["wacc_by_exit_multiple"])
    if we:
        add("DCF, exit multiple (WACC ±1%, multiple ±1x)", min(we), max(we), sens["wacc_by_exit_multiple"][2][2])
    vals = [r["per_share"] for r in scen["rows"] if r["per_share"] is not None]
    if vals:
        add("Scenarios (bear to bull)", min(vals), max(vals), scen["weighted_per_share"])
    if mc and mc.get("percentiles"):
        add("Monte Carlo (10th to 90th percentile)", mc["percentiles"]["10"], mc["percentiles"]["90"], mc["percentiles"]["50"])
    names = {"ev_ebitda": "EV/EBITDA", "ev_sales": "EV/Sales", "pe": "P/E", "pb": "P/B"}
    for r in rel["comps"]:
        add(f"Trading comparables, {names[r['multiple']]} (interquartile)", r["per_share_low"], r["per_share_high"], r["per_share_median"])
    for r in rel["precedents"]:
        add(f"Precedent transactions, {names[r['multiple']]} (interquartile)", r["per_share_low"], r["per_share_high"], r["per_share_median"])
    if bank and not bank.get("error"):
        a, b = bank["per_share_excess_return"], bank["per_share_ddm"]
        add("Excess return and dividend discount (banks)", a, b, a)
    return rows


# ── Everything ────────────────────────────────────────────────────────────────

def build(raw: dict) -> dict:
    m = normalise(raw)
    proj = project(m)
    w = cost_of_capital(m, proj)
    dc = discounted(m, proj, w["wacc"])
    bridge = equity_bridge(m, dc["enterprise_value"])
    sens = sensitivities(m, proj, w["wacc"])
    scen = scenarios(m)
    mc = monte_carlo(m)
    rel = relative_valuation(m, proj)
    lbo_r = lbo(m, proj)
    bank = bank_model(m)
    by_method = {k: _per_share(m, v) for k, v in dc["enterprise_values"].items()}
    from src.engines import model_evidence as ev
    review = ev.review_historicals(m["historicals"], m["hist_provided"], m["hist_reported"])
    register = ev.assumption_register(m)
    peer_cap = ev.peer_capital(m["capital_peers"], m["capital"]["marginal_tax"])
    prec = ev.precedent_benchmark(m["precedent_deals"], dc["enterprise_value"], m["usd_rate"])
    validation = ev.backtest(m["historicals"], m["hist_provided"])
    out = {
        "company": m["company"], "currency": m["currency"], "years": m["years"], "valuation_date": m["valuation_date"].isoformat(),
        "base_year": m["base"]["year"], "historicals": m["historicals"], "drivers": m["drivers"],
        "projection": proj, "cost_of_capital": w, "dcf": dc, "bridge": bridge, "per_share_by_method": by_method,
        "sensitivities": sens, "scenarios": scen, "monte_carlo": mc, "relative": rel, "lbo": lbo_r, "bank": bank,
        "checks": checks(m, proj, w, dc, bridge) + evidence_checks(m, review, register, peer_cap, validation),
        "historical_review": review, "assumptions": register, "peer_capital": peer_cap,
        "debt_schedule": m["debt_schedule"], "leases": m["leases"], "ltm": m["ltm"],
        "precedent_benchmark": prec, "validation": validation,
    }
    out["football_field"] = football_field(m, sens, scen, mc, rel, bank, lbo_r, bridge)
    return _clean(out)


def _clean(v: Any) -> Any:
    """JSON-safe: non-finite floats become None."""
    if isinstance(v, float):
        return v if math.isfinite(v) else None
    if isinstance(v, dict):
        return {k: _clean(x) for k, x in v.items()}
    if isinstance(v, (list, tuple)):
        return [_clean(x) for x in v]
    return v


# ── Seeding a model from a company profile ────────────────────────────────────

_PROFILE_MAP = {"revenue": "revenue", "cost_of_sales": "cogs", "finance_costs": "interest_expense",
                "income_tax": "tax", "profit_after_tax": "net_income", "cash": "cash", "total_debt": "debt",
                "total_equity": "equity", "capex": "capex", "receivables": "receivables", "inventory": "inventory",
                "payables": "payables", "ppe": "ppe", "depreciation": "da", "interest_income": "interest_income",
                "dividends_paid": "dividends"}
_POSITIVE = ("cogs", "interest_expense", "capex", "da", "dividends")
HIST_WINDOW = 3          # drivers average the latest three years the company reported


def seed_from_profile(profile: dict, coe: Optional[dict], peers: list[dict], today: Optional[date] = None,
                      beta_for: Callable[[Optional[str]], tuple[float, str]] = unlevered_beta_for,
                      capital_peers: Optional[list[dict]] = None, precedent_deals: Optional[list[dict]] = None,
                      usd_rate: Optional[float] = None) -> dict:
    """Model inputs drafted from a company profile. Historicals come from its statements; each driver is the
    company's own average over its latest years where the statements give the lines, a peer median where peers do,
    and a labelled placeholder only where neither does. Beta and capital structure come from measured peers when
    at least three have them. `assumptions` records the basis and source of every driver."""
    from src.engines import model_evidence as ev
    fin = profile.get("financials") or {}
    source = fin.get("source") or "the company profile"
    notes: list[str] = []
    years: dict[int, dict] = {}

    def year_of(period: Any) -> Optional[int]:
        s = str((period or {}).get("end") if isinstance(period, dict) else period or "")
        return int(s[:4]) if s[:4].isdigit() else None

    def put(y: Optional[int], items: dict) -> None:
        if not y:
            return
        row = years.setdefault(y, {"year": y})
        for src, dst in _PROFILE_MAP.items():
            v = items.get(src)
            if isinstance(v, (int, float)) and math.isfinite(v) and dst not in row:
                row[dst] = abs(v) if dst in _POSITIVE else v
        for k in ("total_assets", "total_liabilities", "gross_profit", "operating_profit", "ebitda", "profit_before_tax",
                  "minority_interest", "shares", "lease_liabilities", "debt_current", "debt_noncurrent", "eps"):
            v = items.get(k)
            if isinstance(v, (int, float)) and math.isfinite(v):
                row.setdefault(f"_{k}", v)

    annual = fin.get("annual")
    if isinstance(annual, dict) and annual:
        for period, items in annual.items():
            if isinstance(items, dict):
                put(year_of(period), items)
    else:
        y = year_of(fin.get("period"))
        items = fin.get("items") or {}
        put(y, {k: v.get("current") for k, v in items.items() if isinstance(v, dict)})
        if y:
            put(y - 1, {k: v.get("prior") for k, v in items.items() if isinstance(v, dict)})
    hist = [years[k] for k in sorted(years) if years[k].get("revenue")]
    if not hist:
        raise ModelError("The profile has no annual revenue to build a model on")
    hist = hist[-6:]

    estimated: dict[int, list[str]] = {}
    reported: dict[int, dict] = {}
    minority_in_equity = False
    for h in hist:
        rev, est = h["revenue"], estimated.setdefault(h["year"], [])
        # Tax as the statements' own difference where both profits are given: filings print the charge in brackets.
        if h.get("_profit_before_tax") is not None and h.get("net_income") is not None:
            h["tax"] = h["_profit_before_tax"] - h["net_income"] if h.get("_minority_interest") is None else abs(h.get("tax", 0.0))
        elif "tax" in h:
            h["tax"] = abs(h["tax"])
        if "cogs" not in h and "_gross_profit" in h:
            h["cogs"] = rev - h["_gross_profit"]
        ebit = h.get("_operating_profit")
        if "da" not in h and "_ebitda" in h and ebit is not None:
            h["da"] = max(0.0, h["_ebitda"] - ebit)
        if ebit is not None:
            h["opex"] = max(0.0, rev - h.get("cogs", 0.0) - ebit - h.get("da", 0.0))
        ta, tl, te = h.get("_total_assets"), h.get("_total_liabilities"), h.get("equity")
        # Total equity already includes minorities when assets equal liabilities plus equity. A "non-controlling
        # interests" line in that case is the profit attributed to minorities, not a further claim on the balance sheet.
        mi_line = h.get("_minority_interest")
        if mi_line and None not in (ta, tl, te) and abs(ta - tl - te) < 0.25 * abs(mi_line):
            h["_minority_interest"] = None
            h["_minority_profit_share"] = mi_line         # still needed to turn profit into profit attributable to owners
            minority_in_equity = True
        if te is None and ta is not None and tl is not None:
            h["equity"] = te = ta - tl
    # Working-capital days the company reported, averaged; the placeholder only where it reported none.
    hm_raw = {h["year"]: sorted(k for k in h if not k.startswith("_")) for h in hist}
    metrics = ev.historical_metrics([_hist_row(h) for h in hist], hm_raw)
    placeholder_days = {"dso": 45.0, "dio": 45.0, "dpo": 60.0}

    def avg(key: str) -> Optional[float]:
        v = [x for _, x in metrics.get(key, [])][-HIST_WINDOW:]
        return sum(v) / len(v) if v else None
    days = {k: (avg(k) if avg(k) is not None else d) for k, d in placeholder_days.items()}
    for h in hist:
        rev, cogs, est = h["revenue"], h.get("cogs", 0.0), estimated[h["year"]]
        cost_base = cogs if cogs > 0 else rev
        for line, key, base_amt in (("receivables", "dso", rev), ("inventory", "dio", cost_base), ("payables", "dpo", cost_base)):
            if line not in h:
                h[line] = base_amt * days[key] / 365     # so the first forecast year does not book a jump from zero
                est.append(line)
        ta, te = h.get("_total_assets"), h.get("equity")
        if ta is not None:
            h["other_noncurrent_assets"] = max(0.0, ta - h.get("cash", 0.0) - h["receivables"] - h["inventory"] - h.get("ppe", 0.0))
            est.append("other_noncurrent_assets")            # a residual, so it cannot test the balance sheet
        if ta is not None and te is not None:
            h["other_noncurrent_liabilities"] = max(0.0, ta - te - h.get("debt", 0.0) - h["payables"])
            est.append("other_noncurrent_liabilities")
        if ta is not None and h.get("_total_liabilities") is not None and te is not None:
            reported[h["year"]] = {"total_assets": ta, "total_liabilities": h["_total_liabilities"], "equity": te,
                                   "minority_interest": abs(h.get("_minority_interest") or 0.0)}
    base = hist[-1]
    rev = base["revenue"]
    window = [h["year"] for h in hist][-HIST_WINDOW:]
    span_txt = f"{window[0]}–{window[-1]}" if len(window) > 1 else str(window[0])
    assumptions: dict[str, dict] = {}

    def own(key: str, label: str, lo: float, hi: float, fallback: float, why: str) -> float:
        v = avg(key)
        n = len(metrics.get(key, [])[-HIST_WINDOW:])
        if v is None:
            assumptions[key] = {"basis": "Placeholder", "detail": why}
            return fallback
        assumptions[key] = {"basis": f"Company average, {n} year(s) to {window[-1]}", "source": source,
                            "detail": f"{label} as reported, averaged over {span_txt}"}
        return min(hi, max(lo, v))

    if not any("cogs" in h for h in hist):
        # No cost of sales line: every cost sits in operating costs (derived from operating profit), so the gross
        # margin is 100% by construction. A partial margin here would count the same costs twice.
        gm = 1.0
        assumptions["gross_margin"] = {"basis": "No cost of sales line reported", "source": source,
                                       "detail": "All costs are carried in operating costs, so gross margin is 100%"}
    else:
        gm = own("gross_margin", "Gross margin", -0.5, 1.0, 0.35, "No cost of sales or gross profit reported")
    da_pct = own("da_pct", "D&A / revenue", 0.0, 0.3, 0.03, "No depreciation or EBITDA reported")
    opex_pct = own("opex_pct", "Operating costs / revenue", 0.0, 1.5, max(0.0, gm - 0.15 - da_pct),
                   "No operating profit reported")
    capex_pct = own("capex_pct", "Capex / revenue", 0.0, 0.5, max(da_pct * 1.1, 0.03), "No capex reported")
    for key, label in (("dso", "Receivable days"), ("dio", "Inventory days"), ("dpo", "Payable days")):
        if avg(key) is None:
            assumptions[key] = {"basis": "Placeholder", "detail": f"{label} not reported: replace from the notes to the accounts"}
        else:
            n = len(metrics[key][-HIST_WINDOW:])
            assumptions[key] = {"basis": f"Company average, {n} year(s) to {window[-1]}", "source": source,
                                "detail": f"{label} from the balance sheet, averaged over {span_txt}"}
    if len(hist) >= 2 and hist[0]["revenue"] > 0:
        span = hist[-1]["year"] - hist[0]["year"]
        cagr = (hist[-1]["revenue"] / hist[0]["revenue"]) ** (1 / span) - 1 if span else 0.1
        assumptions["revenue_growth"] = {"basis": f"Company compound growth {hist[0]['year']}–{hist[-1]['year']}, faded",
                                         "source": source, "detail": f"{cagr:.1%} a year, fading to the terminal rate plus up to 4 points"}
    else:
        cagr = 0.1
        assumptions["revenue_growth"] = {"basis": "Placeholder", "detail": "Only one year of revenue: 10% assumed"}
    cagr = min(0.35, max(-0.1, cagr))
    country = (coe or {}).get("country")
    t_stat = STATUTORY_TAX.get(country or "", 0.30)
    t_eff = own("tax_rate", "Effective tax rate", 0.0, 0.5, t_stat, f"No tax reported: statutory rate {t_stat:.0%}")
    if assumptions["tax_rate"]["basis"] == "Placeholder":
        assumptions["tax_rate"] = {"basis": "Statutory rate", "source": "Corporate income tax schedule",
                                   "detail": f"{country or 'default'} statutory rate {t_stat:.0%}"}
    int_rate = own("interest_rate_debt", "Interest / opening debt", 0.03, 0.35, 0.15, "No interest or debt reported")
    # Finance costs often carry lease interest and FX losses (IFRS 16, hyperinflation), so finance costs over
    # borrowings can far exceed any borrowing rate. Above a plausible cost of debt for the country, the rate comes
    # from the country's own build: the risk-free rate in the model currency plus the country default spread and a
    # B-grade corporate spread.
    if coe:
        infl_c = coe.get("local_inflation")
        currency_c = (fin.get("currency") or "").upper()
        rf_c = (to_local(coe.get("risk_free_usd", 0.042), infl_c, coe.get("us_inflation", 0.025))
                if infl_c is not None and currency_c not in ("", "USD") else coe.get("risk_free_usd", 0.042))
        kd_country = rf_c + coe.get("country_premium", 0.0) / 1.4 + 0.0361
        if assumptions.get("interest_rate_debt", {}).get("basis", "").startswith("Company") and int_rate > kd_country + 0.06:
            implied_rate = int_rate
            int_rate = round(kd_country, 4)
            assumptions["interest_rate_debt"] = {
                "basis": "Country cost of debt", "source": "Country cost-of-equity build",
                "detail": f"Finance costs over borrowings is {implied_rate:.0%}, which includes lease interest and other "
                          f"finance costs; risk-free rate in the model currency plus default and credit spreads used"}
    payout = own("payout_ratio", "Dividends / net income", 0.0, 1.0, 0.3, "No dividends reported")
    infl = (coe or {}).get("local_inflation")
    currency = (fin.get("currency") or "").upper()
    local = bool(coe) and currency not in ("", "USD") and infl is not None
    rf_local = to_local((coe or {}).get("risk_free_usd", 0.042), infl, (coe or {}).get("us_inflation", 0.025)) if local else (coe or {}).get("risk_free_usd", 0.042)
    # Terminal growth rides the same inflation as the discount rate. A fixed ceiling would discount naira cash flows
    # at a rate that carries 23% inflation while growing them at 8%, which undervalues the company by construction.
    g_term = max(0.02, rf_local - 0.01) if local else 0.025
    sector = ((profile.get("identity") or {}).get("sector") or (profile.get("identity") or {}).get("industry"))
    yrs = 5
    end_growth = max(g_term, min(cagr, g_term + 0.04))

    # Discount rate: peers first, then the sector table.
    price = (profile.get("market") or {}).get("price")
    shares = (profile.get("market") or {}).get("shares_outstanding") or base.get("_shares")
    if not shares and price and (profile.get("market") or {}).get("market_cap"):
        shares = profile["market"]["market_cap"] / price
    shares_derived = False
    if not shares:
        # Neither the profile nor the exchange gives a share count: attributable profit over basic earnings per share.
        eps_b, ni_b = base.get("_eps"), base.get("net_income")
        nci_b = base.get("_minority_interest") or base.get("_minority_profit_share") or 0.0
        if eps_b and eps_b > 0 and ni_b and ni_b - nci_b > 0:
            shares = round((ni_b - nci_b) / eps_b)
            shares_derived = True
            assumptions["shares_basic"] = {"basis": "Derived from earnings per share", "source": source,
                                           "detail": f"Profit attributable to owners {ni_b - nci_b:,.0f} over basic EPS {eps_b:g}; "
                                                     "rounded EPS makes this approximate, so check the filing's share count"}
        else:
            assumptions["shares_basic"] = {"basis": "Placeholder", "detail": "No share count or earnings per share read: enter basic shares in the equity bridge"}
    peer_cap = ev.peer_capital(capital_peers or [], t_stat)
    if peer_cap and peer_cap["betas"] >= 3:
        beta_u = round(peer_cap["median_unlevered_beta"], 3)
        assumptions["unlevered_beta"] = {"basis": f"Peer median of {peer_cap['betas']} measured betas",
                                         "source": "Weekly prices on the peers' exchanges (Dimson, Blume-adjusted)",
                                         "detail": f"Interquartile {peer_cap['q1_unlevered_beta']:.2f} to {peer_cap['q3_unlevered_beta']:.2f}"}
    else:
        beta_u, beta_note = beta_for(sector)
        assumptions["unlevered_beta"] = {"basis": "Sector average", "source": "Global industry betas (approximate)",
                                         "detail": f"{beta_note}; fewer than three peers had a measurable beta"}
    debt_now = base.get("debt") or 0.0
    if peer_cap and peer_cap["structures"] >= 3 and peer_cap["median_debt_weight"] is not None:
        dw = round(min(0.8, peer_cap["median_debt_weight"]), 4)
        assumptions["target_debt_weight"] = {"basis": f"Peer median of {peer_cap['structures']} capital structures",
                                             "source": "Peers' reported debt against market capitalisation",
                                             "detail": f"Debt / (debt + market cap) {dw:.0%}"}
    elif price and shares:
        dw = round(min(0.8, debt_now / (debt_now + price * shares)), 4)
        assumptions["target_debt_weight"] = {"basis": "Company's current structure", "source": source,
                                             "detail": f"Debt {debt_now:,.0f} against market cap {price * shares:,.0f}"}
    else:
        dw = 0.2
        assumptions["target_debt_weight"] = {"basis": "Placeholder", "detail": "No market value or peers: 20% assumed"}
    if coe:
        for key, label in (("risk_free", "US 10-year Treasury yield"), ("erp", "Mature-market equity risk premium"),
                           ("crp", "Country risk premium")):
            assumptions[key] = {"basis": label, "source": coe.get("source") or "Country cost-of-equity build",
                                "detail": f"{country or ''} cost of equity, as of {coe.get('as_of') or 'latest'}"}
    assumptions["terminal_growth"] = {"basis": "Risk-free rate in the model currency, less 1 point" if local else "Long-run dollar growth",
                                      "detail": f"{g_term:.2%}, floored at 2%; tied to the same inflation as the discount rate"}

    # Comparables: P/E and P/B from listed peers; EV/EBITDA and EV/Sales from peers with statements.
    comps = []
    by_name = {}
    for p in peers:
        if p.get("name") and p.get("name") != profile.get("name") and (p.get("pe") or p.get("pb")):
            by_name[p["name"]] = {"name": p.get("name"), "pe": p.get("pe"), "pb": p.get("pb")}
    for p in capital_peers or []:
        if p.get("name") in by_name or p.get("ev_ebitda") or p.get("ev_sales"):
            row = by_name.setdefault(p["name"], {"name": p["name"]})
            for k in ("ev_ebitda", "ev_sales"):
                if p.get(k):
                    row[k] = p[k]
            for k in ("exchange", "symbol", "period", "source"):
                if p.get(k):
                    row[k] = p[k]
    comps = list(by_name.values())[:15]
    ebitda_peers = [c["ev_ebitda"] for c in comps if c.get("ev_ebitda")]
    exit_mult = 6.0
    if len(ebitda_peers) >= 3:
        exit_mult = round(ev._q(ebitda_peers, 0.5), 2)
        assumptions["exit_multiple"] = {"basis": f"Peer median EV/EBITDA ({len(ebitda_peers)} peers)",
                                        "source": "Peers' statements and market capitalisation"}
    else:
        assumptions["exit_multiple"] = {"basis": "Placeholder", "detail": "Fewer than three peers with EV/EBITDA: 6.0x assumed"}
    precedents = [{"name": d.get("target") or d.get("name"), **{k: d[k] for k in ("ev_ebitda", "ev_sales", "date", "buyer", "url", "record") if d.get(k)}}
                  for d in precedent_deals or [] if d.get("ev_ebitda") or d.get("ev_sales")]

    drivers = {"revenue_growth": [round(x, 4) for x in fade(cagr, end_growth, yrs)],
               "gross_margin": [round(gm, 4)] * yrs, "opex_pct": [round(opex_pct, 4)] * yrs,
               "da_pct": [round(da_pct, 4)] * yrs, "capex_pct": [round(capex_pct, 4)] * yrs,
               "dso": [round(days["dso"], 1)] * yrs, "dio": [round(days["dio"], 1)] * yrs, "dpo": [round(days["dpo"], 1)] * yrs,
               "tax_rate": [round(t_eff, 4)] * yrs, "interest_rate_debt": [round(int_rate, 4)] * yrs,
               "interest_rate_cash": [0.0] * yrs, "payout_ratio": [round(payout, 4)] * yrs, "min_cash_pct": [0.02] * yrs}
    # Debt by maturity where the balance sheet splits current from non-current borrowings; leases where reported.
    from src.engines import debt_schedule as ds
    debt_schedule = None
    cur_debt, nc_debt = base.get("_debt_current"), base.get("_debt_noncurrent")
    if cur_debt and nc_debt and base.get("debt"):
        debt_schedule = {"tranches": [
            {"name": "Current borrowings (due within 12 months)", "amount": abs(cur_debt), "rate": round(int_rate, 4),
             "maturity_years": 1, "amortisation": "bullet", "basis": f"Balance sheet, {base['year']}: current liabilities"},
            {"name": "Non-current borrowings", "amount": abs(nc_debt), "rate": round(int_rate, 4), "maturity_years": 4,
             "amortisation": "straight", "basis": "Placeholder term: the maturity profile is in the notes to the accounts"}]}
        assumptions["debt_schedule"] = {"basis": "Balance sheet split; placeholder term for non-current debt", "source": source,
                                        "detail": f"Current {abs(cur_debt):,.0f} repaid in year 1; non-current {abs(nc_debt):,.0f} straight-line over 4 years"}
    leases = None
    if base.get("_lease_liabilities"):
        leases = {"balance": abs(base["_lease_liabilities"]), "rate": round(int_rate, 4), "years": 5,
                  "basis": "Lease liability from the balance sheet; 5-year run-off is a placeholder"}
        assumptions["leases"] = {"basis": "Balance sheet (IFRS 16)", "source": source,
                                 "detail": f"Lease liability {abs(base['_lease_liabilities']):,.0f}, deducted in the equity bridge"}
    ltm = None
    trailing = fin.get("trailing") if isinstance(fin.get("trailing"), dict) else None
    if isinstance(annual, dict) and annual and fin.get("interim"):
        ltm = ds.ltm(annual, fin["interim"])
    if not ltm and trailing and trailing.get("items", {}).get("revenue"):
        ltm = {"period_end": trailing.get("period"), "items": trailing["items"],
               "basis": "Trailing twelve months as reported", "source": trailing.get("source") or source}
    base_end = str((fin.get("period") or {}).get("end") or (max(annual) if isinstance(annual, dict) and annual else f"{base['year']}-12-31"))[:10]
    if ltm and str(ltm.get("period_end") or "") <= base_end:        # no later than the last financial year: adds nothing
        ltm = None
    if ltm:
        notes.append(f"Trailing twelve months to {ltm['period_end']}: revenue {ltm['items']['revenue']:,.0f} ({ltm.get('basis')}).")

    # Spreads for the simulation and the scenarios: the company's own dispersion where four years allow it.
    import statistics
    revs = [(h["year"], h["revenue"]) for h in hist]
    g_obs = [b / a - 1 for (ya, a), (yb, b) in zip(revs, revs[1:]) if a > 0 and yb - ya == 1]
    m_obs = [1 - (h.get("cogs", 0.0) + h["opex"]) / h["revenue"] for h in hist if "opex" in h and h["revenue"] > 0]

    def spread(obs: list[float], default: float, floor: float, cap: float, need: int) -> tuple[float, bool]:
        if len(obs) >= need:
            return round(min(cap, max(floor, statistics.stdev(obs))), 4), True
        return default, False
    g_sd, g_meas = spread(g_obs, 0.03, 0.01, 0.15, 3)
    m_sd, m_meas = spread(m_obs, 0.02, 0.005, 0.10, 4)
    w_sd = round(max(0.005, 0.25 * (coe or {}).get("country_premium", 0.0)), 4)
    mc_spec = {"runs": 1000, "seed": 7, "growth_sd": g_sd, "margin_sd": m_sd, "wacc_sd": w_sd, "terminal_sd": 0.005}
    sd_defaults = [n for n, ok in (("growth", g_meas), ("margin", m_meas)) if not ok]
    if sd_defaults:
        assumptions["monte_carlo_spreads"] = {"basis": "Placeholder", "detail": f"Default {' and '.join(sd_defaults)} spread: "
                                              f"{len(hist)} filed year(s) are too few to measure it (four are needed)"}
    spread_note = (f"Simulation and scenario spreads: growth {g_sd:.1%} ({'measured from ' + str(len(g_obs)) + ' annual changes' if g_meas else 'default, history too short'}), "
                   f"margin {m_sd:.1%} ({'measured from ' + str(len(m_obs)) + ' years' if m_meas else 'default, history too short'}), "
                   f"WACC {w_sd:.1%} (a quarter of the country risk premium, minimum 0.5%), terminal growth 0.5%. "
                   "Shocks are correlated (growth with margin +0.4, with WACC -0.3; all editable). Bear and bull are the 10th and "
                   "90th percentiles of these spreads, weighted 30, 40 and 30.")
    placeholders = sorted(k for k, a in assumptions.items() if a.get("basis") == "Placeholder")
    notes.append(f"Historicals from {source}: {len(hist)} year(s), {hist[0]['year']} to {hist[-1]['year']}.")
    if any(d.get("scanned") for d in (fin.get("documents") or []) if isinstance(d, dict)):
        notes.append("The balance sheet was a scanned picture and was read by OCR. Its totals tie (assets equal liabilities plus equity "
                     "in both years) and a line that looked misread was left out, but check the line items against the filing.")
    notes.append(f"Drivers are the company's own averages over {span_txt} where its statements give the lines; "
                 f"revenue growth starts at the historical compound rate ({cagr:.1%}) and fades to {end_growth:.1%}.")
    if placeholders:
        notes.append("Placeholders to replace: " + ", ".join(placeholders) + ".")
    notes.append(f"Unlevered beta {beta_u:.2f}: {assumptions['unlevered_beta']['basis']}.")
    notes.append(spread_note)
    if shares_derived:
        notes.append("Basic shares were derived from earnings per share, not read from a share register: check the filing.")
    if base.get("debt") is None and base.get("interest_expense"):
        notes.append("Borrowings were not read from the statements: enter debt in the equity bridge before relying on the equity value.")
        if "bridge_debt" not in assumptions:
            placeholders = sorted(set(placeholders) | {"bridge_debt"})
    if minority_in_equity and not base.get("_minority_interest"):
        notes.append("The statements' only minority line is the profit attributed to minorities, and total equity already includes "
                     "them, so no minority interest is deducted in the equity bridge: enter the balance sheet figure if you have it.")
    elif base.get("_minority_interest"):
        notes.append("Minority interest is the first line the statements name so, which is often the profit attributable to minorities: "
                     "replace it with the balance sheet figure if they differ.")
    if ebitda_peers:
        notes.append(f"{len(ebitda_peers)} peer(s) have EV/EBITDA from their statements.")
    raw = {
        "company": profile.get("name"), "currency": currency, "sector": sector, "years": yrs,
        "valuation_date": (today or date.today()).isoformat(),
        "base_period_end": str((fin.get("period") or {}).get("end") or f"{base['year']}-12-31")[:10],
        "historicals": [{k: v for k, v in h.items() if not k.startswith("_")} for h in hist],
        "historicals_estimated": {str(y): v for y, v in estimated.items() if v},
        "historicals_reported": {str(y): v for y, v in reported.items()},
        "drivers": drivers, "assumptions": assumptions,
        "capital": {"basis": "local" if local else "usd", "risk_free": (coe or {}).get("risk_free_usd", 0.042),
                    "erp": (coe or {}).get("mature_equity_premium", 0.046), "crp": (coe or {}).get("country_premium", 0.0),
                    "lambda": 1.0, "unlevered_beta": beta_u, "target_debt_weight": dw, "marginal_tax": t_stat,
                    "country_default_spread": round((coe or {}).get("country_premium", 0.0) / 1.4, 4),
                    "local_inflation": infl if local else None, "us_inflation": (coe or {}).get("us_inflation", 0.025)},
        "terminal": {"method": "gordon", "growth": round(g_term, 4), "ronic": None, "exit_multiple": exit_mult},
        "monte_carlo": mc_spec, "scenarios": swanson_scenarios(mc_spec),
        "bridge": {"shares_basic": shares, "price": price, "cash": base.get("cash"), "debt": base.get("debt"),
                   **({"minority_interest": abs(base["_minority_interest"])} if base.get("_minority_interest") else {})},
        "comps": comps, "precedents": precedents, "capital_peers": capital_peers or [],
        "precedent_deals": precedent_deals or [], "usd_rate": 1.0 if currency == "USD" else usd_rate,
        **({"debt_schedule": debt_schedule} if debt_schedule else {}), **({"leases": leases} if leases else {}),
        **({"ltm": ltm} if ltm else {}),
    }
    return {"inputs": raw, "notes": notes, "placeholders": placeholders}


def _hist_row(h: dict) -> dict:
    """A seeded historical row with every line the metrics read, zero where absent."""
    row = {k: 0.0 for k in HIST_KEYS}
    row.update({k: v for k, v in h.items() if not k.startswith("_")})
    return row
