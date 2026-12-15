"""Fill days missing from the stored daily closes (public.african_prices) from an independent history source.

The daily capture reads an exchange's price list once a day, and a run GitHub drops or starts at the wrong hour leaves
a day out for good, because the list only shows the latest session. A day is filled only when the history source has
a close for at least MIN_SYMBOLS listings on it (so a holiday or a half-captured day is never invented), and only
for listings that have no stored close that day. Each listing is checked on its own before anything is written: its
closes must match ours on at least MIN_OWN_OVERLAP days both have, to within MAX_OWN_GAP on every one of them. A
listing whose history the source gets wrong (sikafinance carried stale prices for three Nairobi listings, which a
check over all listings together did not show) is left out, and so is one with too few days to check. If the source
disagrees with ours overall, nothing is filled.
"""
from __future__ import annotations

from datetime import date
from statistics import median
from typing import Iterable, Optional

MIN_SYMBOLS = 30
MAX_MEDIAN_GAP = 0.005          # the two sources' closes may differ by half a percent at the median
MIN_OVERLAP = 20
MIN_OWN_OVERLAP = 3
MAX_OWN_GAP = 0.01           # every shared day of a listing must agree to within one percent


def plan(stored: dict[str, dict[str, float]], fetched: dict[str, Iterable[tuple[date, float]]],
         market: str, min_symbols: int = MIN_SYMBOLS) -> dict:
    """{rows, days, overlap, median_gap, ok, reason}: rows are save_prices rows for the missing (symbol, day) pairs."""
    points: dict[str, dict[str, float]] = {}
    for sym, pts in fetched.items():
        for d, v in pts:
            if v and v > 0:
                points.setdefault(sym, {})[d.isoformat()] = float(v)
    per_day: dict[str, int] = {}
    for series in points.values():
        for d in series:
            per_day[d] = per_day.get(d, 0) + 1
    trading = {d for d, n in per_day.items() if n >= min_symbols}
    gaps = [abs(v / stored[s][d] - 1) for s, series in points.items() for d, v in series.items()
            if d in stored.get(s, {}) and stored[s][d]]
    gap = round(median(gaps), 6) if gaps else None
    if len(gaps) < MIN_OVERLAP:
        return {"rows": [], "days": [], "overlap": len(gaps), "median_gap": gap, "ok": False,
                "reason": "too few closes in common with the stored history to check the source against it"}
    if gap is not None and gap > MAX_MEDIAN_GAP:
        return {"rows": [], "days": [], "overlap": len(gaps), "median_gap": gap, "ok": False,
                "reason": "the source disagrees with the stored closes, so nothing was filled"}
    trusted, rejected = {}, []
    for s, series in points.items():
        own = [abs(v / stored[s][d] - 1) for d, v in series.items() if stored.get(s, {}).get(d)]
        if len(own) >= MIN_OWN_OVERLAP and max(own) <= MAX_OWN_GAP:
            trusted[s] = series
        else:
            rejected.append(s)
    rows = [{"market": market, "symbol": s, "day": d, "close": v}
            for s, series in sorted(trusted.items()) for d, v in sorted(series.items())
            if d in trading and d not in stored.get(s, {})]
    return {"rows": rows, "days": sorted({r["day"] for r in rows}), "overlap": len(gaps), "median_gap": gap, "ok": True,
            "reason": None, "rejected": sorted(rejected)}


def missing_weekdays(stored_days: Iterable[str], since: date, until: date) -> Optional[list[str]]:
    """Weekdays in [since, until] with no stored close, for the report only."""
    have = set(stored_days)
    out, d = [], since
    while d <= until:
        if d.weekday() < 5 and d.isoformat() not in have:
            out.append(d.isoformat())
        d = date.fromordinal(d.toordinal() + 1)
    return out
