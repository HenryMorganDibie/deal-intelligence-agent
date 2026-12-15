"""
The NGX week in review: what the Nigerian Exchange did over the last five trading days and which deals touched the
companies that moved. Built only from stored figures (the exchange's daily closes, All-Share Index levels, the latest
quotes and the deal records); nothing is written by a language model.

Weekly moves come from the exchange's own closing prices. NGX limits a share to 10% a day, so a week's move beyond
+65% or -45% cannot be trading alone: it is a share reconstruction, a bonus or a bad print, and is listed for checking
instead of in the movers.

A deal is attached to a listed company only when its target, buyer or seller has the same name as the company once
generic words (plc, group, holdings, nigeria) are dropped. A group name that fits several listings, such as "Dangote",
attaches to none: a missed link is better than a wrong one.
"""
from __future__ import annotations

import re
from datetime import date
from typing import Optional

WINDOW_DAYS = 5
MIN_MCAP_USD = 5e6
SUSPECT_UP = 0.65
SUSPECT_DOWN = -0.45
TOP = 5
GENERIC = {"plc", "group", "holdings", "holding", "company", "co", "limited", "ltd", "nigeria", "nig", "the", "of", "and"}
ORDINARY = (None, "ordinary", "share_class")
NOTE = ("Weekly moves are calculated from the exchange's closing prices over the last five trading days. Sector "
        "figures are weighted by market value and are our calculation, not official sector indices. Contribution "
        "is a company's share of listed value times its weekly move.")


def normalise(name: Optional[str]) -> str:
    tokens = re.findall(r"[a-z0-9]+", (name or "").lower().replace("&", " and "))
    return " ".join(t for t in tokens if t not in GENERIC)


def _trading_days(closes: list[dict]) -> list[str]:
    counts: dict[str, int] = {}
    for c in closes:
        counts[c["day"]] = counts.get(c["day"], 0) + 1
    if not counts:
        return []
    floor = max(20, int(max(counts.values()) * 0.5))      # a day with a handful of prices is a partial capture
    return sorted(d for d, n in counts.items() if n >= floor)


def _level_on(levels: list[tuple[str, float]], day: str) -> Optional[float]:
    best = None
    for d, v in levels:
        if d > day:
            break
        best = v
    return best


def _ret(a: Optional[float], b: Optional[float]) -> Optional[float]:
    return round(b / a - 1, 6) if a and b else None


def link_deals(deals: list[dict], listed: list[dict]) -> list[dict]:
    """Each deal with the listed companies its parties name, matched exactly after generic words are dropped."""
    index: dict[str, list[dict]] = {}
    for q in listed:
        key = normalise(q.get("name"))
        if key:
            index.setdefault(key, []).append(q)
    out = []
    for d in deals:
        roles = [(r, d.get(r)) for r in ("target", "buyer", "seller")]
        hits = []
        for role, party in roles:
            matches = index.get(normalise(party)) if party else None
            if matches and len(matches) == 1:
                hits.append({"role": role, "symbol": matches[0]["symbol"], "name": matches[0]["name"]})
        if hits:
            out.append({**d, "listed": hits})
    return out


def _slim_source(s: dict) -> dict:
    return {"url": s.get("url"), "publisher": s.get("publisher"), "title": s.get("title"), "date": s.get("date")}


