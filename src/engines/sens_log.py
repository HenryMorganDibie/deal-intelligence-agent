"""JSE SENS announcements, captured daily going forward.

The free SENS page (Sharenet's republication) lists the current and previous trading day for the whole
market; deeper history is subscription-only and is not read. A weekday capture after the close appends
each new announcement to an append-only log, so a JSE history builds from the first capture onwards and a
missed day is recovered by the next run's overlap.

Only metadata is kept: date, time, issuer, share code, headline and the link to the announcement. The
announcement text itself is never stored. The log is src/data/sens_announcements.jsonl, written by
scripts/capture_sens.py.

Uses: official confirmation of JSE signals in the backtest (only for dates the log covers, so the absence
of an announcement before capture began is "unknown", never "none"), and recent SENS history for a company.
"""
from __future__ import annotations

import html
import json
import logging
import re
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Optional

import httpx

log = logging.getLogger(__name__)

SENS_FEED = "https://www.sharenet.co.za/sens"      # the old /v3/sens.php address now redirects here
SHARENET_BASE = "https://www.sharenet.co.za"
LOG_PATH = Path(__file__).resolve().parents[1] / "data" / "sens_announcements.jsonl"
_HEADERS = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) deal-intelligence-agent/1.0 (research; SENS headlines)"}

_LINK = re.compile(r'href="(/v3/sens_display\.php\?tdate=(\d{8})(\d{4})\d*&(?:amp;)?seq=(\d+)[^"]*)"')
_NUXT_DATA = re.compile(r'<script[^>]*id="__NUXT_DATA__"[^>]*>(.*?)</script>', re.S)
_SENS_ID = re.compile(r"(\d{8})(\d{3,5})[A-Z]*")
_DAY_SELECT = re.compile(r'<select[^>]*class="[^"]*snp__day[^"]*"[^>]*value="(\d{4}-\d{2}-\d{2})"')
_DAY_OPTION = re.compile(r'<option value="(\d{4}-\d{2}-\d{2})"')
_NEW_LINK = re.compile(r'href="(/sens/(\d{8})(\d{3,5})[A-Z]*)"')
_NEW_TIME = re.compile(r'<td[^>]*class="[^"]*snt__time[^"]*"[^>]*>\s*(\d{1,2}):(\d{2})\s*</td>')
_NEW_CODE = re.compile(r'<a[^>]*class="[^"]*snt__code[^"]*"[^>]*>([^<]*)</a>')
_NEW_COMPANY = re.compile(r'<td[^>]*class="[^"]*snt__company[^"]*"[^>]*>(.*?)</td>', re.S)
_NEW_TITLE = re.compile(r'<th[^>]*class="[^"]*snt__title[^"]*"[^>]*>(.*?)</th>', re.S)
_STAMP = re.compile(r"\d{1,2}:\d{2}\s*-\s*\d{1,2}\s+\w{3}\s+\d{4}")
_LOG: Optional[tuple[Path, list[dict]]] = None

