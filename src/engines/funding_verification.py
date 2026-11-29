"""Conservative classification of company funding-related evidence.

This module classifies what a source appears to describe. It does not verify that
money changed hands, and deliberately does not aggregate different event types.
"""
from __future__ import annotations

import re
from collections import defaultdict
from urllib.parse import urlparse


_AMOUNT = re.compile(
    r"(?P<currency>US\$|USD|\$|EUR|€|GBP|£|NGN|₦|KES|KSh|ZAR|R|N)\s*"
    r"(?P<value>\d[\d,]*(?:\.\d+)?)\s*"
    r"(?P<unit>trillion|billion|million|mn|bn|m|k)?",
    re.IGNORECASE,
)
_MULTIPLIER = {"k": 1e3, "m": 1e6, "mn": 1e6, "million": 1e6,
               "bn": 1e9, "billion": 1e9, "trillion": 1e12}
_SHARED_POOL = re.compile(
    r"\b(?:along with|among|across|shared by|split between|selected companies|"
    r"other (?:companies|startups|entities|recipients)|\d+\s+others?|"
    r"total (?:grant|fund|award) pool|collectively)\b", re.IGNORECASE,
)
_TARGET = re.compile(
    r"\b(?:plans? to raise|aims? to raise|seeks? to raise|target(?:s|ing)?|"
    r"fundraising plans?|looking to raise|up to)\b", re.IGNORECASE,
)
_PRIZE = re.compile(r"\b(?:prize|competition|hackathon|winner of the award)\b", re.IGNORECASE)
_GRANT = re.compile(r"\b(?:grant|accelerator fund|non[- ]dilutive|award(?:ed)? funding)\b", re.IGNORECASE)
_DEBT = re.compile(r"\b(?:loan|debt|credit facility|debt facility|lending facility|borrow(?:ed|ing)?)\b", re.IGNORECASE)
_EQUITY = re.compile(
    r"\b(?:equity|seed round|pre[- ]seed|series [a-g]|venture round|"
    r"raises? (?:a |an )?(?:seed|series|equity)|investment round|funding round)\b",
    re.IGNORECASE,
)
_VALUATION = re.compile(r"\b(?:valuation|valued at|post[- ]money|pre[- ]money)\b", re.IGNORECASE)
_CLOSED = re.compile(r"\b(?:close[ds]?|completed|disbursed|paid out)\b", re.IGNORECASE)
_RECEIVED = re.compile(r"\b(?:received|receives)\b", re.IGNORECASE)
_ANNOUNCED = re.compile(r"\b(?:announced|secured|won|awarded|selected|invested|raised|raises|lands|receives)\b", re.IGNORECASE)


def _amounts(text: str) -> list[dict]:
    out = []
    for match in _AMOUNT.finditer(text or ""):
        raw_currency = match.group("currency").upper()
        currency = {"$": "USD", "US$": "USD", "€": "EUR", "£": "GBP", "₦": "NGN",
                    "KSH": "KES", "R": "ZAR", "N": "NGN"}.get(raw_currency, raw_currency)
        value = float(match.group("value").replace(",", "")) * _MULTIPLIER.get(
            (match.group("unit") or "").lower(), 1
        )
        out.append({"currency": currency, "value": value, "reported": match.group(0).strip()})
    return out


