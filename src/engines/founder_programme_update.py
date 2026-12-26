"""The weekly job that keeps the founder programme directory current without a person in the loop.

Three things happen, all from the programmes' own pages and none by a model:

1. Refresh. A curated entry whose page changed, or whose review is over 60 days old, has its wording re-read from the
   page (founder_programme_reader). The earlier reviewed wording is kept in the record, and the entry is labelled as
   updated automatically.
2. Maintain. A programme the job added earlier is read again. It is updated when the page changed, and removed when its
   page is gone or moved, stopped qualifying for two weeks running, or could not be read for eight weeks running.
3. Discover. A web search finds pages that may be new programmes. A page becomes an entry only when it passes every gate
   in the reader. At most MAX_NEW_PER_RUN are added a week, and a programme whose host is already listed is never added
   again.

Every automatic entry is labelled as such wherever it is shown, and none is ever marked as reviewed by a person.
"""
from __future__ import annotations

import re
from typing import Callable, Optional
from urllib.parse import urlparse

from src.engines import founder_programme_checks as checks
from src.engines import founder_programme_reader as reader
from src.engines import founder_programmes

MAX_NEW_PER_RUN = 3
MAX_AUTO_ENTRIES = 60
DROP_AFTER_FAILED = 2
DROP_AFTER_UNREADABLE = 8
KEEP_DROPPED = 50

# Sites that publish about programmes rather than run them, and social networks. The programme's own page is the source.
_NOT_OFFICIAL = re.compile(
    r"(?i)(linkedin|facebook|twitter|x\.com|instagram|youtube|tiktok|wikipedia|reddit|quora|medium\.com|substack|blogspot|"
    r"wordpress\.com|pinterest|telegram|whatsapp|crunchbase|bloomberg|reuters|forbes|techcabal|techcrunch|techpoint|"
    r"disrupt-africa|weetracker|techmoonshot|benjamindada|businessday|nairametrics|punchng|guardian|vanguardngr|"
    r"thisdaylive|premiumtimesng|allafrica|opportunit|fundsforngos|fundsforngo|devex|scholarship|afterschoolafrica|"
    r"youthop|opportunitydesk|grantwatch|instrumentl|wikihow|indeed|glassdoor|eventbrite|google\.com|apple\.com)")
_ARTICLE_PATH = re.compile(r"(?i)/(?:news|blog|blogs|article|articles|press|press-release|stories|story|post|posts|insights|"
                           r"updates|events|event)/|/20\d\d/\d{1,2}/")

QUERIES = (
    "grant for African founders and startups apply",
    "accelerator programme for African startups applications",
    "prize competition for African entrepreneurs apply",
    "fellowship for African entrepreneurs funding apply",
    "equity-free funding programme African startups",
    "funding programme for women founders in Africa apply",
)

Fetch = Callable[[str], dict]
Search = Callable[[str], list]


def _host(url: str) -> str:
    return (urlparse(url).hostname or "").removeprefix("www.").lower()


def candidate_urls(results: list[dict], known_hosts: set[str]) -> list[str]:
    """Search results worth reading: an https page on a site that is not a news, social or listing site, not a dated
    article, and not on a host that is already listed. First occurrence order, one page per host."""
    out: list[str] = []
    seen = set(known_hosts)
    for result in results:
        url = str(result.get("url") or "").strip()
        parsed = urlparse(url)
        host = _host(url)
        if parsed.scheme != "https" or not host or host in seen or _NOT_OFFICIAL.search(host) or _ARTICLE_PATH.search(parsed.path):
            continue
        seen.add(host)
        out.append(url.split("#")[0])
    return out


def _read(fetch: Fetch, url: str) -> tuple[dict, str]:
    got = fetch(url)
    html = got.get("text") or ""
    return checks.classify(url, got.get("status"), got.get("final_url"), html), html


_FIGURE = re.compile(r"(?:us\$|[$\u20ac\u00a3\u20a6])\s?\d[\d,. ]*\d|\d[\d,. ]*\d\s?(?:usd|eur|ngn|%)", re.I)


