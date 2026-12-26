"""
Checks that flag a stored deal as likely wrong, so it is held out of the daily post drafts and listed for review.

Each rule encodes a mistake actually found in the data: a sentence read as a party ("Don't Sell Your Votes"), a
figure from the company's history ($397M already lent, read as a round), a place or the company itself recorded
as its investor, an implausible size for the stage, or the same company twice in a week. A flag is a reason to
look, not a verdict: the record stays visible in the app until a person or a later rule decides.
"""
from __future__ import annotations

from datetime import date
import re
from typing import Optional

from src.engines import deals as deals_mod

# The most a round of each stage plausibly raises in Africa; above it the figure is usually a misread (a
# valuation, a programme, a company's total funding).
_STAGE_CEILING_USD = {"pre-seed": 5e6, "pre seed": 5e6, "seed": 25e6, "pre-series a": 30e6, "series a": 120e6}
LARGE_SINGLE_SOURCE_USD = 50e6
DUPLICATE_WINDOW_DAYS = 7
_DEBT_LANGUAGE = re.compile(r"\b(loan|credit facility|debt facility|bond issuance|project finance|term loan|working capital facility)\b", re.I)


def _day(value: Optional[str]) -> Optional[date]:
    try:
        return date.fromisoformat(str(value)[:10])
    except (TypeError, ValueError):
        return None


def _same_company(a: Optional[str], b: Optional[str]) -> bool:
    wa, wb = set((a or "").lower().split()), set((b or "").lower().split())
    return bool(wa and wb) and (wa <= wb or wb <= wa)


def _near(a: Optional[float], b: Optional[float]) -> bool:
    return bool(a) and bool(b) and abs(a - b) <= 0.01 * max(abs(a), abs(b))


def figure_confirmed(d: dict) -> bool:
    """True when the headline states the recorded amount and every other figure in it is accounted for (the
    valuation, say). The size flags exist to catch a misread figure (a valuation, a history of lending, a
    programme); when the headline's figures all match the record, there is nothing for a person to untangle. The
    deal's single-source status is still shown separately in its verification."""
    amounts = deals_mod.parse_amounts(d.get("headline") or "")
    stated = any(_near(v, d.get("amount")) and (not d.get("currency") or c == d.get("currency")) for v, c in amounts)
    return stated and figures_explained(d)


def figures_explained(d: dict) -> bool:
    """True when every figure in the headline is accounted for by the record: the amount, or the reported or
    implied valuation ("raises $5M at a $50M valuation")."""
    amounts = deals_mod.parse_amounts(d.get("headline") or "")
    if not amounts or not d.get("amount"):
        return False
    known = [d.get("amount")] + ([d.get("reported_valuation_usd"), d.get("implied_valuation_usd")]
                                 if d.get("currency") in (None, "USD") else [])
    return all(any(_near(v, k) for k in known if k) for v, c in amounts if c == (d.get("currency") or c))


def _distinct_deals(a: dict, b: dict) -> bool:
    """Two records of one company close in time that the data itself shows are different transactions: another
    kind of deal, another round, or amounts that differ."""
    if a.get("deal_type") and b.get("deal_type") and a["deal_type"] != b["deal_type"]:
        return True
    if a.get("round") and b.get("round") and a["round"] != b["round"]:
        return True
    return bool(a.get("amount_usd") and b.get("amount_usd") and not _near(a["amount_usd"], b["amount_usd"]))


def flags(d: dict, others: list[dict] = ()) -> list[str]:
    """Reasons this deal may hold a mistake a person should look at; empty when nothing stands out. Checks that
    the record itself can settle (an unambiguous headline figure, two records that are plainly different
    transactions) are settled here and never reach a person."""
    out: list[str] = []
    parties = [d.get("target"), d.get("buyer"), d.get("seller"), *(d.get("investors") or [])]
    if any(isinstance(p, str) and deals_mod._not_a_party(p) for p in parties):
        out.append("a party reads like a sentence, not a name")
    for p in parties:
        if isinstance(p, str) and deals_mod._is_place_only(p):
            out.append(f"'{p}' is a place, not a company")
            break
    target = deals_mod.normalise_name(d.get("target"))
    if target and any(deals_mod.normalise_name(i) == target for i in d.get("investors") or []):
        out.append("the company is listed as its own investor")
    usd = d.get("amount_usd") or 0
    rnd = (d.get("round") or "").lower()
    if rnd in _STAGE_CEILING_USD and usd > _STAGE_CEILING_USD[rnd]:
        out.append(f"{usd / 1e6:,.0f}M is unusually large for a {rnd} round")
    stories = d.get("independent_stories") or len({s.get("publisher") for s in d.get("sources") or []})
    if usd >= LARGE_SINGLE_SOURCE_USD and stories < 2 and not figure_confirmed(d):
        out.append(f"a {usd / 1e6:,.0f}M figure from a single source")
    headline = d.get("headline") or ""
    if usd and len(deals_mod.parse_amounts(headline)) > 1 and not figures_explained(d):
        out.append("the headline has several figures; check which one is the deal")
    day = _day(d.get("announced"))
    if day:
        for o in others:
            if o.get("id") == d.get("id") or not _same_company(o.get("target"), d.get("target")):
                continue
            od = _day(o.get("announced"))
            if od and abs((od - day).days) <= DUPLICATE_WINDOW_DAYS and not _distinct_deals(d, o):
                out.append(f"{d.get('target')} has another deal within a week ({o.get('id')}); possible duplicate")
                break
    return out


def data_gaps(d: dict) -> list[str]:
    """Fields the record does not carry. A missing country or sector is a gap in what the sources stated, not a
    suspected error: no person can fix it by looking, so it is shown as "not disclosed" and kept out of the
    review signals."""
    out = []
    if not d.get("country") and not (d.get("countries") or []):
        out.append("country is not identified")
    if not d.get("sector") and d.get("deal_type") != "fund_raise" and not d.get("sector_na"):   # a fund or a non-deal has no operating sector
        out.append("sector is not classified")
    return out


def display_flags(d: dict, others: list[dict] = ()) -> list[str]:
    """Research-facing review signals: possible mistakes only. Unlike flags(), these do not hold records back from
    editorial drafts. Missing fields are reported by data_gaps(), not here."""
    out = flags(d, others)
    if d.get("deal_type") == "equity_funding" and _DEBT_LANGUAGE.search(d.get("headline") or ""):
        out.append("headline contains debt or project-finance language; check the deal type")
    return out


def review_rate(deals: list[dict]) -> dict:
    """What share of the given deals carries a review signal. The figure to watch: it is the work reaching a person."""
    n = len(deals)
    flagged = sum(1 for d in deals if display_flags(d, deals))
    return {"deals": n, "flagged": flagged, "share": round(flagged / n, 4) if n else None,
            "with_data_gaps": sum(1 for d in deals if data_gaps(d))}


def review(deals: list[dict]) -> dict[str, list[str]]:
    """{deal id: reasons} for every editorial hold-back flag among those given."""
    return {d["id"]: r for d in deals if (r := flags(d, deals))}
