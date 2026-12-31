"""Lenders in a loan or credit facility, read from the article rather than the headline.

A loan headline often names only the borrower ("Shekel Mobility secures $40M to expand auto dealer financing").
The article names the lender in a sentence such as "a $20 million forward-flow facility from SixPoint Capital".
This module reads the deal's own reports and records each lender with the sentence that names it, so every
attribution can be checked against the page. It reads patterns only: no language model is called, so a run costs
nothing beyond the page fetches. A report that names no lender leaves the record without one.
"""
from __future__ import annotations

import logging
import re
from datetime import date
from typing import Optional

import httpx

from src.engines import round_parties as rp

log = logging.getLogger(__name__)

LENDER_VERSION = 2

_INSTRUMENT = r"(?:loan|facility|facilities|financing|credit(?:\s+line)?|debt|guarantee|package|overdraft)"
_LIST_END = rp._LIST_END
_NAMES = r"(?P<names>[A-Z0-9][^.;:!?]{1,160}?)"
_FROM = [
    # "a $475 million credit facility from British investment firm Gemcorp Capital"
    re.compile(rf"\b{_INSTRUMENT}\b[^.;]{{0,70}}?\b(?:from|provided\s+by|arranged\s+by|extended\s+by|underwritten\s+by|"
               rf"granted\s+by|advanced\s+by)\s+(?:the\s+|a\s+|an\s+)?(?:[a-z]+(?:\s+[a-z]+){{0,3}}\s+)?{_NAMES}" + _LIST_END),
    # "SixPoint Capital provided the facility", "Proparco extended a $5m loan"
    re.compile(rf"(?<![\w-]){_NAMES}\s+(?:has\s+)?(?:provided|extended|arranged|granted|advanced|lent|committed)\s+"
               rf"(?:the\s+|a\s+|an\s+|its\s+)?(?:[\w$€£₦.,-]+\s+){{0,5}}?{_INSTRUMENT}\b"),
]
_SENTENCE_NEEDS = re.compile(rf"(?i)\b{_INSTRUMENT}\b")
_NOT_LENDER = re.compile(r"(?i)\b(?:advis(?:ory|er|or)|law\s+firm|counsel|consultancy|auditor|rating)\b")
_PAST_DEAL = re.compile(r"(?i)\b(?:previous(?:ly)?|earlier|last\s+year|in\s+20(?:1\d|2[0-4])|had\s+held\s+discussions|failed|"
                        r"could\s+reduce|outstanding\s+debt|creditors|over\s+the\s+(?:past|last)|(?:ten|five|three)\s+years|"
                        r"\bsince\b|one\s+week\s+after|after\s+securing)\b")
# Between the instrument and "from": words that make the lender someone else ("debt from its acquisition of X").
_GAP_NOT_LOAN = re.compile(r"(?i)\b(?:debt|acquisition|acquired|refinanc\w+|sold|purchase[d]?|assets?)\b")
# Long names the list-end pattern would cut at "for"/"in", and "&" inside a name the splitter would cut.
_LONG_NAMES = {"European Bank for Reconstruction and Development": "EBRD",
               "Arab Bank for Economic Development in Africa": "BADEA",
               "Trade and Development Bank": "TDB",
               "US International Development Finance Corporation": "DFC",
               "U.S. International Development Finance Corporation": "DFC",
               "International Development Finance Corporation": "DFC",
               "Development Bank of Southern Africa": "DBSA",
               "Bank of Industry": "BOI"}
_AMP = "QQampQQ"


def _protect(sentence: str) -> str:
    for long, short in _LONG_NAMES.items():
        sentence = re.sub(re.escape(long), short, sentence, flags=re.IGNORECASE)
    return re.sub(r"(?<=\w)&(?=\w)", _AMP, sentence)


def extract(text: str, target: str, deal_year: Optional[int] = None) -> dict:
    """Lenders named in the text: {"lenders": [...], "evidence": [{"name", "role", "sentence", "method"}]}."""
    lenders: list[str] = []
    evidence: list[dict] = []
    for original in rp._sentences(re.sub(r"\s+", " ", text or "")):
        sentence = _protect(original)
        if not _SENTENCE_NEEDS.search(sentence) or _PAST_DEAL.search(sentence):
            continue
        years = {int(y) for y in re.findall(r"\b(20\d{2})\b", sentence)}
        if deal_year and years and deal_year not in years:
            continue
        for pattern in reversed(_FROM):           # "X provided the loan" before "a loan from X"
            for m in pattern.finditer(sentence):
                fragment = m.group("names")
                if _NOT_LENDER.search(sentence[max(0, m.start()):m.end() + 30]):
                    continue
                if pattern is _FROM[0] and _GAP_NOT_LOAN.search(sentence[m.start():m.start("names")].partition(" ")[2]):
                    continue
                for name in rp._names(fragment, target):
                    name = name.replace(_AMP, "&")
                    if name in lenders or len(name.split()) > 8:
                        continue
                    lenders.append(name)
                    evidence.append({"name": name, "role": "lender", "sentence": original[:400], "method": "pattern"})
    return {"lenders": lenders[:6], "evidence": evidence[:6]}


def enrich(deal: dict, client: httpx.Client, fetch=None) -> tuple[dict, str]:
    """The deal with its lenders read from its own reports (up to two), and a status."""
    from src.engines.research import _fetch_article_content
    if fetch is None:
        def fetch(item: dict) -> dict:                  # noqa: E306
            return _fetch_article_content(item, client=rp._article_client())
    year = int(deal["announced"][:4]) if deal.get("announced") else None
    status = "no_article"
    found: dict = {"lenders": [], "evidence": []}
    for source in (deal.get("sources") or [])[:2]:
        url = rp.resolve_google_news(source.get("url") or "", client)
        if not url:
            continue
        page = fetch({"url": url, "title": source.get("title")})
        if page.get("content_status") != "article_text_retrieved":
            status = "article_unreadable" if status != "no_lenders_named" else status
            continue
        read = extract(page.get("content_text") or "", deal.get("target") or "", year)
        if not read["lenders"]:
            status = "no_lenders_named"
            continue
        found = {"lenders": read["lenders"], "evidence": [{**e, "url": page.get("content_url") or url} for e in read["evidence"]]}
        break
    checked = {"on": date.today().isoformat(), "v": LENDER_VERSION, "status": status}
    if not found["lenders"]:
        return {**_cleared(deal), "lenders_checked": checked}, status
    out = dict(deal)
    out["buyer"] = found["lenders"][0]
    out["investors"] = found["lenders"]
    out["investor_evidence"] = _without_lenders(deal) + found["evidence"]
    out["lenders_checked"] = {**checked, "status": "lenders_found"}
    return out, "lenders_found"


def _without_lenders(deal: dict) -> list[dict]:
    """The deal's investor evidence without lenders an earlier run of this reader recorded."""
    return [e for e in deal.get("investor_evidence") or [] if not (e.get("role") == "lender" and e.get("method") == "pattern")]


def _cleared(deal: dict) -> dict:
    """The deal without the lenders an earlier run of this reader recorded, so a better reading replaces them."""
    mine = {e.get("name") for e in deal.get("investor_evidence") or [] if e.get("role") == "lender" and e.get("method") == "pattern"}
    if not mine:
        return deal
    out = dict(deal)
    if out.get("buyer") in mine:
        out["buyer"] = None
    out["investors"] = [i for i in out.get("investors") or [] if i not in mine]
    out["investor_evidence"] = _without_lenders(deal)
    return out
