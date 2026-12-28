"""Funding gap scan: where open solicitations for capital outnumber completed deals, by country and sector.

Two kinds of stored record are compared over the same window:
  * open solicitations: a government, company or arranger seeking investors, partners or bids (opportunity records,
    which never count in deal totals);
  * completed deals: transactions found in the same sources.

This is a count of what the sources reported, not a measure of market-wide demand or supply, and the output says so.
Rules that keep it honest:
  * a missing amount is unknown, never zero, and a total is shown only from the amounts that are known, with how many
    records had one;
  * one very large solicitation can dominate a sum, so the share of the largest record is reported beside it;
  * a dollar comparison appears only when both sides have known amounts;
  * both sides are counted over the same period: the window opens no earlier than the first stored solicitation,
    because solicitations have only been collected since then and completed deals reach further back;
  * excluded and merged records are ignored, and every row lists the records behind it.
"""
from __future__ import annotations

from collections import defaultdict
from datetime import date, timedelta
from typing import Iterable, Optional

from src.data import africa_countries
from src.engines import deals as deals_mod

WINDOW_DAYS = 365
MIN_VALID_DAY = date(2000, 1, 1)    # earlier dates are placeholders (an undated record is stored as 1970-01-01)
DOMINANT_SHARE = 0.6        # one record above this share of the known sought total is flagged

SIGNAL_NONE = "Open solicitations, no completed deal in the window"
SIGNAL_MORE = "More open solicitations than completed deals"
SIGNAL_COVERED = "Completed deals match or exceed open solicitations"
_RANK = {SIGNAL_NONE: 0, SIGNAL_MORE: 1, SIGNAL_COVERED: 2}

BASIS = ("Counts of solicitations and completed deals found in the platform's sources over the same window. "
         "It is not market-wide demand or supply. An amount that was not reported is unknown, not zero. Amounts "
         "sought are headline targets and can overlap, so a sum is an upper bound on what was asked, not a total.")


def _live(d: dict) -> bool:
    return not d.get("excluded") and not d.get("merged_into")


def _day(d: dict) -> Optional[date]:
    """The record's date, or None when it has none or only a placeholder before 2000."""
    raw = d.get("announced") or d.get("date")
    try:
        day = date.fromisoformat(str(raw)[:10])
    except ValueError:
        return None
    return day if day >= MIN_VALID_DAY else None


def _num(v) -> Optional[float]:
    try:
        n = float(v)
    except (TypeError, ValueError):
        return None
    return n if n > 0 else None


def _buyers(d: dict) -> set[str]:
    names = [d.get("buyer")] + list(d.get("investors") or [])
    return {deals_mod.normalise_name(str(n)) for n in names if n and str(n).strip()}


def _urls(d: dict) -> list[str]:
    out = []
    for s in d.get("sources") or []:
        url = s.get("url") if isinstance(s, dict) else s
        if isinstance(url, str) and url.startswith("http"):
            out.append(url)
    return out


def _cell(d: dict) -> Optional[tuple[str, str]]:
    country, sector = d.get("country"), d.get("sector")
    if not country or not sector:
        return None
    return str(country).upper(), str(sector)


def window_start(records: Iterable[dict], today: date, window_days: int = WINDOW_DAYS) -> date:
    """The first day both sides can be compared from: the window's start, or the first stored solicitation if later."""
    earliest = today - timedelta(days=window_days)
    firsts = [x for x in (_day(d) for d in records if _live(d) and deals_mod.is_investment_opportunity(d)) if x]
    return max(earliest, min(firsts)) if firsts else earliest


def summarise(records: Iterable[dict], today: Optional[date] = None, window_days: int = WINDOW_DAYS) -> dict:
    """The period compared, how many solicitations could not be placed in a country and sector, and how many have no
    usable date (left out of the comparison)."""
    today = today or date.today()
    live = [d for d in records if _live(d)]
    since = window_start(live, today, window_days)
    all_ops = [d for d in live if deals_mod.is_investment_opportunity(d)]
    ops = [d for d in all_ops if (_day(d) or date.min) >= since]
    return {"from": since.isoformat(), "to": today.isoformat(), "days": (today - since).days,
            "open_solicitations": len(ops), "unplaced": sum(1 for d in ops if _cell(d) is None),
            "undated": sum(1 for d in all_ops if _day(d) is None)}


