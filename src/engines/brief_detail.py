"""Plain-language detail for a transaction in a market brief, and the retail-investor audience.

Everything here is built from the deal record's own structured fields (type, parties, country, round, stake,
valuation, amount, date). Nothing is inferred or invented: a field that is missing is left out of the sentence, and
the sentence says when the amount is not disclosed.
"""
from __future__ import annotations

from datetime import date
from typing import Callable, Optional

from src.engines import document_forensics

RETAIL_AUDIENCE = "Retail investor (plain language)"

# Appended to the research question and the newsletter prompt when the reader is a retail investor.
RETAIL_STYLE = (
    "Write for a retail investor with no finance background. Use short, plain sentences. Define every technical "
    "term the first time it is used. For each transaction say what happened, who was involved, where and when, and "
    "why it might matter to an ordinary investor. Do not give investment advice, price targets or recommendations."
)

GLOSSARY = [
    ("Acquisition", "One company buys another company, or part of it."),
    ("Equity funding", "Investors put money into a company in return for a share of its ownership."),
    ("Debt financing", "A company borrows money and agrees to repay it, usually with interest."),
    ("Stake", "The share of a company that an investor owns."),
    ("Valuation", "The price put on the whole company in a deal."),
    ("Disclosed amount", "The deal value the parties or the press reported. Many deals do not report one."),
]

_VERBS = {
    "acquisition": "acquired",
    "merger": "agreed a merger with",
    "equity_funding": "invested in",
    "debt_financing": "lent to",
    "ipo": "listed",
}


def is_retail(audience: Optional[str]) -> bool:
    return bool(audience) and str(audience).strip().lower().startswith("retail")


def _money(v) -> Optional[str]:
    try:
        n = float(v)
    except (TypeError, ValueError):
        return None
    if n <= 0:
        return None
    if n >= 1e9:
        return f"${n / 1e9:,.2f} billion"
    if n >= 1e6:
        return f"${n / 1e6:,.1f} million"
    return f"${n:,.0f}"


def _long_date(iso: Optional[str]) -> Optional[str]:
    try:
        d = date.fromisoformat(str(iso)[:10])
    except ValueError:
        return None
    return f"{d.day} {d.strftime('%B %Y')}"


def _join(names: list[str]) -> str:
    names = [n for n in names if n]
    if len(names) <= 1:
        return "".join(names)
    return ", ".join(names[:-1]) + " and " + names[-1]


def describe(deal: dict, country_name: Callable[[str], Optional[str]]) -> dict:
    """{"where": [names], "summary": one plain sentence or None, "parties": {...}, "facts": [short strings]}."""
    codes = deal.get("countries") or ([deal.get("country")] if deal.get("country") else [])
    where = []
    for c in codes:
        name = country_name(str(c))
        if name and name not in where:
            where.append(name)
    target = deal.get("target")
    buyer = deal.get("buyer")
    seller = deal.get("seller")
    investors = [str(i) for i in (deal.get("investors") or []) if i]
    kind = deal.get("deal_type")
    verb = _VERBS.get(str(kind))
    actors = [buyer] if buyer else investors[:3]
    summary = None
    if target and actors and verb:
        summary = f"{_join([str(a) for a in actors])} {verb} {target}"
        if seller and kind == "acquisition":
            summary += f", bought from {seller}"
        if where:
            summary += f" ({_join(where)})"
        amount = _money(deal.get("amount_usd"))
        summary += f" for {amount}." if amount else ". The amount was not disclosed."
    facts = []
    stake = deal.get("stake_pct")
    if stake not in (None, ""):
        try:
            facts.append(f"Stake: {float(stake):g}%")
        except (TypeError, ValueError):
            pass
    if deal.get("round"):
        facts.append(f"Round: {str(deal['round']).replace('_', ' ')}")
    val = _money(deal.get("reported_valuation_usd"))
    if val:
        facts.append(f"Reported valuation: {val}")
    when = _long_date(deal.get("announced"))
    if when:
        facts.append(f"Announced: {when}")
    review = document_forensics.review_lines(
        document_forensics.reviews_for(s.get("url") for s in deal.get("sources") or [] if isinstance(s, dict)))
    return {
        "where": where,
        "summary": summary,
        "parties": {"buyer": buyer, "seller": seller, "target": target, "investors": investors[:6]},
        "facts": facts,
        **({"document_review": review} if review else {}),
    }
