"""NGX's official index values, read from the exchange's own Daily Official List.

NGX publishes one PDF for every trading day in its public document library:
    https://doclib.ngxgroup.com/DownloadsContent/COVERPAGE%20FOR%20DD-MM-YYYY.pdf
Each file carries the All Share Index with market capitalisation and the closes of every NGX index (the five
sector indices Banking, Insurance, Consumer Goods, Oil/Gas and Industrial, plus NGX 30, Main Board, Premium, Pension,
Lotus Islamic and others) for the last five trading days, so two files cover two weeks.

The All Share Index in the file was checked against the exchange's market snapshot API (14 December 2026: 225,958.05
in the file, 226,023.84 live on 15 December). Nothing here is estimated: every figure is a number NGX printed.
"""
from __future__ import annotations

import logging
import re
from datetime import date, datetime, timedelta
from typing import Callable, Optional

log = logging.getLogger(__name__)

LIBRARY = "https://doclib.ngxgroup.com/DownloadsContent/COVERPAGE%20FOR%20{dd}-{mm}-{yyyy}.pdf"
SOURCE = "NGX Daily Official List"

SECTOR_INDICES = {
    "NGXBNK": "Banking", "NGXINS": "Insurance", "NGXCNSMRGDS": "Consumer goods",
    "NGXOILGAS": "Oil and gas", "NGXINDUSTR": "Industrial",
}
STALE_AFTER_DAYS = 4

_DATE = r"\d\d/\d\d/\d{4}"
_HEADER = re.compile(rf"^\s*(?:Symbol\s+Description\s+)?((?:{_DATE}\s*){{2,}})$")
_ASI = re.compile(rf"^\s*(?:Mon|Tues|Wednes|Thurs|Fri)day\s+({_DATE})\s+([\d,]+\.\d+)\s+([\d,]+\.\d+)\s*$")
_ROW = re.compile(r"^\s*(NGX[A-Z0-9]+)\s+(.+?)\s+((?:[\d,]+\.\d+\s*)+)$")
_PRINT = re.compile(rf"Daily Official List For ({_DATE})")


def _day(text: str) -> str:
    d, m, y = text.split("/")
    return f"{y}-{m}-{d}"


def _num(text: str) -> float:
    return float(text.replace(",", ""))


def parse_coverpage(text: str) -> dict:
    """{"list_date", "asi": {day: level}, "cap": {day: naira}, "indices": {symbol: {"name", "values": {day: close}}}}
    from the text of one Daily Official List. Raises ValueError when the file is not one."""
    printed = _PRINT.search(text or "")
    if not printed:
        raise ValueError("not an NGX Daily Official List")
    out: dict = {"list_date": _day(printed.group(1)), "asi": {}, "cap": {}, "indices": {}}
    dates: list[str] = []
    for line in text.splitlines():
        asi = _ASI.match(line)
        if asi:
            day = _day(asi.group(1))
            out["cap"][day] = _num(asi.group(2))
            out["asi"][day] = _num(asi.group(3))
            continue
        header = _HEADER.match(line)
        if header:
            dates = [_day(d) for d in header.group(1).split()]
            continue
        row = _ROW.match(line)
        if row and dates:
            values = row.group(3).split()
            if len(values) != len(dates):
                continue
            out["indices"][row.group(1)] = {"name": row.group(2).strip(),
                                            "values": {d: _num(v) for d, v in zip(dates, values)}}
    if not out["asi"] or not out["indices"]:
        raise ValueError("the Daily Official List had no index table")
    return out


def merge(pages: list[dict]) -> dict:
    """One series per index from several files; where two files give the same day the later-printed file wins."""
    merged: dict = {"asi": {}, "cap": {}, "indices": {}}
    for page in sorted(pages, key=lambda p: p["list_date"]):
        merged["asi"].update(page["asi"])
        merged["cap"].update(page["cap"])
        for sym, ix in page["indices"].items():
            slot = merged["indices"].setdefault(sym, {"name": ix["name"], "values": {}})
            slot["name"] = ix["name"]
            slot["values"].update(ix["values"])
    return merged


def fetch(get: Callable[[str], Optional[bytes]], pdf_text: Callable[[bytes], str], today: date,
          pages: int = 2, lookback: int = 21) -> dict:
    """Fetch the latest `pages` lists, walking back from `today` over days with no file (weekends, holidays).
    Each file spans five trading days, so the next page is looked for five trading days before the last one found."""
    found: list[dict] = []
    day = today
    floor = today - timedelta(days=lookback)
    while day >= floor and len(found) < pages:
        if day.weekday() < 5:
            url = LIBRARY.format(dd=f"{day.day:02d}", mm=f"{day.month:02d}", yyyy=day.year)
            try:
                data = get(url)
                page = parse_coverpage(pdf_text(data)) if data else None
            except Exception as e:
                log.info("NGX cover page %s unreadable: %r", day, e)
                page = None
            if page:
                found.append(page)
                # Jump to the oldest day already covered, so the next file starts a week earlier.
                oldest = min(page["asi"])
                day = datetime.strptime(oldest, "%Y-%m-%d").date()
                continue
        day -= timedelta(days=1)
    return merge(found)


def _chg(new: Optional[float], old: Optional[float]) -> Optional[float]:
    return round((new / old - 1) * 100, 2) if new and old else None


def table(series: dict, today: Optional[date] = None) -> dict:
    """The official index table: latest close, day and five-day change, newest day and age, sector indices first."""
    days = sorted(series.get("asi") or {})
    if not days:
        return {"available": False, "note": "NGX's official index list could not be read."}
    latest = days[-1]
    prev = days[-2] if len(days) > 1 else None
    week_base = days[-6] if len(days) > 5 else None
    today = today or date.today()
    age = (today - datetime.strptime(latest, "%Y-%m-%d").date()).days

    def row(symbol: str, name: str, values: dict) -> dict:
        last = values.get(latest)
        return {"symbol": symbol, "name": name, "level": last,
                "day_pct": _chg(last, values.get(prev)) if prev else None,
                "week_pct": _chg(last, values.get(week_base)) if week_base else None,
                "series": [{"day": d, "close": values[d]} for d in days[-10:] if d in values]}

    sectors, others = [], []
    for sym, ix in series["indices"].items():
        if ix["values"].get(latest) is None:
            continue
        if sym in SECTOR_INDICES:
            r = row(sym, f"{SECTOR_INDICES[sym]}", ix["values"])
            r["official_name"] = ix["name"]
            sectors.append(r)
        else:
            others.append(row(sym, ix["name"], ix["values"]))
    order = list(SECTOR_INDICES)
    sectors.sort(key=lambda r: order.index(r["symbol"]))
    asi = row("ASI", "NGX All Share Index", series["asi"])
    asi["market_cap_ngn"] = (series.get("cap") or {}).get(latest)
    return {"available": True, "as_of": latest, "age_days": age, "stale": age > STALE_AFTER_DAYS, "source": SOURCE,
            "asi": asi, "sectors": sectors, "others": others,
            "note": "Official NGX index closes from the exchange's Daily Official List. Week change is against the "
                    "close five trading days earlier."}