# SENS headlines follow the JSE Listings Requirements' standard wording, which the news classifier (built
# for full sentences) mostly misses. Completed or committed events only: a cautionary announcement means
# talks are under way, and is not the event.
_SENS_EVENTS: dict[str, list[str]] = {
    "m_and_a_activity": [
        r"\b(acquisition|disposal|sale) of\b", r"\bfirm intention\b", r"\bscheme of arrangement\b",
        r"\b(fulfil+ment|waiver) of (all )?(the )?(outstanding )?conditions precedent\b", r"\bimplementation of the scheme\b",
        r"\bmandatory offer\b", r"\bcategory [12] transaction\b", r"\bterms announcement\b", r"\bmerger\b",
        r"\bcompletion of\b", r"\bunconditional\b", r"\btakeover\b",
    ],
    "leadership_change": [
        r"\bdirectorate change", r"\bchanges? (to|in) the board\b",
        r"\b(resignation|retirement|appointment|departure|passing) of\b.{0,40}\b(director|chief|ceo|cfo|chair(man|person)?|"
        r"managing director|executive)", r"\b(ceo|cfo|chief executive|chief financial officer) (succession|transition)\b",
    ],
    "credit_risk": [r"\bdowngrade", r"\b(negative )?(rating )?watch negative\b", r"\boutlook (revised|changed) to negative\b"],
    "distressed_asset": [
        r"\bbusiness rescue\b", r"\b(provisional )?liquidation\b", r"\bsuspension of (the )?(listing|trading)\b",
        r"\bgoing concern\b", r"\binsolven",
    ],
    "debt_restructuring": [
        r"\bdebt restructur", r"\brestructur\w* of (the |its )?(debt|notes|bonds|facilit|loans?)", r"\bstandstill\b",
        r"\b(covenant|payment) (waiver|breach|default)\b", r"\bevent of default\b",
    ],
    # The JSE's equivalent of a Form 4, and the trading statement the Listings Requirements demand when
    # earnings will differ by at least 20% from the prior period.
    "insider_activity": [r"\bdealings?\s+in\s+securities\b", r"\bdealing\s+by\s+(?:a\s+)?(?:director|prescribed\s+officer)"],
    "earnings_surprise": [r"\btrading\s+statement\b"],
    "regulatory_action": [
        r"\b(public )?censure\b", r"\badministrative penalty\b", r"\b(fine|penalty) (imposed|levied)\b",
        r"\bsanction(s|ed) (by|imposed)\b", r"\bregulatory (action|sanction)\b",
    ],
}
_SENS_COMPILED = {t: [re.compile(p, re.I) for p in ps] for t, ps in _SENS_EVENTS.items()}
_NOT_YET = re.compile(r"\bcautionary\b|\bwithdrawal of\b|\btermination of (the )?(discussions|negotiations)\b", re.I)


def classify_headline(headline: str) -> set[str]:
    """Signal types whose completed event a SENS headline announces."""
    text = " ".join((headline or "").split())
    if not text or _NOT_YET.search(text):
        return set()
    return {t for t, ps in _SENS_COMPILED.items() if any(p.search(text) for p in ps)}


def _clean(fragment: str) -> str:
    return " ".join(html.unescape(re.sub(r"<[^>]+>", " ", fragment)).split())


_REF_TAGS = {"ShallowReactive", "Reactive", "Ref", "ShallowRef", "EmptyRef", "EmptyShallowRef"}


def _resolve(arr: list, i: int, depth: int = 0):
    """Read one value out of a Nuxt payload, which stores every value in a flat array and links by index."""
    if i < 0 or i >= len(arr) or depth > 12:
        return None
    v = arr[i]
    if isinstance(v, dict):
        return {k: (_resolve(arr, x, depth + 1) if isinstance(x, int) else x) for k, x in v.items()}
    if isinstance(v, list):
        if len(v) == 2 and v[0] in _REF_TAGS and isinstance(v[1], int):
            return _resolve(arr, v[1], depth + 1)
        return [_resolve(arr, x, depth + 1) if isinstance(x, int) else x for x in v]
    return v


def _sens_page_data(text: str) -> Optional[dict]:
    """The page's own data: the day shown, every announcement on it and the days the page offers. The HTML
    renders only the first 25 rows (the rest sit behind a pager), but this payload carries all of them."""
    m = _NUXT_DATA.search(text)
    if not m:
        return None
    try:
        arr = json.loads(m.group(1))
    except ValueError:
        return None
    for el in arr:                                  # key is "sensPage", or "sensPage:<date>" on a dated page
        if not isinstance(el, dict):
            continue
        for key, ref in el.items():
            if key.split(":")[0] == "sensPage" and isinstance(ref, int):
                page = _resolve(arr, ref)
                if isinstance(page, dict) and isinstance(page.get("items"), list):
                    return page
    return None


def _page_meta(text: str) -> tuple[Optional[str], list[str]]:
    """The day the page shows and the days it offers (newest first)."""
    page = _sens_page_data(text)
    if page and page.get("date"):
        return page["date"], [d for d in (page.get("days") or []) if isinstance(d, str)]
    m = _DAY_SELECT.search(text)
    return (m.group(1) if m else None), _DAY_OPTION.findall(text)