def _figures(text: str) -> set[str]:
    return {re.sub(r"[\s,]", "", m.group(0)).lower() for m in _FIGURE.finditer(text or "")}


def refresh_is_safe(previous: str, new: str) -> bool:
    """A machine re-read may replace reviewed wording only when it is no thinner: every figure in the reviewed text is
    still there and the new text is at least 70% as long. Otherwise the entry stays flagged for re-verification."""
    return _figures(previous) <= _figures(new) and len(new) >= 0.7 * len(previous)


def prune(auto: dict, today: str) -> dict[str, list[str]]:
    """Remove what the current rules would not accept: added entries named like a roundup or hosted on a site that is not the programme's own, and refreshed wording that is
    thinner than the reviewed text it replaced. Needs no network."""
    out: dict[str, list[str]] = {"dropped": [], "reverted": []}
    kept = []
    for entry in auto["added"]:
        reason = (reader.LISTING_REASON if reader.looks_like_listing(entry["name"])
                  else reader.OFFSITE_REASON if not reader.on_own_site(entry["name"], entry["url"]) else None)
        if reason:
            _drop(auto, entry, reason, today)
            out["dropped"].append(entry["name"])
        else:
            kept.append(entry)
    auto["added"] = kept
    for name, over in list(auto["refreshed"].items()):
        if not refresh_is_safe((over.get("previous") or {}).get("offer_text", ""), over.get("offer_text", "")):
            del auto["refreshed"][name]
            out["reverted"].append(name)
    return out


def _drop(auto: dict, entry: dict, reason: str, today: str) -> None:
    auto["dropped"] = [*auto["dropped"], {"name": entry["name"], "url": entry["url"], "reason": reason, "on": today}][-KEEP_DROPPED:]
    auto["misses"].pop(entry["name"], None)


def refresh_curated(auto: dict, stored: dict, fetch: Fetch, today: str) -> list[str]:
    """Re-read the wording of curated entries that are due. Returns the names refreshed."""
    refreshed: list[str] = []
    for programme in founder_programmes.all_with_review(today):
        if programme.get("origin") == "auto" or programme["review"]["state"] != "reverify":
            continue
        primary = stored.get(programme["url"]) or {}
        if primary.get("status") != "ok":
            continue                                             # a gone, moved or unreadable page is not read for wording
        result, html = _read(fetch, programme["url"])
        if result["status"] != "ok":
            continue
        read = reader.read_programme(html, programme["url"], today)
        if not read["ok"]:
            continue
        entry = read["entry"]
        reviewed = (auto["refreshed"].get(programme["name"]) or {}).get("previous") or programme
        if not refresh_is_safe(reviewed.get("offer_text", ""), entry["offer_text"]):
            continue                                       # a thinner read never replaces reviewed wording
        previous = (auto["refreshed"].get(programme["name"]) or {}).get("previous") or {
            k: programme.get(k) for k in ("offer_text", "who_can_apply", "equity_taken", "route", "note", "evidence_note", "checked_on")}
        auto["refreshed"][programme["name"]] = {
            "offer_text": entry["offer_text"], "who_can_apply": entry["who_can_apply"], "equity_taken": entry["equity_taken"],
            "route": entry["route"], "note": entry["note"], "checked_on": today, "refreshed_on": today, "previous": previous,
            "evidence_note": ("Wording re-read automatically from the programme's official page after the page changed or the "
                              "earlier review aged. It was not reviewed by a person. The earlier reviewed wording is kept in the record."),
        }
        for url in {programme["url"], *(s["url"] for s in programme["sources"])}:
            checks.accept(stored, url, today)
        refreshed.append(programme["name"])
    return refreshed