def build(data: dict, quotes: list[dict], today: Optional[date] = None) -> dict:
    """data: {"closes": [{symbol, day, close}], "indices": [{date, level}], "deals": [...]};
    quotes: the enriched NGX quote rows (name, sector, mcap, mcap_usd, stale, security...)."""
    days = _trading_days(data.get("closes") or [])
    if len(days) < 2:
        return {"available": False, "reason": "Not enough daily closes stored to measure a week.", "note": NOTE}
    window = days[-WINDOW_DAYS:]
    base = days[-WINDOW_DAYS - 1] if len(days) > WINDOW_DAYS else None
    start = base or window[0]
    end = window[-1]

    by_symbol: dict[str, dict[str, float]] = {}
    for c in data["closes"]:
        if c.get("close"):
            by_symbol.setdefault(c["symbol"], {})[c["day"]] = float(c["close"])
    info = {q["symbol"]: q for q in quotes}

    rows, flagged = [], []
    for sym, series in by_symbol.items():
        q = info.get(sym)
        if not q or q.get("stale") or q.get("secondary_of") or q.get("security") not in ORDINARY:
            continue
        r = _ret(series.get(start), series.get(end))
        if r is None:
            continue
        row = {"symbol": sym, "name": q.get("name"), "sector": q.get("sector"), "weekly": r, "close": series[end],
               "mcap": q.get("mcap"), "mcap_usd": q.get("mcap_usd")}
        if r > SUSPECT_UP or r < SUSPECT_DOWN:
            flagged.append({k: row[k] for k in ("symbol", "name", "weekly", "close")})
            continue
        rows.append(row)

    tradable = [r for r in rows if (r["mcap_usd"] or 0) >= MIN_MCAP_USD]
    up = sorted((r for r in tradable if r["weekly"] > 0), key=lambda r: -r["weekly"])
    down = sorted((r for r in tradable if r["weekly"] < 0), key=lambda r: r["weekly"])
    slim = lambda r: {k: r[k] for k in ("symbol", "name", "sector", "weekly", "close", "mcap_usd")}      # noqa: E731

    total_cap = sum(r["mcap"] or 0 for r in rows)
    for r in rows:
        r["contribution"] = round((r["mcap"] / total_cap) * r["weekly"], 6) if total_cap and r["mcap"] else None
    contrib = [r for r in rows if r["contribution"] is not None]
    pushed = sorted((r for r in contrib if r["contribution"] > 0), key=lambda r: -r["contribution"])[:TOP]
    pulled = sorted((r for r in contrib if r["contribution"] < 0), key=lambda r: r["contribution"])[:TOP]
    contribution = lambda r: {**slim(r), "contribution": r["contribution"]}                          # noqa: E731

    from src.engines.markets import _sector
    sectors: dict[str, list[dict]] = {}
    for r in rows:
        s = _sector(r.get("sector"))
        if s and r["mcap"]:
            sectors.setdefault(s, []).append(r)
    sector_rows = []
    for s, rs in sectors.items():
        cap = sum(r["mcap"] for r in rs)
        sector_rows.append({"sector": s, "shares": len(rs), "weekly": round(sum(r["weekly"] * r["mcap"] for r in rs) / cap, 6),
                            "share_of_cap": round(cap / total_cap, 4) if total_cap else None})
    sector_rows.sort(key=lambda x: -x["weekly"])

    levels = sorted((str(i["date"])[:10], float(i["level"])) for i in data.get("indices") or [] if i.get("level"))
    asi = None
    if levels:
        end_level, start_level = _level_on(levels, end), _level_on(levels, start)
        prev_base = days[-2 * WINDOW_DAYS - 1] if len(days) > 2 * WINDOW_DAYS else None
        prev_level = _level_on(levels, prev_base) if prev_base else None
        daily = [(d, _ret(_level_on(levels, days[i - 1]), _level_on(levels, d))) for i, d in enumerate(days) if d in window and i > 0]
        daily = [(d, v) for d, v in daily if v is not None]
        asi = {"level": end_level, "weekly": _ret(start_level, end_level),
               "previous_week": _ret(prev_level, start_level) if prev_level else None,
               "best_day": max(daily, key=lambda x: x[1]) if daily else None,
               "worst_day": min(daily, key=lambda x: x[1]) if daily else None}

    week_deals = [d for d in data.get("deals") or [] if str(d.get("announced"))[:10] >= window[0]]
    for d in week_deals:
        d["sources"] = [_slim_source(s) for s in (d.get("sources") or [])[:2]]
    weekly = {r["symbol"]: r["weekly"] for r in rows}
    linked = link_deals(week_deals, [info[s] for s in by_symbol if s in info])
    for d in linked:
        for h in d["listed"]:
            h["weekly"] = weekly.get(h["symbol"])
    linked.sort(key=lambda d: -max(abs(h.get("weekly") or 0) for h in d["listed"]))

    return {
        "available": True, "from": start, "to": end, "days": len(window), "has_prior_close": base is not None,
        "asi": asi,
        "breadth": {"up": sum(1 for r in rows if r["weekly"] > 0), "down": sum(1 for r in rows if r["weekly"] < 0),
                    "flat": sum(1 for r in rows if r["weekly"] == 0)},
        "gainers": [slim(r) for r in up[:TOP]], "losers": [slim(r) for r in down[:TOP]],
        "pushed_index_up": [contribution(r) for r in pushed], "pulled_index_down": [contribution(r) for r in pulled],
        "sectors": sector_rows, "flagged": flagged,
        "deals": {"listed": linked[:12], "this_week": len(week_deals), "linked_count": len(linked)},
        "note": NOTE,
    }


def _p(v: Optional[float], digits: int = 1) -> str:
    return "n/a" if v is None else f"{'+' if v > 0 else ''}{v * 100:.{digits}f}%"


def summary_text(week: dict) -> str:
    """A plain-text recap to paste into a post or note. Facts only; the reader adds the view."""
    if not week.get("available"):
        return ""
    lines = [f"NGX week in review, {week['from']} to {week['to']} ({week['days']} trading days)"]
    a = week.get("asi")
    if a and a.get("weekly") is not None:
        lines.append(f"All-Share Index {a['level']:,.2f}, {_p(a['weekly'], 2)} on the week"
                     + (f" (previous week {_p(a['previous_week'], 2)})" if a.get("previous_week") is not None else "") + ".")
    b = week["breadth"]
    lines.append(f"Breadth: {b['up']} up, {b['down']} down, {b['flat']} unchanged.")
    if week["gainers"]:
        lines.append("Top gainers: " + "; ".join(f"{g['name']} {_p(g['weekly'])}" for g in week["gainers"]) + ".")
    if week["losers"]:
        lines.append("Top losers: " + "; ".join(f"{g['name']} {_p(g['weekly'])}" for g in week["losers"]) + ".")
    if week["sectors"]:
        lines.append("Sectors: " + "; ".join(f"{s['sector']} {_p(s['weekly'])}" for s in week["sectors"]) + " (calculated, not official indices).")
    if week["pushed_index_up"]:
        lines.append("Most added to the market's move: " + "; ".join(f"{c['name']} {_p(c['contribution'], 2)}" for c in week["pushed_index_up"][:3]) + ".")
    if week["pulled_index_down"]:
        lines.append("Most took from it: " + "; ".join(f"{c['name']} {_p(c['contribution'], 2)}" for c in week["pulled_index_down"][:3]) + ".")
    for d in week["deals"]["listed"][:5]:
        who = ", ".join(f"{h['name']} ({h['role']}, {_p(h.get('weekly'))} on the week)" for h in d["listed"])
        lines.append(f"Deal: {d['headline']} [{who}]" + (f" Source: {d['sources'][0]['url']}" if d.get("sources") and d["sources"][0].get("url") else ""))
    if week["flagged"]:
        lines.append("Check before quoting (price moved more than the daily limit allows, possible corporate action): "
                     + "; ".join(f"{f['name']} {_p(f['weekly'], 0)}" for f in week["flagged"]) + ".")
    lines.append("Source: Deal Intelligence, calculated from NGX closing prices. deal-intelligence.app")
    return "\n".join(lines)