_SHOWING = re.compile(r"of\s+(\d+)\s+announcements")


def _stated_total(text: str) -> Optional[int]:
    """How many announcements the page says it holds (from its data, else its \"Showing 1 to 25 of N\" line)."""
    page = _sens_page_data(text)
    stats = (page or {}).get("stats")
    if isinstance(stats, dict) and isinstance(stats.get("announcements"), int):
        return stats["announcements"]
    m = _SHOWING.search(html.unescape(re.sub(r"<[^>]+>", " ", text)))
    return int(m.group(1)) if m else None


def _parse_payload(text: str) -> list[dict]:
    page = _sens_page_data(text)
    out, seen = [], set()
    for item in (page or {}).get("items", []):
        if not isinstance(item, dict):
            continue
        sid = _SENS_ID.fullmatch(str(item.get("sensId") or ""))
        when = re.match(r"\d{4}-\d{2}-\d{2}[ T](\d{2}:\d{2})", str(item.get("datetime") or ""))
        if not (sid and when):
            continue
        day, seq = sid.groups()
        ident = f"{day}-{int(seq)}"
        if ident in seen:
            continue
        seen.add(ident)
        code = str(item.get("code") or "")
        out.append({"id": ident, "date": f"{day[:4]}-{day[4:6]}-{day[6:]}", "time": when.group(1),
                    "issuer": " ".join(str(item.get("company") or "").split()),
                    "code": code if re.fullmatch(r"[A-Z0-9]{2,8}", code) else None,
                    "headline": " ".join(str(item.get("headline") or "").split()),
                    "url": f"{SHARENET_BASE}/sens/{item['sensId']}"})
    return sorted(out, key=lambda e: (e["date"], e["time"], int(e["id"].split("-")[1])))


def _parse_current_layout(text: str) -> list[dict]:
    """The page as Sharenet now serves it: one table row per announcement, the day taken from the link
    (/sens/<yyyymmdd><sequence><suffix>) and the time, share code, issuer and headline from labelled cells."""
    out, seen = [], set()
    for row in re.findall(r"<tr[^>]*>(.*?)</tr>", text, re.S):
        link, when, title = _NEW_LINK.search(row), _NEW_TIME.search(row), _NEW_TITLE.search(row)
        if not (link and when and title):
            continue
        path, day, seq = link.groups()
        ident = f"{day}-{int(seq)}"
        if ident in seen:
            continue
        seen.add(ident)
        code_m, company_m = _NEW_CODE.search(row), _NEW_COMPANY.search(row)
        code = _clean(code_m.group(1)) if code_m else ""
        out.append({"id": ident, "date": f"{day[:4]}-{day[4:6]}-{day[6:]}",
                    "time": f"{int(when.group(1)):02d}:{when.group(2)}",
                    "issuer": _clean(company_m.group(1)) if company_m else "",
                    "code": code if re.fullmatch(r"[A-Z0-9]{2,8}", code) else None,
                    "headline": _clean(title.group(1)), "url": SHARENET_BASE + path})
    return sorted(out, key=lambda e: (e["date"], e["time"], int(e["id"].split("-")[1])))


def parse_feed(text: str) -> list[dict]:
    """Announcements on one SENS page, oldest first. Reads the current layout, and the earlier one if that is
    what the page still looks like."""
    current = _parse_payload(text) or _parse_current_layout(text)
    if current:
        return current
    out, seen = [], set()
    for row in re.findall(r"<tr[^>]*>(.*?)</tr>", text, re.S):
        link = _LINK.search(row)
        if not link:
            continue
        path, day, hhmm, seq = link.groups()
        ident = f"{day}-{int(seq)}"
        if ident in seen:
            continue
        seen.add(ident)
        cells = " ".join(html.unescape(re.sub(r"<[^>]+>", " ", row)).split())
        parts = _STAMP.split(cells)                 # "<time> - <date> [CODE] <time> - <date> | ISSUER - Headline Price: ..."
        code = parts[1].strip() if len(parts) > 2 and re.fullmatch(r"[A-Z0-9]{2,8}", parts[1].strip()) else None
        after = re.sub(r"\s*Price:.*$", "", parts[-1]).strip(" |")
        issuer, sep, headline = after.partition(" - ")
        if code and issuer.startswith(code + " "):
            issuer = issuer[len(code) + 1:]
        out.append({"id": ident, "date": f"{day[:4]}-{day[4:6]}-{day[6:]}", "time": f"{hhmm[:2]}:{hhmm[2:]}",
                    "issuer": issuer.strip(), "code": code, "headline": (headline if sep else after).strip(),
                    "url": SHARENET_BASE + html.unescape(path)})
    return sorted(out, key=lambda e: (e["date"], e["time"], int(e["id"].split("-")[1])))


