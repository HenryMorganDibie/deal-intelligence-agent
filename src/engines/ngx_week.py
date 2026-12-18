"""
The week in review: what the Nigerian Exchange (NGX) or the Nairobi Securities Exchange (NSE) did over the last five
trading days and which deals touched the companies that moved. Built only from stored figures (the exchange's daily closes, All-Share Index levels, the latest
quotes and the deal records); nothing is written by a language model.

Weekly moves come from the exchange's own closing prices. NGX limits a share to 10% a day, so a week's move beyond
+65% or -45% cannot be trading alone: it is a share reconstruction, a bonus or a bad print, and is listed for checking
instead of in the movers.

A deal is attached to a listed company only when its target, buyer or seller has the same name as the company once
generic words (plc, group, holdings, nigeria, kenya) are dropped. A group name that fits several listings, such as "Dangote",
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
GENERIC = {"plc", "group", "holdings", "holding", "company", "co", "limited", "ltd", "nigeria", "nig", "kenya", "the", "of", "and"}
# A listed company can be named in a deal by its abbreviation or its previous name. The matcher is exact on purpose,
# so each such name is listed here against the name it should match. Entries are normalised names, kept to cases
# checked by hand: CMFC is Critical Minerals Financing Corporation Plc, formerly Deap Capital Management and Trust.
ALIASES = {
    "cmfc": "critical minerals financing",
    "critical minerals financing corporation": "critical minerals financing",
    "critical minerals financing corp": "critical minerals financing",
    "deap capital": "critical minerals financing",
    "deap capital management trust": "critical minerals financing",
}
ORDINARY = (None, "ordinary", "share_class")
MAX_AGE_DAYS = 7          # the newest stored close may be this old (a holiday week) before the review is withheld
# NGX stores a close for every trading day, so its window is the last five stored days. NSE's stored history has gaps,
# so its window is calendar based: the base is the last stored close within CAL_TOLERANCE days of seven days before
# the newest one, and a review that cannot find one is withheld instead of stretched over a longer period.
CAL_TOLERANCE = 3
FULL_SHARE = 0.85          # a day with this share of the busiest day's listings can be the base of a calendar week
MARKETS = {
    "ngx": {"label": "NGX", "name": "Nigerian Exchange", "country": "NG", "adjective": "Nigerian", "index": "All-Share Index",
            "calendar": False, "index_symbol": "^ASI"},
    "nse": {"label": "NSE", "name": "Nairobi Securities Exchange", "country": "KE", "adjective": "Kenyan",
            "index": "NSE All Share Index", "calendar": True, "index_symbol": "^NASI"},
}
# Exchanges with no stored daily-close table: their closes are read from the quote snapshots, one per symbol per market
# date (see the market_week_data function), so the window is calendar based and the index is the snapshot level.
for _key, _label, _name, _country, _adj, _index in (
        ("jse", "JSE", "Johannesburg Stock Exchange", "ZA", "South African", "JSE All Share Index"),
        ("egx", "EGX", "Egyptian Exchange", "EG", "Egyptian", "EGX 30"),
        ("bvc", "BVC", "Casablanca Stock Exchange", "MA", "Moroccan", "MASI"),
        ("brvm", "BRVM", "BRVM regional exchange", "CI,SN,ML,BF,BJ,NE,TG,GW", "West African", "BRVM Composite"),
        ("bvmt", "BVMT", "Bourse de Tunis", "TN", "Tunisian", "TUNINDEX"),
        ("sem", "SEM", "Stock Exchange of Mauritius", "MU", "Mauritian", "SEM ASI"),
        ("gse", "GSE", "Ghana Stock Exchange", "GH", "Ghanaian", "GSE Composite Index")):
    MARKETS[_key] = {"label": _label, "name": _name, "country": _country, "adjective": _adj, "index": _index,
                     "calendar": True, "index_symbol": None, "from_quotes": True}
NOTE = ("Weekly moves are calculated from the exchange's closing prices over the last five trading days. Sector "
        "figures are weighted by market value and are our calculation, not official sector indices. Contribution "
        "is a company's share of listed value times its weekly move.")
NOTE_QUOTES = ("Weekly moves are calculated from each listing's last traded price on the market dates we hold, from the last "
              "date at least a week before the newest one to the newest. A listing that has not traded on the newest date is left "
              "out rather than carried forward. Sector figures are weighted by market value and are our calculation, not official "
              "sector indices. The index level is the one in our daily snapshot and may be estimated from constituent prices. "
              "Contribution is a company's share of listed value times its weekly move.")
NOTE_CALENDAR = ("Weekly moves are calculated from the exchange's closing prices we have stored, from the last close at "
                 "least a week before the newest one to the newest close. Sector figures are weighted by market value and "
                 "are our calculation, not official sector indices. The index level is the published one where we have "
                 "it and otherwise carried forward from the last official close by the value of its shares. Contribution "
                 "is a company's share of listed value times its weekly move.")


def normalise(name: Optional[str]) -> str:
    tokens = re.findall(r"[a-z0-9]+", (name or "").lower().replace("&", " and "))
    key = " ".join(t for t in tokens if t not in GENERIC)
    return ALIASES.get(key, key)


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
        roles = [(r, d.get(r)) for r in ("target", "buyer", "seller", "arranger")]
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


def _window(days: list[str], calendar: bool, full: Optional[set[str]] = None) -> Optional[tuple[list[str], Optional[str]]]:
    """(days in the window, the base day whose close the week is measured from) or None when it cannot be measured.
    `full` is the days that carry nearly every listing: a day filled in from another source can lack some listings
    (Nairobi's Safaricom), and a week measured from such a day would silently leave them out, so it is not a base."""
    if calendar:
        end = date.fromisoformat(days[-1])
        target = end.toordinal() - 7
        bases = [d for d in days[:-1] if target - CAL_TOLERANCE <= date.fromisoformat(d).toordinal() <= target
                 and (full is None or d in full)]
        if not bases:
            return None
        base = bases[-1]
        return [d for d in days if d > base], base
    window = days[-WINDOW_DAYS:]
    return window, (days[-WINDOW_DAYS - 1] if len(days) > WINDOW_DAYS else None)


def _official_daily(closes: list[dict], symbol: Optional[str], days: list[str]) -> list[tuple[str, float]]:
    """Day-on-day moves of the exchange's own index close, from stored closes, and only when the index has a stored
    close for every day of the span: with a day missing, a "day" would span several and the best and worst day would be
    wrong. Empty otherwise."""
    if not symbol:
        return []
    idx = {c["day"]: float(c["close"]) for c in closes if c.get("symbol") == symbol and c.get("close")}
    return _every_day_moves(idx, days)


def _every_day_moves(idx: dict[str, float], days: list[str]) -> list[tuple[str, float]]:
    if len(days) < 2 or any(d not in idx for d in days):
        return []
    return [(d, round(idx[d] / idx[days[i - 1]] - 1, 6)) for i, d in enumerate(days) if i > 0]


def build(data: dict, quotes: list[dict], today: Optional[date] = None, market: str = "ngx") -> dict:
    """data: {"closes": [{symbol, day, close}], "indices": [{date, level}], "deals": [...]};
    quotes: the enriched quote rows of that exchange (name, sector, mcap, mcap_usd, stale, security...)."""
    cfg = MARKETS[market]
    calendar = cfg["calendar"]
    note = NOTE_QUOTES if cfg.get("from_quotes") else (NOTE_CALENDAR if calendar else NOTE)
    today = today or date.today()
    days = _trading_days(data.get("closes") or [])
    if len(days) < 2:
        return {"available": False, "reason": "Not enough daily closes stored to measure a week.", "note": note}
    if (today - date.fromisoformat(days[-1])).days > MAX_AGE_DAYS:
        return {"available": False, "reason": f"The newest stored close is {days[-1]}, too old for a weekly review.", "note": note}
    counts: dict[str, int] = {}
    for c in data["closes"]:
        counts[c["day"]] = counts.get(c["day"], 0) + 1
    full = {d for d in days if counts[d] >= FULL_SHARE * max(counts.values())}
    w = _window(days, calendar, full)
    if not w:
        return {"available": False, "reason": "The stored closes do not include a day about a week before the newest one, "
                                              "so a week cannot be measured honestly yet.", "note": note}
    window, base = w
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
    # The exchange's own index closes, stored under the day they were set, beat the snapshot levels: those are filed
    # under the day they were captured (Nairobi's list is read the next morning) and some are estimates.
    isym = cfg.get("index_symbol")
    official = {c["day"]: float(c["close"]) for c in data["closes"] if isym and c.get("symbol") == isym and c.get("close")}
    if official and end in official and start in official:
        levels = sorted(official.items())
    asi = None
    if levels:
        end_level, start_level = _level_on(levels, end), _level_on(levels, start)
        prev_base = days[-2 * WINDOW_DAYS - 1] if len(days) > 2 * WINDOW_DAYS else None
        prev_level = _level_on(levels, prev_base) if prev_base else None
        daily = [(d, _ret(_level_on(levels, days[i - 1]), _level_on(levels, d))) for i, d in enumerate(days) if d in window and i > 0]
        daily = [(d, v) for d, v in daily if v is not None]
        if calendar:
            span = ([start] if base else []) + window
            if cfg.get("from_quotes"):          # the index level on each market date, named only when every date has one
                daily = _every_day_moves({d: v for d, v in levels}, span)
            else:
                daily = _official_daily(data["closes"], cfg.get("index_symbol"), span)
        latest = [i for i in data.get("indices") or [] if str(i.get("date"))[:10] <= end and i.get("level")]
        latest = max(latest, key=lambda i: str(i["date"])[:10]) if latest else {}
        asi = {"source": latest.get("source"), "estimated": bool(latest.get("estimated")), "level": end_level, "weekly": _ret(start_level, end_level),
               "previous_week": _ret(prev_level, start_level) if prev_level else None,
               "best_day": max(daily, key=lambda x: x[1]) if daily else None,
               "worst_day": min(daily, key=lambda x: x[1]) if daily else None}

    week_deals = [d for d in data.get("deals") or [] if str(d.get("announced"))[:10] >= window[0]]
    for d in week_deals:
        # A publisher's own link before a news aggregator's redirect, which is long and opaque in a pasted recap.
        ranked = sorted(d.get("sources") or [], key=lambda x: "news.google." in str(x.get("url") or ""))
        d["sources"] = [_slim_source(s) for s in ranked[:2]]
    weekly = {r["symbol"]: r["weekly"] for r in rows}
    linked = link_deals(week_deals, [info[s] for s in by_symbol if s in info])
    # The data carries every African deal of the window, so a listed company's deal abroad is found. The home counts
    # stay the exchange's own country; a deal with no country, or in another one, is counted apart. Data from before
    # the country was sent counts as home.
    home = set(MARKETS[market]["country"].split(","))
    is_home = lambda d: d.get("country", next(iter(home))) in home          # noqa: E731
    for d in linked:
        for h in d["listed"]:
            h["weekly"] = weekly.get(h["symbol"])
    linked.sort(key=lambda d: -max(abs(h.get("weekly") or 0) for h in d["listed"]))

    listed_ordinary = [q for q in quotes if not q.get("secondary_of") and q.get("security") in ORDINARY]
    return {
        "available": True, "market": market, "from": start,
        "coverage": {"measured": len(rows) + len(flagged), "listed": len(listed_ordinary)}, "to": end, "days": len(window), "has_prior_close": base is not None,
        "asi": asi,
        "breadth": {"up": sum(1 for r in rows if r["weekly"] > 0), "down": sum(1 for r in rows if r["weekly"] < 0),
                    "flat": sum(1 for r in rows if r["weekly"] == 0)},
        "gainers": [slim(r) for r in up[:TOP]], "losers": [slim(r) for r in down[:TOP]],
        "pushed_index_up": [contribution(r) for r in pushed], "pulled_index_down": [contribution(r) for r in pulled],
        "sectors": sector_rows, "flagged": flagged,
        "deals": {"listed": linked[:12], "this_week": sum(1 for d in week_deals if is_home(d)),
                  "linked_count": sum(1 for d in linked if is_home(d)),
                  "linked_elsewhere": sum(1 for d in linked if not is_home(d))},
        "note": note,
    }


def _p(v: Optional[float], digits: int = 1) -> str:
    if v is None:
        return "n/a"
    r = round(v * 100, digits)
    return f"{'+' if r > 0 else ''}{r:.{digits}f}%" if r else f"{0:.{digits}f}%"


def summary_text(week: dict) -> str:
    """A plain-text recap to paste into a post or note. Facts only; the reader adds the view."""
    if not week.get("available"):
        return ""
    cfg = MARKETS[week.get("market", "ngx")]
    lines = [f"{cfg['label']} week in review, {week['from']} to {week['to']} ({week['days']} closing days)"]
    a = week.get("asi")
    if a and a.get("weekly") is not None:
        lines.append(f"{cfg['index']} {a['level']:,.2f}, {_p(a['weekly'], 2)} on the week"
                     + (f" (previous week {_p(a['previous_week'], 2)})" if a.get("previous_week") is not None else "") + ".")
    if a and a.get("estimated"):
        lines.append("The index level is estimated from constituent prices, not the exchange's own figure.")
    b = week["breadth"]
    lines.append(f"Breadth: {b['up']} up, {b['down']} down, {b['flat']} unchanged.")
    cov = week.get("coverage") or {}
    if cov.get("measured") is not None and cov["measured"] < cov.get("listed", 0):
        lines.append(f"{cov['measured']} of {cov['listed']} listed companies measured; the rest had no price on both dates.")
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
    lines.append(f"Source: Deal Intelligence, calculated from {cfg['label']} closing prices. deal-intelligence.app")
    return "\n".join(lines)
