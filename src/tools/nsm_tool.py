"""UK regulatory announcements from the FCA's National Storage Mechanism (NSM).

The NSM is the UK's official store of regulated information (RNS and other announcement services), run by the
Financial Conduct Authority. Its public search page at data.fca.org.uk reads from a search service on
api.data.fca.org.uk; the request and response shapes below are the ones that page itself sends and receives
for an ordinary company search. The FCA publishes no developer documentation for this read path, so it may
change without notice, and a change shows up as an error here rather than as silently missing data.

Terms (NSM Terms of Use, updated 19 March 2020): the material may be used "for any lawful purpose not otherwise
excluded by these terms and the Acceptable Use Policy"; the FCA's name and logo may not be used; the site must
not be framed, and links are allowed to the home page only. So this module keeps each announcement's
identifier but never builds a link to an individual announcement: the only address it returns is the NSM home
page. The reader identifies itself honestly, waits between requests, and stops on any refusal instead of
retrying around it.
"""
from __future__ import annotations

import logging
import re
import threading
import time
from datetime import date
from typing import Optional

import httpx

log = logging.getLogger(__name__)

NSM_SEARCH = "https://api.data.fca.org.uk/search?index=nsm-search"
NSM_HOME = "https://data.fca.org.uk/#/nsm/nationalstoragemechanism"
HEADERS = {"User-Agent": "DealIntelligenceResearch/1.0 (+https://deal-intelligence.app)",
           "Accept": "application/json", "Content-Type": "application/json"}
PAGE_SIZE = 100
MAX_PAGES = 30                 # 3,000 announcements for one company and period is far beyond any real case
MIN_INTERVAL = 1.0             # seconds between requests, across threads
RETRIES = 3

_lock = threading.Lock()
_last_call = 0.0

_LEGAL = re.compile(r"\b(public\s+limited\s+company|plc|p\.l\.c\.?|limited|ltd|incorporated|inc|the|co)\b", re.I)


class NsmUnavailable(RuntimeError):
    """The NSM could not be read completely (an error, a refusal or a changed response); nothing was returned."""


def _pace() -> None:
    global _last_call
    with _lock:
        wait = MIN_INTERVAL - (time.monotonic() - _last_call)
        if wait > 0:
            time.sleep(wait)
        _last_call = time.monotonic()


def norm_name(name: str) -> str:
    """Company name without legal suffixes, punctuation and case: 'Vodafone Group Public Limited Company' -> 'vodafone group'."""
    s = re.sub(r"[^a-z0-9& ]+", " ", _LEGAL.sub(" ", (name or "").lower().replace("&amp;", "&")))
    return " ".join(s.split())


def build_query(company: str, since: date, until: date, start: int = 0, size: int = PAGE_SIZE) -> dict:
    return {"from": start, "size": size, "primarySearch": [{"name": "company", "value": company}],
            "latestFlag": "Y",
            "criteriaObj": {"criteria": [],
                            "dateCriteria": [{"name": "publication_date",
                                              "value": {"from": f"{since.isoformat()}T00:00:00Z",
                                                        "to": f"{until.isoformat()}T23:59:59Z"}}]},
            "sort": "submitted_date", "sortorder": "desc"}


def normalize(hit: dict) -> dict:
    """One search hit as {date, type, category, headline, company, lei, related, source, disclosure_id, url}."""
    s = hit.get("_source") or {}
    related = [{"lei": r.get("lei") or "", "company": r.get("company") or ""} for r in (s.get("related_org") or [])]
    return {"date": (s.get("publication_date") or s.get("submitted_date") or "")[:10],
            "type": s.get("type") or "", "category": s.get("category_group") or "",
            "headline": " ".join((s.get("headline") or "").split()),
            "company": s.get("company") or "", "lei": s.get("lei") or "", "related": related,
            "source": s.get("source") or "", "disclosure_id": s.get("disclosure_id") or hit.get("_id") or "",
            "url": NSM_HOME}


def is_about(row: dict, names: set[str], leis: set[str]) -> bool:
    """True when the announcement is filed by the company or names it as a related organisation.
    Exact matching only: a missed announcement costs recall, a wrong attribution costs correctness."""
    if row["lei"] and row["lei"] in leis:
        return True
    if norm_name(row["company"]) in names:
        return True
    return any((r["lei"] and r["lei"] in leis) or norm_name(r["company"]) in names for r in row["related"])


