"""
A research result as the public share link shows it.

A shared brief is read by people without an account, so before it leaves the API:
  * contact details are removed: email addresses and phone numbers scraped from company pages and directories do not
    belong on a public page, whoever published them first;
  * excerpts lose the markup of the page they were scraped from (markdown headings, table pipes, "[...]" elisions,
    stray backslashes) and are cut to a readable length;
  * each source is named by the website it came from, never by the search service that found it;
  * internal audit fields (the query plan, per-sentence checks) are left out; the grounding share and the limitations
    stay, because they tell a reader how far to trust the answer.
"""
from __future__ import annotations

import re
from typing import Any
from urllib.parse import urlparse

EXCERPT_MAX = 600
SHARE_DAYS = 180          # private.shared_research_results.expires_at default
# Services that find pages for us; a page is credited to its own site, not to them.
SEARCH_PROVIDERS = {"tavily.com", "tavily", "serper.dev", "exa.ai", "search", "web search", "google"}

_EMAIL = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
# International numbers ("+234 810 803 5894", "+254-722-000000") and Nigerian or Kenyan local mobiles ("08108035894").
_PHONE = re.compile(r"\+\d[\d\s().-]{7,}\d|(?<![\d.,$₦])\b0[789]\d{8,9}\b")
_HEADING = re.compile(r"(?m)(?:^|\s)#{1,6}\s+")
_TABLE = re.compile(r"(?:\|\s*[-:]*\s*){2,}\|?")             # "| --- | --- |", "| | | |"
_ELISION = re.compile(r"\[\s*(?:\.\.\.|…)\s*\]")
_SPACES = re.compile(r"\s{2,}")
_STRAY = re.compile(r"\\+")


def redact_contacts(text: str) -> str:
    return _PHONE.sub("[phone removed]", _EMAIL.sub("[email removed]", text or ""))


def clean_excerpt(text: str, limit: int = EXCERPT_MAX) -> str:
    """Scraped page text made readable: markup removed, contacts redacted, cut at a word near the limit."""
    t = redact_contacts(text or "")
    t = _ELISION.sub(" … ", t)
    t = _TABLE.sub(" ", t)
    t = _HEADING.sub(" ", t)
    t = _STRAY.sub("", t)
    t = t.replace("|", " · ")
    t = _SPACES.sub(" ", t).strip(" ·-")
    if len(t) > limit:
        cut = t[:limit].rsplit(" ", 1)[0].rstrip(",;:·- ")
        t = f"{cut} …"
    return t


def source_name(item: dict) -> str | None:
    """The publisher to credit: the stated one, unless it is a search service, then the page's own site."""
    src = (item.get("source") or "").strip()
    host = urlparse(item.get("url") or "").netloc.lower().removeprefix("www.")
    if not src or src.lower() in SEARCH_PROVIDERS or src.lower().endswith("tavily.com"):
        return host or None
    return src


_PUBLIC_EVIDENCE = ("n", "kind", "title", "url", "date", "source", "source_quality", "content_status", "text")
_DROP = ("query_plan", "query_execution", "claim_audit")


def public_view(result: dict) -> dict:
    """The stored result as a public share link serves it."""
    out: dict[str, Any] = {k: v for k, v in result.items() if k not in _DROP}
    out["answer"] = redact_contacts(result.get("answer") or "")
    evidence = []
    for item in result.get("evidence") or []:
        if not isinstance(item, dict):
            continue
        clean = {k: item.get(k) for k in _PUBLIC_EVIDENCE if k in item}
        clean["title"] = clean_excerpt(item.get("title") or "", 200)
        clean["text"] = clean_excerpt(item.get("text") or "")
        clean["source"] = source_name(item)
        evidence.append(clean)
    out["evidence"] = evidence
    validation = result.get("validation")
    if isinstance(validation, dict):
        out["validation"] = {"grounded_share": validation.get("grounded_share"),
                             "needs_review": bool(validation.get("uncited_sentences")
                                                  or validation.get("weakly_supported_sentences")
                                                  or (validation.get("grounded_share") or 0) < 1)}
    out["limitations"] = [redact_contacts(x) for x in result.get("limitations") or [] if isinstance(x, str)]
    if not out.get("researched_at") and result.get("share_expires_at"):
        # Shares made before the date was stored expire exactly 180 days after they were made.
        try:
            from datetime import datetime, timedelta
            expires = datetime.fromisoformat(str(result["share_expires_at"]).replace("Z", "+00:00"))
            out["researched_at"] = (expires - timedelta(days=SHARE_DAYS)).isoformat(timespec="seconds")
        except ValueError:
            pass
    return out