_SAST = timezone(timedelta(hours=2))               # South Africa has no daylight saving


def _jse_publishing(now: Optional[datetime] = None) -> bool:
    """Whether the page should list announcements: a weekday from 08:00 SAST. Overnight and at weekends the free
    page shows the new, empty day, so an empty page then is a quiet source, not a changed layout."""
    local = (now or datetime.now(timezone.utc)).astimezone(_SAST)
    return local.weekday() < 5 and local.hour >= 8


def _check_complete(text: str, entries: list[dict], label: str) -> None:
    """Never record a partial day as if it were whole: the page says how many announcements it holds."""
    total = _stated_total(text)
    if total is not None and len(entries) < total:
        raise RuntimeError(f"SENS {label} states {total} announcements but {len(entries)} could be read")


def _append(path: Path, entries: list[dict], known: set[str]) -> int:
    new = [e for e in entries if e["id"] not in known]
    if new:
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("a", encoding="utf-8") as fh:
            for e in new:
                fh.write(json.dumps(e, ensure_ascii=False) + "\n")
        known.update(e["id"] for e in new)
    return len(new)


def _days_to_fetch(page_day: Optional[str], offered: list[str], held_days: set[str]) -> list[str]:
    """Earlier days the page still offers that the log lacks, plus the latest earlier day again (the evening
    run can precede its last announcements). The page lists only the current day by default, so this is what
    makes a missed run recoverable."""
    if not page_day:
        return []
    earlier = sorted((d for d in offered if d < page_day), reverse=True)
    wanted = [d for d in earlier if d not in held_days]
    if earlier and earlier[0] not in wanted:
        wanted.append(earlier[0])
    return sorted(wanted)


def capture(path: Optional[Path] = None, client: Optional[httpx.Client] = None,
            now: Optional[datetime] = None) -> dict:
    """Append announcements not yet in the log. Raises if the page cannot be read or parsed, so a broken
    source shows as a failed run instead of a silent gap."""
    path = path or LOG_PATH
    own = client is None
    client = client or httpx.Client(timeout=30, follow_redirects=True, headers=_HEADERS)
    backfilled: list[str] = []
    failed: list[str] = []
    try:
        r = client.get(SENS_FEED)
        r.raise_for_status()
        entries = parse_feed(r.text)
        _check_complete(r.text, entries, "the current page")
        # A page the parser recognises (it carries its own data, or states a total) that lists nothing is a
        # genuinely empty day: a holiday, the hours before the open, or the page having already rolled over to
        # tomorrow because a scheduled run started late. That must not stop the recovery of the days before it.
        # Only a page that is not recognisable at all is a changed layout.
        recognised = bool(entries) or _sens_page_data(r.text) is not None or _stated_total(r.text) is not None
        if not recognised and not _jse_publishing(now):
            return {"added": 0, "total": len(_read(path)), "note": "page empty outside JSE publishing hours"}
        if not recognised:
            raise RuntimeError("SENS page could not be read; the page layout may have changed")
        existing = _read(path)
        known = {e["id"] for e in existing}
        added = _append(path, entries, known)
        page_day, offered = _page_meta(r.text)
        for day in _days_to_fetch(page_day, offered, {e["date"] for e in existing}):
            try:
                resp = client.get(f"{SENS_FEED}?date={day}")
                resp.raise_for_status()
                day_entries = parse_feed(resp.text)
                _check_complete(resp.text, day_entries, day)
                added += _append(path, day_entries, known)
                backfilled.append(day)
            except httpx.HTTPStatusError as exc:
                if exc.response.status_code != 404:             # 404 is the site saying that day has no SENS
                    failed.append(day)
                    log.warning("SENS %s could not be read: %s", day, exc)
            except (httpx.HTTPError, RuntimeError) as exc:
                failed.append(day)
                log.warning("SENS %s could not be read: %s", day, exc)
    finally:
        if own:
            client.close()
    global _LOG
    _LOG = None
    if failed:
        raise RuntimeError(f"SENS capture wrote today's page but could not read {', '.join(failed)}")
    out = {"added": added, "total": len(known)}
    if backfilled:
        out["backfilled"] = backfilled
    return out