def maintain_added(auto: dict, stored: dict, fetch: Fetch, today: str) -> dict[str, list[str]]:
    """Read every programme the job added earlier again: update, keep or remove it."""
    summary = {"updated": [], "dropped": []}
    kept: list[dict] = []
    for entry in auto["added"]:
        result, html = _read(fetch, entry["url"])
        stored[entry["url"]] = checks.record(stored.get(entry["url"]), result, today)
        counters = auto["misses"].setdefault(entry["name"], {"failed": 0, "unreadable": 0})
        if result["status"] in ("gone", "moved"):
            _drop(auto, entry, "The official page no longer exists at its address." if result["status"] == "gone"
                  else "The official page now redirects to a different site.", today)
            summary["dropped"].append(entry["name"])
            continue
        if result["status"] != "ok":
            counters["unreadable"] += 1
            if counters["unreadable"] >= DROP_AFTER_UNREADABLE:
                _drop(auto, entry, f"The page could not be read for {DROP_AFTER_UNREADABLE} weeks running.", today)
                summary["dropped"].append(entry["name"])
                continue
            kept.append(entry)
            continue
        counters["unreadable"] = 0
        read = reader.read_programme(html, entry["url"], today)
        if read["ok"]:
            counters["failed"] = 0
            fresh = read["entry"]
            changed = any(fresh[k] != entry.get(k) for k in ("offer_text", "who_can_apply", "equity_taken"))
            kept.append({**entry, **{k: fresh[k] for k in ("offer_text", "who_can_apply", "equity_taken", "kind", "route")},
                         "checked_on": today})
            if changed:
                summary["updated"].append(entry["name"])
            continue
        counters["failed"] += 1
        if counters["failed"] >= DROP_AFTER_FAILED:
            _drop(auto, entry, "The page stopped qualifying: " + " ".join(read["reasons"]), today)
            summary["dropped"].append(entry["name"])
            continue
        kept.append(entry)
    auto["added"] = kept
    return summary


def discover(auto: dict, stored: dict, fetch: Fetch, search: Search, today: str, *, max_new: int = MAX_NEW_PER_RUN) -> list[str]:
    """Search for new programmes and add the pages that pass every gate. Returns the names added."""
    if len(auto["added"]) >= MAX_AUTO_ENTRIES:
        return []
    current = founder_programmes.all_programmes()
    known_hosts = {_host(p["url"]) for p in current} | {_host(s["url"]) for p in current for s in p["sources"]}
    known_hosts |= {_host(e["url"]) for e in auto["added"]} | {_host(d["url"]) for d in auto["dropped"]}
    known_hosts |= {_host(w.get("url") or "") for w in checks.watchlist()}
    names = {p["name"].casefold() for p in current}
    results: list[dict] = []
    for query in QUERIES:
        try:
            results.extend(search(query))
        except Exception:                                      # one failed search must not stop the others
            continue
    added: list[str] = []
    for url in candidate_urls(results, known_hosts):
        if len(added) >= max_new or len(auto["added"]) >= MAX_AUTO_ENTRIES:
            break
        result, html = _read(fetch, url)
        if result["status"] != "ok":
            continue
        read = reader.read_programme(html, url, today)
        if not read["ok"] or read["entry"]["name"].casefold() in names:
            continue
        entry = {**read["entry"], "added_on": today}
        auto["added"].append(entry)
        stored[url] = checks.record(stored.get(url), result, today)
        names.add(entry["name"].casefold())
        added.append(entry["name"])
    return added


def run(fetch: Fetch, search: Optional[Search], today: str, *, max_new: int = MAX_NEW_PER_RUN) -> dict:
    """One weekly pass. Saves the automatic entries and the page checks, and returns what changed."""
    auto = founder_programmes.load_auto()
    stored = checks.load()
    pruned = prune(auto, today)
    summary: dict = {"refreshed": refresh_curated(auto, stored, fetch, today), "reverted": pruned["reverted"]}
    summary.update(maintain_added(auto, stored, fetch, today))
    summary["dropped"] = [*pruned["dropped"], *summary["dropped"]]
    summary["added"] = discover(auto, stored, fetch, search, today, max_new=max_new) if search else []
    founder_programmes.save_auto(auto)
    checks.save(stored)
    return summary
