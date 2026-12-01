"""
Peer betas from stored prices, for markets where few shares trade every day.

The market is an index of every listing on the exchange with a price that week, weighted by current market cap
(a constant-weight approximation of the exchange's cap-weighted index; stored prices carry no history of shares
outstanding). A weekly move beyond ±50% is treated as a data error and left out, on both sides. A share's beta is estimated on weekly returns with one lag and one lead of the
market (Dimson, 1979): thinly traded shares react to market news a week late, and an ordinary regression then
understates their beta. The sum of the three coefficients is the raw beta, shrunk toward 1 (Blume: 0.67 raw + 0.33).

A share is not used when fewer than MIN_WEEKS weeks overlap the index, or when it did not move in more than
MAX_ZERO_SHARE of its weeks (it barely trades, so its price says little about its risk).
"""
from __future__ import annotations

import math
from typing import Optional

MIN_WEEKS = 52
MAX_MOVE = 0.5                # a weekly return beyond this is a data error (an unadjusted split, a mis-keyed close)
PLAUSIBLE = (-0.5, 4.0)       # a measured beta outside this range is rejected as unreliable
MAX_ZERO_SHARE = 0.4
LOOKBACK_WEEKS = 156          # three years of weekly returns, where stored


def _solve(a: list[list[float]], b: list[float]) -> Optional[list[float]]:
    """Gaussian elimination with partial pivoting; None if the system is singular."""
    n = len(b)
    m = [row[:] + [b[i]] for i, row in enumerate(a)]
    for c in range(n):
        p = max(range(c, n), key=lambda r: abs(m[r][c]))
        if abs(m[p][c]) < 1e-14:
            return None
        m[c], m[p] = m[p], m[c]
        for r in range(n):
            if r != c:
                f = m[r][c] / m[c][c]
                m[r] = [x - f * y for x, y in zip(m[r], m[c])]
    return [m[i][n] / m[i][i] for i in range(n)]


def ols(y: list[float], xs: list[list[float]]) -> Optional[tuple[list[float], float]]:
    """Coefficients (intercept first) and R² of y on the columns xs."""
    n, k = len(y), len(xs) + 1
    rows = [[1.0] + [x[i] for x in xs] for i in range(n)]
    xtx = [[sum(r[a] * r[b] for r in rows) for b in range(k)] for a in range(k)]
    xty = [sum(r[a] * y[i] for i, r in enumerate(rows)) for a in range(k)]
    coef = _solve(xtx, xty)
    if coef is None:
        return None
    mean = sum(y) / n
    ss_tot = sum((v - mean) ** 2 for v in y)
    ss_res = sum((y[i] - sum(c * r for c, r in zip(coef, rows[i]))) ** 2 for i in range(n))
    return coef, (1 - ss_res / ss_tot) if ss_tot > 0 else 0.0


def dimson_beta(stock: dict[str, float], market: dict[str, float]) -> dict:
    """Beta of one share's weekly returns against the market's, with one lag and one lead. Keys are week-start dates
    ("YYYY-MM-DD"); a week missing on either side is skipped, along with the weeks either side of it."""
    weeks = sorted(market)
    idx = {w: i for i, w in enumerate(weeks)}
    y, lag, cur, lead = [], [], [], []
    zeros = 0
    for w in sorted(stock):
        i = idx.get(w)
        if i is None or i == 0 or i == len(weeks) - 1 or abs(stock[w]) > MAX_MOVE:
            continue
        y.append(stock[w])
        cur.append(market[w])
        lag.append(market[weeks[i - 1]])
        lead.append(market[weeks[i + 1]])
        zeros += stock[w] == 0
    y, lag, cur, lead = y[-LOOKBACK_WEEKS:], lag[-LOOKBACK_WEEKS:], cur[-LOOKBACK_WEEKS:], lead[-LOOKBACK_WEEKS:]
    n = len(y)
    out: dict = {"weeks": n, "zero_share": (zeros / n) if n else None}
    if n < MIN_WEEKS:
        out["reason"] = f"only {n} weeks of prices overlap the market index (at least {MIN_WEEKS} needed)"
        return out
    if out["zero_share"] > MAX_ZERO_SHARE:
        out["reason"] = f"the price did not move in {out['zero_share']:.0%} of weeks: too thinly traded to measure"
        return out
    fit = ols(y, [lag, cur, lead])
    if fit is None:
        out["reason"] = "the regression could not be solved"
        return out
    coef, r2 = fit
    raw = coef[1] + coef[2] + coef[3]
    if not math.isfinite(raw):
        out["reason"] = "the regression did not converge"
        return out
    if not PLAUSIBLE[0] <= raw <= PLAUSIBLE[1]:
        out["reason"] = f"the measured beta ({raw:.2f}) is outside a plausible range, which points to bad price data"
        return out
    out.update(raw_beta=raw, beta=0.67 * raw + 0.33, r2=r2)
    return out


def market_index(returns_by_symbol: dict[str, dict[str, float]], weights: Optional[dict[str, float]] = None,
                 min_names: int = 8) -> dict[str, float]:
    """Weekly return of the exchange: every listing with a return that week, weighted by `weights` (equal weights
    when none are given), leaving out moves beyond ±50%; only weeks with at least `min_names` listings. The same
    rule the database function applies, kept here for tests and for data loaded another way."""
    by_week: dict[str, list[tuple[float, float]]] = {}
    for sym, series in returns_by_symbol.items():
        wt = 1.0 if weights is None else weights.get(sym, 0.0)
        if wt <= 0:
            continue
        for w, r in series.items():
            if abs(r) <= MAX_MOVE:
                by_week.setdefault(w, []).append((r, wt))
    return {w: sum(r * x for r, x in v) / sum(x for _, x in v) for w, v in by_week.items() if len(v) >= min_names}