# South African public holidays (Public Holidays Act), when the JSE is shut. Advisory only: it keeps a holiday
# from being reported as a missed capture, and a missing entry here only produces a harmless extra warning.
_SA_HOLIDAYS = {
    "2026-01-01", "2026-04-03", "2026-04-06", "2026-04-27", "2026-05-01", "2026-06-16", "2026-08-10",
    "2026-09-24", "2026-12-16", "2026-12-25",
    "2027-01-01", "2027-03-22", "2027-03-26", "2027-03-29", "2027-04-27", "2027-06-16", "2027-08-09",
    "2027-09-24", "2027-12-16", "2027-12-27",
}


def missing_days(logged: list[str], today: date, window: int = 21) -> list[str]:
    """Weekdays inside the last `window` days, after the log began, that the log lacks and that were not a public
    holiday. Today and yesterday are left out, as the next run can still recover them. A day that the page no
    longer offers can never be recovered, so these are the permanent gaps worth knowing about."""
    if not logged:
        return []
    first = date.fromisoformat(min(logged))
    held = set(logged)
    out = []
    for back in range(2, window + 1):
        d = today - timedelta(days=back)
        iso = d.isoformat()
        if d >= first and d.weekday() < 5 and iso not in held and iso not in _SA_HOLIDAYS:
            out.append(iso)
    return sorted(out)


def _read(path: Path) -> list[dict]:
    try:
        return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
    except (OSError, ValueError):
        return []


def load(path: Optional[Path] = None) -> list[dict]:
    global _LOG
    path = path or LOG_PATH
    if _LOG is None or _LOG[0] != path:
        _LOG = (path, _read(path))
    return _LOG[1]


def covered_since(entries: Optional[list[dict]] = None) -> Optional[date]:
    """First day the log holds in full. The first capture also brings the previous trading day, which is
    complete, so coverage starts at the earliest logged day."""
    days = [e["date"] for e in (entries if entries is not None else load())]
    return date.fromisoformat(min(days)) if days else None


def _code(ticker: Optional[str]) -> Optional[str]:
    t = (ticker or "").upper()
    return t[:-3] if t.endswith(".JO") else None


def announcements_for(company: str, ticker: Optional[str] = None, entries: Optional[list[dict]] = None) -> list[dict]:
    """Logged announcements by this issuer: by JSE share code when both sides have one, else by name."""
    from src.engines.deterministic_engine import _company_matchers
    code = _code(ticker)
    ms = _company_matchers(company, ticker=ticker)
    out = []
    for e in entries if entries is not None else load():
        if code and e.get("code"):
            if e["code"] == code:
                out.append(e)
        elif any(m.search(e.get("issuer") or "") for m in ms):
            out.append(e)
    return out


def events_for(company: str, ticker: Optional[str] = None, entries: Optional[list[dict]] = None) -> list[dict]:
    """The company's SENS announcements that report a completed event, as official confirmation events."""
    out = []
    for e in announcements_for(company, ticker, entries):
        types = classify_headline(e.get("headline") or "")
        if types:
            out.append({"date": e["date"], "signal_types": sorted(types), "official": True,
                        "source": f"JSE SENS: {(e.get('headline') or '')[:110]}", "url": e.get("url")})
    return out
