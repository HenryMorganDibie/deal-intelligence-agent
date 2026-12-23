"""Weekly check of each founder programme's own pages, and how fresh each entry is.

The curated entries in src/data/founder_programmes.json are written by a person from the programme's own pages and
carry the date they were reviewed. This module never rewrites them. A weekly job reads each page and records whether
it could be read, whether it moved, and whether its text differs from the text that was reviewed. An entry whose
page changed, went missing or was last reviewed more than REVIEW_MAX_AGE_DAYS ago is shown as "being re-verified".

Pages that refuse an automated read are recorded as "blocked" and left for a manual check. They are never retried
another way.
"""
from __future__ import annotations

import hashlib
import json
import re
from datetime import date
from html.parser import HTMLParser
from pathlib import Path
from typing import Optional
from urllib.parse import urlparse

_PATH = Path(__file__).resolve().parent.parent / "data" / "founder_programme_checks.json"

REVIEW_MAX_AGE_DAYS = 60
MIN_TEXT_CHARS = 400
STALE_READ_DAYS = 30
_BLOCKED_STATUS = {401, 403, 429}
_GONE_STATUS = {404, 410}
_CHALLENGE = re.compile(r"(?i)(just a moment|verify you are human|checking your browser|enable javascript and cookies|"
                        r"access denied|attention required)")


class _Text(HTMLParser):
    _SKIP = {"script", "style", "noscript", "svg", "template", "head"}

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.parts: list[str] = []
        self._depth = 0

    def handle_starttag(self, tag: str, attrs: list) -> None:
        if tag in self._SKIP:
            self._depth += 1

    def handle_endtag(self, tag: str) -> None:
        if tag in self._SKIP and self._depth:
            self._depth -= 1

    def handle_data(self, data: str) -> None:
        if not self._depth and data.strip():
            self.parts.append(data)


def visible_text(html: str) -> str:
    """The text a reader sees, lower-cased with whitespace collapsed."""
    parser = _Text()
    parser.feed(html)
    return re.sub(r"\s+", " ", " ".join(parser.parts)).strip().casefold()


def fingerprint(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:16]


def classify(url: str, http_status: Optional[int], final_url: Optional[str], html: str) -> dict:
    """What one read of a page showed. `status` is ok, blocked, gone, moved or unreachable."""
    if http_status is None:
        return {"status": "unreachable", "http_status": None}
    if http_status in _BLOCKED_STATUS:
        return {"status": "blocked", "http_status": http_status}
    if http_status in _GONE_STATUS:
        return {"status": "gone", "http_status": http_status}
    if http_status >= 400:
        return {"status": "unreachable", "http_status": http_status}
    text = visible_text(html)
    if len(text) < MIN_TEXT_CHARS or _CHALLENGE.search(text[:600]):
        # A bot check or an empty script-built shell: the page could not be read in full.
        return {"status": "blocked", "http_status": http_status}
    host = lambda u: (urlparse(u).hostname or "").removeprefix("www.")  # noqa: E731
    if final_url and host(final_url) != host(url):
        return {"status": "moved", "http_status": http_status, "final_url": final_url}
    return {"status": "ok", "http_status": http_status, "fingerprint": fingerprint(text), "chars": len(text)}


_WATCHLIST = Path(__file__).resolve().parent.parent / "data" / "founder_programme_watchlist.json"
WATCH_MODES = ("retry", "needs_address", "refused", "no_page")


def watchlist() -> list[dict]:
    """Programmes that could not be read in full when they were researched.

    Only `retry` entries are read again, because their failure (a timeout, a 503 or an empty page) is often temporary.
    `refused` entries returned a 403 or a bot check and are never fetched by the job. When a retried page becomes
    readable the job reports it for a person to research; it never adds an entry to the directory.
    """
    with _WATCHLIST.open(encoding="utf-8") as handle:
        return json.load(handle)


def retry_targets(entries: list[dict]) -> list[dict]:
    return [e for e in entries if e.get("mode") == "retry" and (e.get("url") or "").startswith("https://")]


def now_readable(entries: list[dict], stored: dict) -> list[dict]:
    """Watchlist entries whose page the latest read could open in full."""
    return [e for e in retry_targets(entries) if (stored.get(e["url"]) or {}).get("status") == "ok"]


def load() -> dict:
    try:
        with _PATH.open(encoding="utf-8") as handle:
            data = json.load(handle)
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def save(checks: dict) -> None:
    with _PATH.open("w", encoding="utf-8") as handle:
        json.dump(checks, handle, indent=2, sort_keys=True, ensure_ascii=False)
        handle.write("\n")


def record(previous: Optional[dict], result: dict, today: str) -> dict:
    """Fold one read into the stored state for a page.

    The first readable text becomes the baseline, taken to be the text the entry was reviewed against. A later
    read that differs sets `changed_on` once and keeps it until a person accepts the new text.
    """
    state = dict(previous or {})
    state["last_read"] = today
    state["status"] = result["status"]
    state["http_status"] = result.get("http_status")
    if result.get("final_url"):
        state["final_url"] = result["final_url"]
    else:
        state.pop("final_url", None)
    if result["status"] == "ok":
        state["last_ok"] = today
        state["fingerprint"] = result["fingerprint"]
        if not state.get("baseline"):
            state["baseline"] = result["fingerprint"]
            state["baseline_on"] = today
        if result["fingerprint"] != state["baseline"]:
            state.setdefault("changed_on", today)
        else:
            state.pop("changed_on", None)
    return state


def accept(checks: dict, url: str, today: str) -> bool:
    """A person has re-reviewed the page: its current text becomes the new baseline."""
    state = checks.get(url)
    if not state or not state.get("fingerprint"):
        return False
    state.update({"baseline": state["fingerprint"], "baseline_on": today})
    state.pop("changed_on", None)
    return True


def days_between(earlier: str, later: str) -> int:
    return (date.fromisoformat(later) - date.fromisoformat(earlier)).days


def review_state(programme: dict, checks: dict, today: Optional[str] = None) -> dict:
    """Freshness of one entry: `current` or `reverify`, with the plain-language reasons and the page check."""
    today = today or date.today().isoformat()
    age = days_between(programme["checked_on"], today)
    reasons: list[str] = []
    if age > REVIEW_MAX_AGE_DAYS:
        reasons.append(f"Last reviewed {age} days ago.")
    worst: Optional[dict] = None
    for source in {programme["url"], *(s["url"] for s in programme.get("sources", []))}:
        state = checks.get(source)
        if not state:
            continue
        if state.get("status") == "gone":
            reasons.append("The official page no longer exists at its address.")
        elif state.get("status") == "moved":
            reasons.append("The official page now redirects to a different site.")
        elif state.get("changed_on"):
            reasons.append(f"The official page text changed on {state['changed_on']}.")
        if source == programme["url"]:
            worst = state
            seen = state.get("last_ok") or state.get("baseline_on")
            if state.get("status") in ("blocked", "unreachable") and seen and days_between(seen, today) > STALE_READ_DAYS:
                reasons.append(f"The official page could not be read in full since {seen}.")
    page = None
    if worst:
        page = {"status": worst.get("status"), "last_read": worst.get("last_read"), "changed_on": worst.get("changed_on")}
    return {"state": "reverify" if reasons else "current", "reasons": reasons, "reviewed_days_ago": age,
            "page_check": page}
