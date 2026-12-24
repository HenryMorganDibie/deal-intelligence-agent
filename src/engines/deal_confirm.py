"""Confirm a stored deal against the article it came from.

The extractor reads the headline: that is where a record's type, amount, target and country come from. This module
reads the article text and checks the record against it, and it only reports. It never changes a record's type,
amount or target. A conflict carries the sentence that shows it, so a reviewer can decide in a minute.

Checks (each a flag when it fails):
  amount_not_in_article   the stored figure appears nowhere in the article's amounts
  target_not_named        the stored company is not named in the article
  article_describes_debt  a record stored as equity whose article speaks of a loan, bond or paper and no equity round
  article_describes_equity a record stored as debt whose article speaks of an equity round and no loan
  split_round             one sentence gives both an equity part and a debt part ("$8 million in equity and $4 million in debt")
  mixed_round             the article calls the round a mix of equity and debt, without the parts
  refinancing_arrears     the sentence giving the amount says the proceeds settle arrears or existing debts
  ceiling_not_commitment  the article gives each party an "up to" ceiling that differs from the stored total
  pooled_capital_total    the stored figure is a total of blended capital across vehicles, not one financing

A page that does not discuss the record at all (site boilerplate, a cookie wall, a different story) is never compared
with it: it names neither the company nor the amount nor the headline's words, so every check would fail for the
wrong reason. That read is "unreadable", not a conflict.

Status: "confirmed" (the amount and the target are in the article and nothing conflicts), "conflict" (at least one
flag), or "unconfirmed" (the article states no amount, so nothing could be compared).
"""
from __future__ import annotations

import re
from datetime import date
from typing import Optional

import httpx

from src.engines import deals as deals_mod

CONFIRM_VERSION = 7
AMOUNT_TOLERANCE = 0.05             # a headline's $12M and an article's $11.75M are the same round
LOOSE_TOLERANCE = 0.10              # "over $200,000" and an article's $217,000
_APPROX = re.compile(r"(?i)\b(?:over|more\s+than|about|around|nearly|almost|approximately|roughly|some|up\s+to|close\s+to)\b")

_DEBT = re.compile(r"(?i)\b(?:loans?|debt|credit\s+(?:facility|line)|term\s+(?:loan|facility)|bonds?|commercial\s+paper|notes?\s+issu\w*|"
                   r"borrow\w*|lend\w*|financing\s+facility)\b")
_EQUITY = re.compile(r"(?i)\b(?:equity|series\s+[a-z]\b|seed|pre-?seed|pre-?series|venture\s+capital|stake|shares?)\b")
_SPLIT_EQUITY = re.compile(r"(?i)\bequity\b")
_SPLIT_DEBT = re.compile(r"(?i)\b(?:debt|loans?|venture\s+debt|credit)\b")
# Money that clears what is already owed is refinancing, not new financing of an asset: a power sector bond whose
# proceeds are issued to generation companies "in settlement agreements".
_ARREARS = re.compile(r"(?i)\b(?:arrears|settlement\s+agreements?|in\s+settlement\s+of|to\s+(?:settle|clear|retire)\s+(?:outstanding\s+|existing\s+|legacy\s+)?"
                      r"(?:debts?|liabilit\w+|claims|obligations|payables)|legacy\s+debts?|debt\s+(?:clearance|reduction)\s+programme)\b")
# "each institution will be able to contribute up to US$10 million": a ceiling per party, not a committed total.
_CEILING_PER_PARTY = re.compile(r"(?i)\b(?:each|per)\s+(?:institution|party|partner|lender|member|bank|signatory|shareholder)\b[^.;]{0,60}"
                                r"\b(?:contribut\w+|commit\w*|provid\w+|put\s+in|fund\w*)\b|"
                                r"\b(?:contribut\w+|commit\w*|provid\w+)\b[^.;]{0,40}\b(?:each|per)\s+(?:institution|party|partner|lender|member|bank|signatory)\b")
_UP_TO = re.compile(r"(?i)\bup\s+to\b")
# "secured a total of $250 million in blended capital": the sum across an initiative's vehicles.
_POOLED = re.compile(r"(?i)\bblended\s+capital\b|\binitiative\b[^.;]{0,60}\b(?:total|target)\b[^.;]{0,40}\b(?:vehicles?|funds?|facilit\w+)\b")


def _sentences(text: str) -> list[str]:
    parts = re.split(r"(?<=[.!?])\s+(?=[A-Z0-9“\"'])|\n+", text or "")
    return [p.strip() for p in parts if len(p.strip()) > 20]


def _same_amount(a: float, b: float, tolerance: float = AMOUNT_TOLERANCE) -> bool:
    return bool(a) and bool(b) and abs(a - b) / max(a, b) <= tolerance


_DESCRIPTOR = re.compile(r"(?i)^(?:[\w]+-(?:backed|based|owned|led)\s+)+")