def _post(client: httpx.Client, body: dict) -> dict:
    last: Optional[Exception] = None
    for attempt in range(RETRIES):
        _pace()
        try:
            r = client.post(NSM_SEARCH, json=body, headers=HEADERS, timeout=45)
        except httpx.HTTPError as exc:
            last = exc
        else:
            if r.status_code == 200:
                try:
                    data = r.json()
                    data["hits"]["hits"]
                    return data
                except (ValueError, KeyError, TypeError) as exc:
                    raise NsmUnavailable(f"The NSM answered in a form this reader does not know: {exc}") from exc
            if r.status_code in (401, 403, 429):
                raise NsmUnavailable(f"The NSM refused the request (HTTP {r.status_code}); not retrying.")
            if r.status_code < 500:
                raise NsmUnavailable(f"The NSM rejected the request (HTTP {r.status_code}).")
            last = RuntimeError(f"HTTP {r.status_code}")
        time.sleep(2 ** attempt)
    raise NsmUnavailable(f"The NSM did not answer after {RETRIES} tries: {last}")


def fetch(company: str, since: date, until: date, lei: Optional[str] = None,
          client: Optional[httpx.Client] = None) -> list[dict]:
    """Announcements about `company` published from `since` to `until`, oldest first.

    Searches by company name, keeps the announcements that are the company's own (or name it as a related
    organisation), and also keeps any with the company's LEI, learned from its own announcements. Raises
    NsmUnavailable when any page cannot be read, so a partial history is never taken for a complete one."""
    own = client or httpx.Client(follow_redirects=True)
    try:
        rows: list[dict] = []
        total = None
        for page in range(MAX_PAGES):
            data = _post(own, build_query(company, since, until, start=page * PAGE_SIZE))
            hits = data["hits"]["hits"]
            if total is None:
                t = data["hits"].get("total")
                total = int(t.get("value", 0) if isinstance(t, dict) else (t or 0))
            rows += [normalize(h) for h in hits]
            if not hits or (page + 1) * PAGE_SIZE >= total:
                break
        else:
            raise NsmUnavailable(f"More than {MAX_PAGES * PAGE_SIZE} announcements match '{company}'; narrow the period.")
    finally:
        if client is None:
            own.close()
    names = {norm_name(company)}
    leis = {lei} if lei else set()
    own_rows = [r for r in rows if norm_name(r["company"]) in names]
    leis |= {r["lei"] for r in own_rows if r["lei"]}
    out = [r for r in rows if is_about(r, names, leis)]
    out.sort(key=lambda r: (r["date"], r["disclosure_id"]))
    return out


REQUIRED_FIELDS = ("publication_date", "type", "headline", "company", "disclosure_id")
CANARY_COMPANY = "Vodafone Group"


def check(client: Optional[httpx.Client] = None, today: Optional[date] = None) -> tuple[bool, str]:
    """Is the NSM read path still as this module expects? Runs one small search for a company that announces
    every few days and checks the answer for results carrying every field the reader uses. Returns (ok, why).
    A changed address, a refusal or a renamed field is reported here in plain words, before any replay depends on it."""
    from datetime import timedelta
    today = today or date.today()
    own = client or httpx.Client(follow_redirects=True)
    try:
        data = _post(own, build_query(CANARY_COMPANY, today - timedelta(days=90), today, size=5))
    except NsmUnavailable as exc:
        return False, str(exc)
    finally:
        if client is None:
            own.close()
    hits = data["hits"]["hits"]
    if not hits:
        return False, f"The NSM returned no announcements for '{CANARY_COMPANY}' in the last 90 days; the search may have changed."
    missing = [f for f in REQUIRED_FIELDS if f not in (hits[0].get("_source") or {})]
    if missing:
        return False, f"The NSM no longer returns these fields: {', '.join(missing)}."
    return True, f"NSM read path as expected ({len(hits)} announcements sampled)."


if __name__ == "__main__":      # python -m src.tools.nsm_tool : exit status 1 when the read path has changed
    ok, why = check()
    print(("OK: " if ok else "CHANGED: ") + why)
    raise SystemExit(0 if ok else 1)