def supply_table(completed: Iterable[dict]) -> dict[tuple[str, str], dict]:
    """Completed deals counted by cell: {(country, sector): {"deals", "with_amount", "usd", "buyers"}}. A store too
    large to load can count these in the database and pass the same shape to scan(supply=...)."""
    out: dict[tuple[str, str], dict] = {}
    for d in completed:
        cell = _cell(d)
        if cell is None:
            continue
        t = out.setdefault(cell, {"deals": 0, "with_amount": 0, "usd": None, "buyers": set()})
        t["deals"] += 1
        amount = _num(d.get("amount_usd"))
        if amount:
            t["with_amount"] += 1
            t["usd"] = (t["usd"] or 0) + amount
        t["buyers"] |= _buyers(d)
    return out


def scan(records: Iterable[dict], today: Optional[date] = None, window_days: int = WINDOW_DAYS,
         min_open: int = 1, supply: Optional[dict] = None) -> list[dict]:
    """One row per country and sector that has at least `min_open` open solicitations in the window. `supply`, when
    given, replaces the completed deals found in `records` (same period and rules, counted elsewhere)."""
    today = today or date.today()
    records = [d for d in records if _live(d)]
    since = window_start(records, today, window_days)
    opens: dict[tuple[str, str], list[dict]] = defaultdict(list)
    done: list[dict] = []
    for d in records:
        cell, day = _cell(d), _day(d)
        if cell is None or day is None or not (since <= day <= today):
            continue
        if deals_mod.is_investment_opportunity(d):
            opens[cell].append(d)
        elif d.get("deal_type"):
            done.append(d)
    supply = supply_table(done) if supply is None else supply
    rows = []
    for cell, ops in opens.items():
        if len(ops) < min_open:
            continue
        made = supply.get(cell) or {"deals": 0, "with_amount": 0, "usd": None, "buyers": set()}
        sought = [a for a in (_num(o.get("amount_sought_usd")) for o in ops) if a]
        sought_total = sum(sought) if sought else None
        paid_total, n_paid = made["usd"], made["with_amount"]
        n_open, n_done = len(ops), made["deals"]
        signal = SIGNAL_NONE if n_done == 0 else SIGNAL_MORE if n_open > n_done else SIGNAL_COVERED
        largest = max(sought) / sought_total if sought_total else None
        notes = []
        if largest is not None and len(sought) > 1 and largest > DOMINANT_SHARE:
            notes.append(f"One solicitation is {largest:.0%} of the known amount sought.")
        if len(sought) < n_open:
            notes.append(f"{n_open - len(sought)} of {n_open} solicitations state no amount.")
        if n_done and n_paid < n_done:
            notes.append(f"{n_done - n_paid} of {n_done} completed deals state no amount.")
        c = africa_countries.get(cell[0])
        rows.append({
            "country": cell[0], "country_name": c.name if c else cell[0], "sector": cell[1],
            "open_solicitations": n_open, "open_with_amount": len(sought), "sought_usd": sought_total,
            "largest_share_of_sought": round(largest, 2) if largest is not None else None,
            "completed_deals": n_done, "completed_with_amount": n_paid, "completed_usd": paid_total,
            "distinct_buyers": len(made["buyers"]) if isinstance(made["buyers"], (set, frozenset, list)) else int(made["buyers"]),
            "sought_to_completed": round(sought_total / paid_total, 2) if sought_total and paid_total else None,
            "signal": signal, "notes": notes,
            "opportunity_ids": sorted(str(o.get("id")) for o in ops if o.get("id")),
            "sources": sorted({u for o in ops for u in _urls(o)}),
            "basis": BASIS,
        })
    rows.sort(key=lambda r: (_RANK[r["signal"]], -r["open_solicitations"], -(r["sought_usd"] or 0), r["country"], r["sector"]))
    return rows


def to_csv_rows(rows: list[dict]) -> list[list]:
    head = ["country", "sector", "open_solicitations", "open_with_amount", "sought_usd", "completed_deals",
            "completed_with_amount", "completed_usd", "distinct_buyers", "signal", "notes"]
    return [head] + [[r["country_name"], r["sector"], r["open_solicitations"], r["open_with_amount"],
                      "" if r["sought_usd"] is None else round(r["sought_usd"]), r["completed_deals"],
                      r["completed_with_amount"], "" if r["completed_usd"] is None else round(r["completed_usd"]),
                      r["distinct_buyers"], r["signal"], " ".join(r["notes"])] for r in rows]