def classify_funding_evidence(item: dict, company: str) -> dict | None:
    """Return cautious event metadata for one company-matched source item."""
    if item.get("kind") not in {"news", "web", "web_follow_up", "deal", "company_activity"}:
        return None
    title = str(item.get("title") or "")
    body = str(item.get("text") or "")
    text = f"{title}. {body}"
    if company.casefold() not in text.casefold():
        return None
    if not re.search(r"\b(?:fund|rais|invest|grant|award|prize|loan|debt|capital|financ|valuation|series|seed|equity|round)\w*\b",
                     text, re.IGNORECASE):
        return None

    if _TARGET.search(text):
        event_type = "funding_target"
    elif _PRIZE.search(text) and not _GRANT.search(text):
        event_type = "prize"
    elif _GRANT.search(text):
        event_type = "grant_or_award"
    elif _DEBT.search(text):
        event_type = "debt"
    elif _VALUATION.search(text):
        event_type = "valuation_reference"
    elif _EQUITY.search(text):
        event_type = "equity"
    else:
        event_type = "financing_unspecified"

    shared_pool = bool(_SHARED_POOL.search(text))
    company_pattern = re.escape(company)
    direct_company_action = re.search(
        rf"\b{company_pattern}\b(?:\s+(?:has|had|was|is))?[, ]+"
        r"(?:raised|raises|received|receives|secured|secures|won|wins|awarded|announced|closed|closes)\b",
        text, re.IGNORECASE,
    )
    company_named_as_recipient = re.search(
        rf"\b(?:invested in|provided .{{0,50}}? to|extended .{{0,50}}? to)\s+{company_pattern}\b",
        text, re.IGNORECASE,
    )
    if shared_pool:
        attribution = "shared_programme_pool"
    elif direct_company_action or company_named_as_recipient:
        attribution = "company_specific_reported"
    else:
        attribution = "company_mention_unverified"

    quality = item.get("source_quality") or "Unrated publisher"
    if item.get("content_status") in {"snippet_only", "injected_search_snippet", "search_extract"}:
        verification = "snippet_only"
    elif quality == "Official / primary":
        verification = "primary_source_linked"
    elif quality == "Established publisher":
        verification = "secondary_reported"
    else:
        verification = "unrated_reported"

    if _TARGET.search(text):
        transaction_status = "target_or_intention"
    elif _CLOSED.search(text):
        transaction_status = "reported_closed_or_disbursed"
    elif _RECEIVED.search(text):
        transaction_status = "reported_received_not_independently_verified"
    elif _ANNOUNCED.search(text):
        transaction_status = "reported_announcement"
    else:
        transaction_status = "status_unclear"

    amounts = _amounts(text)
    # Do not treat an amount in a valuation sentence as capital raised.
    if event_type == "valuation_reference":
        amounts = [{**amount, "meaning": "valuation_reference"} for amount in amounts]
    elif event_type == "funding_target":
        amounts = [{**amount, "meaning": "target_not_raised"} for amount in amounts]
    elif shared_pool:
        amounts = [{**amount, "meaning": "shared_pool_not_company_attributed"} for amount in amounts]
    else:
        amounts = [{**amount, "meaning": "reported_event_amount_not_verified"} for amount in amounts]

    return {
        "event_type": event_type,
        "attribution": attribution,
        "transaction_status": transaction_status,
        "verification": verification,
        "amounts": amounts,
        "source_domain": (urlparse(str(item.get("url") or "")).hostname or "").lower().removeprefix("www."),
        "note": (
            "Shared programme or multi-recipient amount; do not attribute the full pool to this company."
            if shared_pool else
            "Reported amount only; do not treat as verified proceeds or add to a cumulative funding total."
            if amounts else
            "Funding-related mention; amount or transaction status is not established by this item."
        ),
    }


def build_funding_audit(company: str, items: list[dict]) -> dict:
    """Classify company-specific funding evidence and flag unlike/unreconciled reports."""
    events = []
    for item in items:
        classification = classify_funding_evidence(item, company)
        if classification:
            events.append({"evidence_id": item.get("n"), "title": item.get("title"),
                           "date": item.get("date"), "url": item.get("url"),
                           "source": item.get("source"), **classification})

    # Conflicts are meaningful only within the same event class and currency. This
    # intentionally avoids comparing a grant pool with equity funding or valuation.
    groups: dict[tuple[str, str], list[dict]] = defaultdict(list)
    for event in events:
        for amount in event["amounts"]:
            if amount["meaning"] == "reported_event_amount_not_verified":
                groups[(event["event_type"], amount["currency"])].append(
                    {"value": amount["value"], "evidence_id": event["evidence_id"],
                     "title": event["title"], "reported": amount["reported"]}
                )
    conflicts = []
    for (event_type, currency), rows in groups.items():
        values = sorted({round(row["value"], 2) for row in rows})
        if len(values) > 1:
            conflicts.append({
                "event_type": event_type, "currency": currency,
                "reports": [{"value": value, "evidence_ids": [
                    row["evidence_id"] for row in rows if round(row["value"], 2) == value
                ]} for value in values],
                "status": "unreconciled",
                "note": "Different amounts appear in the same broad event category; they may describe different rounds or scopes.",
            })

    return {
        "company": company,
        "events": events,
        "conflicts": conflicts,
        "summary": {
            "event_count": len(events),
            "by_type": {kind: sum(event["event_type"] == kind for event in events)
                        for kind in sorted({event["event_type"] for event in events})},
            "shared_pool_count": sum(event["attribution"] == "shared_programme_pool" for event in events),
            "snippet_only_count": sum(event["verification"] == "snippet_only" for event in events),
            "unreconciled_conflict_count": len(conflicts),
            "cumulative_funding_total": None,
        },
        "methodology": (
            "Events are classified individually. Grants, prizes, debt, equity, targets and valuation references "
            "are not added together. A source link or publisher rating is not proof that funds were received. "
            "No cumulative funding total is calculated from these reports."
        ),
    }