def _named(target: str, text: str) -> bool:
    name = deals_mod.normalise_name(_DESCRIPTOR.sub("", target.strip()))
    if not name:
        return True                             # nothing to check
    body = re.sub(r"[^a-z0-9]+", " ", text.lower())
    if re.search(rf"(?<![a-z0-9]){re.escape(name)}(?![a-z0-9])", body):
        return True
    tokens = name.split()
    return len(tokens) > 1 and all(re.search(rf"(?<![a-z0-9]){re.escape(t)}(?![a-z0-9])", body) for t in tokens)


def _quote(sentence: str) -> str:
    return sentence if len(sentence) <= 280 else sentence[:277].rstrip() + "..."


_STOP = {"raises", "raise", "secures", "secure", "million", "billion", "first", "second", "tranche", "funding", "financing",
         "africa", "african", "from", "with", "that", "this", "their", "after", "about", "into", "over", "under", "loan", "bank"}


def concerns_deal(deal: dict, text: str) -> bool:
    """Whether a retrieved page discusses this record: it names the company, gives the amount, or shares at least two
    distinctive words with the headline. A short page that does none of these is boilerplate or the wrong story."""
    body = text or ""
    if len(body.strip()) < 200:
        return False
    target = str(deal.get("target") or "")
    if target and not target.lower().startswith("undisclosed") and _named(target, body):
        return True
    stored, stored_usd = deal.get("amount"), deal.get("amount_usd")
    if stored or stored_usd:
        for v, c in deals_mod.parse_amounts(body):
            if (stored and _same_amount(v, float(stored))) or (stored_usd and c == "USD" and _same_amount(v, float(stored_usd))):
                return True
    words = {w for w in re.findall(r"[a-z]{5,}", str(deal.get("headline") or "").lower()) if w not in _STOP}
    lowered = body.lower()
    if sum(1 for w in words if re.search(rf"(?<![a-z]){re.escape(w)}(?![a-z])", lowered)) >= 2:
        return True
    return not target and not (stored or stored_usd)        # nothing to compare: keep the earlier behaviour


def confirm(deal: dict, text: str) -> dict:
    """The record checked against an article's text: {"status", "flags": [{"check", "detail", "quote"}]}."""
    flags: list[dict] = []
    target = str(deal.get("target") or "")
    kind = deal.get("deal_type")
    sentences = _sentences(text)

    named = _named(target, text) if target and not target.lower().startswith("undisclosed") else True
    if not named:
        flags.append({"check": "target_not_named", "detail": f"The article does not name {target}.", "quote": ""})

    stored = deal.get("amount")
    stored_usd = deal.get("amount_usd")
    cur = (deal.get("currency") or "").upper()
    article = deals_mod.parse_amounts(text or "")
    amount_ok: Optional[bool] = None
    if stored and article:
        year = int(str(deal.get("announced") or "")[:4]) if str(deal.get("announced") or "")[:4].isdigit() else None

        def converted(v: float, c: str) -> bool:
            # The same sum in another currency ("24.5bn FCFA" and "EUR 37.35m"): compare in dollars.
            try:
                usd = deals_mod.to_usd(v, c, year)
            except Exception:
                return False
            return bool(stored_usd and usd) and abs(usd - float(stored_usd)) / max(usd, float(stored_usd)) <= AMOUNT_TOLERANCE
        tol = LOOSE_TOLERANCE if _APPROX.search(str(deal.get("headline") or "")) else AMOUNT_TOLERANCE
        amount_ok = any((c == cur and _same_amount(v, float(stored), tol)) or (stored_usd and c == "USD" and _same_amount(v, float(stored_usd), tol))
                        or converted(v, c) for v, c in article)
        if not amount_ok:
            # A round reported in two tranches ("$2.0M and $1.5M") adds up to the headline's total.
            for i, (a, ca) in enumerate(article):
                for b, cb in article[i + 1:]:
                    if ca == cb and ca in (cur, "USD") and _same_amount(a + b, float(stored if ca == cur else (stored_usd or 0)), tol):
                        amount_ok = True
        if not amount_ok:
            shown = ", ".join(f"{v:,.0f} {c}" for v, c in article[:4])
            flags.append({"check": "amount_not_in_article",
                          "detail": f"Stored {float(stored):,.0f} {cur or 'USD'}; the article gives {shown}.", "quote": ""})

    # The sentences about this deal: those naming the company or giving its amount.
    def about_deal(sentence: str) -> bool:
        if target and _named(target, sentence):
            return True
        return bool(stored) and any(_same_amount(v, float(stored)) for v, _ in deals_mod.parse_amounts(sentence))
    about = [s for s in sentences if about_deal(s)] or sentences[:6]
    debt_s = [s for s in about if _DEBT.search(s)]
    equity_s = [s for s in about if _EQUITY.search(s)]
    if kind == "equity_funding" and debt_s and not equity_s:
        flags.append({"check": "article_describes_debt", "detail": "The article describes a loan, bond or paper and no equity round.",
                      "quote": _quote(debt_s[0])})
    if kind == "debt_financing" and equity_s and not debt_s:
        flags.append({"check": "article_describes_equity", "detail": "The article describes an equity round and no loan.",
                      "quote": _quote(equity_s[0])})
    for s in sentences:                         # a split is often in a sentence that names neither company nor total
        amounts = [v for v, _ in deals_mod.parse_amounts(s)]
        if not (_SPLIT_EQUITY.search(s) and _SPLIT_DEBT.search(s) and len(amounts) >= 2):
            continue
        adds_up = bool(stored) and any(_same_amount(a + b, float(stored)) for i, a in enumerate(amounts) for b in amounts[i + 1:])
        if adds_up or (target and _named(target, s)):
            flags.append({"check": "split_round", "detail": "One sentence gives an equity part and a debt part of the round.",
                          "quote": _quote(s)})
            break

    if not any(f["check"] == "split_round" for f in flags):
        for s in about:
            if re.search(r"(?i)\b(?:mix|combination|blend|mixture)\s+of\s+(?:\w+\s+){0,2}?(?:debt|equity)\s+and\s+(?:\w+\s+){0,2}?(?:debt|equity)\b", s):
                flags.append({"check": "mixed_round", "detail": "The article calls the round a mix of equity and debt.", "quote": _quote(s)})
                break

    if stored:
        stored_amounts = [float(stored)] + ([float(stored_usd)] if stored_usd else [])
        for s_ in sentences:
            amounts = deals_mod.parse_amounts(s_)
            gives_total = any(_same_amount(v, a, AMOUNT_TOLERANCE) for v, _ in amounts for a in stored_amounts)
            if gives_total and _ARREARS.search(s_) and not any(f["check"] == "refinancing_arrears" for f in flags):
                flags.append({"check": "refinancing_arrears", "quote": _quote(s_),
                              "detail": "The proceeds settle arrears or existing debts, which is refinancing, not new financing of an asset."})
            if gives_total and _POOLED.search(s_) and not any(f["check"] == "pooled_capital_total" for f in flags):
                flags.append({"check": "pooled_capital_total", "quote": _quote(s_),
                              "detail": "The figure is a total of blended capital across vehicles, not one financing."})
            if (_UP_TO.search(s_) and _CEILING_PER_PARTY.search(s_) and amounts and not gives_total
                    and not any(f["check"] == "ceiling_not_commitment" for f in flags)):
                flags.append({"check": "ceiling_not_commitment", "quote": _quote(s_),
                              "detail": "The article gives each party an 'up to' ceiling that is not the stored total."})

    if flags:
        status = "conflict"
    elif amount_ok and named:
        status = "confirmed"
    else:
        status = "unconfirmed"
    return {"status": status, "flags": flags}


def check_deal(deal: dict, client: httpx.Client, fetch=None, resolve=None) -> dict:
    """The deal with a `confirmation` block from its own articles (up to two are tried). Types, amounts and targets
    are left exactly as stored."""
    from src.engines import round_parties
    from src.engines.research import _fetch_article_content
    if fetch is None:
        fetch = lambda item: _fetch_article_content(item, client=round_parties._article_client())    # noqa: E731
    resolve = resolve or round_parties.resolve_google_news
    verdicts: list[dict] = []
    off_topic = False
    for source in (deal.get("sources") or [])[:2]:
        url = resolve(source.get("url") or "", client)
        if not url:
            continue
        page = fetch({"url": url, "title": source.get("title")})
        if page.get("content_status") != "article_text_retrieved":
            continue
        if not concerns_deal(deal, page.get("content_text") or ""):
            off_topic = True
            continue
        verdict = confirm(deal, page.get("content_text") or "")
        verdict["url"] = page.get("content_url") or url
        verdicts.append(verdict)
    prior = deal.get("confirmation") or {}
    if not verdicts and off_topic and prior.get("v", 0) < CONFIRM_VERSION:
        # The page that loaded does not discuss this record, so an earlier flag from reading it was not evidence.
        return {**deal, "confirmation": {"v": CONFIRM_VERSION, "on": date.today().isoformat(), "status": "unreadable",
                                         "flags": [], "note": "The page read did not discuss this record."}}
    if not verdicts and prior.get("status") in ("confirmed", "conflict", "unconfirmed"):
        return deal                             # a page that will not load now does not erase what an earlier read found
    if not verdicts:
        result = {"status": "unreadable", "flags": []}
    else:                                       # one source that confirms the record is enough; conflicts need every source
        order = {"confirmed": 0, "unconfirmed": 1, "conflict": 2}
        result = sorted(verdicts, key=lambda v: order[v["status"]])[0]
    return {**deal, "confirmation": {"v": CONFIRM_VERSION, "on": date.today().isoformat(), **result}}
