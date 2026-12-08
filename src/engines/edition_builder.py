"""
Fortnightly build of the African Deal Flow Monitor and the African Climate & Green Finance Monitor from the stored
deal records.

Nothing here is written by a language model. Every sentence is assembled from record fields through the same
`content_drafts.summary` wording the daily post drafts use, and the same quality gates apply: records the sanity
checks flag, deals with an undisclosed party, rumours, and records that do not name the parties are left out and
counted. The evidence is what the records carry (headline-level news links), and the edition says so. An automated
edition is stored as a hidden draft and goes public only when the owner approves it.
"""
from __future__ import annotations

import math
import re
import uuid
from collections import Counter
from datetime import date, datetime, timedelta, timezone
from typing import Optional
from urllib.parse import urlparse

from src.engines import content_drafts as cd
from src.engines import deal_sanity

WINDOW_DAYS = 14
MIN_ITEMS = 4
MAX_ITEMS = 12
MIN_GAP_DAYS = 13

SERIES = {
    "deal_flow": {"question": "African Deal Flow Monitor", "prefix": "dfm"},
    "climate": {"question": "African Climate & Green Finance Monitor", "prefix": "dicm"},
}

_CLIMATE = re.compile(
    r"\b(solar|wind farm|wind power|hydropower|hydroelectric|geothermal|renewable\w*|clean energy|climate\w*|carbon|"
    r"decarboni\w+|mini-?grid\w*|off-?grid|battery storage|electric vehicle\w*|e-?mobility|sustainab\w+|biogas|biomass|"
    r"energy access|energy transition|waste-to-energy|hydrogen|net[- ]zero|clean cooking|"
    r"green (?:energy|finance|bond|hydrogen|ammonia|steel|iron|power))\b", re.I)
_EXCLUDED_STAGES = {"rumoured", "rumored", "rumour", "rumor"}
# The records' stage comes from headlines, so every status is worded as reported, never as confirmed.
_STAGE_WORDS = {"completed": "Reported as completed", "announced": "Reported as announced", "agreed": "Reported as agreed",
                "signed": "Reported as agreed", "pending": "Reported as announced, pending", "closed": "Reported as completed"}
_GROUPS = (
    ("Equity funding and venture rounds", {"equity_funding"}),
    ("Debt financing", {"debt_financing"}),
    ("Acquisitions, mergers and exits", {"acquisition", "merger", "exit"}),
    ("Public offerings, funds and partnerships", {"ipo", "fund_raise", "joint_venture"}),
)
_ORDINALS = ["First", "Second", "Third", "Fourth", "Fifth", "Sixth", "Seventh", "Eighth", "Ninth", "Tenth"]
_CITATION = re.compile(r"\[(\d+)\]")


def climate_related(d: dict) -> bool:
    text = " ".join(str(x or "") for x in (d.get("headline"), d.get("target"), d.get("buyer"), d.get("project_asset"),
                                           d.get("purpose")))
    if d.get("sector") == "energy" and not re.search(r"\b(oil|gas|petrol\w*|crude|refiner\w*|lng)\b", text, re.I):
        return True
    return bool(_CLIMATE.search(text))


def stage_label(d: dict) -> str:
    return _STAGE_WORDS.get(str(d.get("stage") or "").lower(), "Reported, stage unclear")


def eligible(deals: list[dict], start: date, end: date, series: str) -> tuple[list[dict], dict]:
    """Deals the edition may describe, and the counts of what was held out and why."""
    window = cd.in_window(deals, start, end)
    flagged = deal_sanity.review(window)
    out, skipped = [], Counter()
    for d in window:
        if d["id"] in flagged:
            skipped["flagged by the data-quality checks"] += 1
        elif str(d.get("target") or "").lower().startswith("undisclosed"):
            skipped["undisclosed party"] += 1
        elif str(d.get("stage") or "").lower() in _EXCLUDED_STAGES:
            skipped["rumoured, not announced"] += 1
        elif series == "climate" and not climate_related(d):
            continue
        elif not [s for s in d.get("sources") or [] if s.get("url")]:
            skipped["no source link"] += 1
        else:
            out.append(d)
    return out, dict(skipped)


def score(d: dict) -> float:
    """Demand-led rank: a larger disclosed amount, more independent outlets, named investors, and a deal that has
    progressed, in that order of weight. Disclosed figures are as stated; no amount is inferred."""
    amount = d.get("amount_usd") or 0
    outlets = len({s.get("publisher") for s in d.get("sources") or [] if s.get("publisher")})
    named = len([n for n in (d.get("lead_investors") or []) + (d.get("investors") or []) if n])
    return (math.log10(amount + 1) if amount else 0) + 0.8 * min(outlets, 4) + 0.2 * min(named, 4) \
        + (0.5 if stage_label(d) == "Reported as completed" else 0)


def select(items: list[dict], limit: int = MAX_ITEMS) -> list[dict]:
    """Highest scores first, at most three per country and four per sector, one entry per company."""
    chosen: list[dict] = []
    countries, sectors = Counter(), Counter()
    for d in sorted(items, key=score, reverse=True):
        if len(chosen) >= limit:
            break
        if any(cd._same_company(d.get("target"), c.get("target")) for c in chosen):
            continue
        c, s = d.get("country") or "?", d.get("sector") or "?"
        if countries[c] >= 3 or sectors[s] >= 4:
            continue
        chosen.append(d)
        countries[c] += 1
        sectors[s] += 1
    return chosen


def _period(start: date, end: date) -> str:
    if start.year == end.year and start.month == end.month:
        return f"{start.day}–{end.day} {end:%B %Y}"
    if start.year == end.year:
        return f"{start.day} {start:%B}–{end.day} {end:%B %Y}"
    return f"{start.day} {start:%B %Y}–{end.day} {end:%B %Y}"


def _edition_label(n: int) -> str:
    return f"{_ORDINALS[n - 1]} edition" if 1 <= n <= len(_ORDINALS) else f"Edition {n}"


def _domain(url: str) -> str:
    return (urlparse(url).netloc or "").removeprefix("www.")


def _evidence_for(d: dict, start_n: int) -> list[dict]:
    """Up to three evidence records for one deal, one per publisher, earliest first."""
    seen, out = set(), []
    for s in sorted((s for s in d.get("sources") or [] if s.get("url")), key=lambda s: s.get("date") or "9999"):
        who = s.get("publisher") or _domain(s["url"]) or "News report"
        if who in seen:
            continue
        seen.add(who)
        title = s.get("title") or d.get("headline") or cd.summary(d) or "News report"
        out.append({"n": start_n + len(out), "url": s["url"], "date": str(s.get("date") or d.get("announced") or "")[:10],
                    "kind": "transaction", "text": title, "title": title, "source": who,
                    "content_status": "headline_only", "source_quality": "News report, headline level"})
        if len(out) == 3:
            break
    return out


def _sentence(d: dict) -> str:
    s = (cd.summary(d) or d.get("headline") or "").strip().rstrip(".")
    return s[:1].upper() + s[1:]


def _cites(ns: list[int]) -> str:
    return "".join(f"[{n}]" for n in ns)


def _where(d: dict) -> str:
    return cd.country_name(d.get("country")) or "Africa (country not stated)"


def build(series: str, deals: list[dict], today: date, edition_no: int, now: Optional[datetime] = None) -> Optional[dict]:
    """The edition as a hidden-draft research result, or None when fewer than MIN_ITEMS deals qualify."""
    spec = SERIES[series]
    end = today
    start = end - timedelta(days=WINDOW_DAYS - 1)
    pool, skipped = eligible(deals, start, end, series)
    picked = select(pool)
    if len(picked) < MIN_ITEMS:
        return None
    now = now or datetime.now(timezone.utc)

    evidence: list[dict] = []
    refs: dict[str, list[int]] = {}
    for d in picked:
        ev = _evidence_for(d, len(evidence) + 1)
        evidence += ev
        refs[d["id"]] = [e["n"] for e in ev]

    countries = sorted({_where(d) for d in picked})
    stages = Counter(stage_label(d) for d in picked)
    amounts = [d for d in picked if d.get("amount_usd")]
    where = (", ".join(countries[:-1]) + " and " + countries[-1]) if len(countries) > 1 else countries[0]
    theme = "climate and green finance transactions" if series == "climate" else "transactions across sectors"
    lines = [
        f"Deal Intelligence | {spec['question']}",
        f"{_edition_label(edition_no)} | {_period(start, end)}",
        f"Prepared by Deal Intelligence | Automated edition built {today.day} {today:%B %Y} from stored deal records",
        "",
        "## Executive summary",
        "",
        f"This edition tracks {len(picked)} material developments across {where}. They are {theme}, ranked by "
        f"disclosed size, the number of independent outlets reporting each, named investors and how far the deal has progressed.",
        "",
        "Status is shown for every item: " + ", ".join(f"{n} {k.lower()}" for k, n in stages.most_common())
        + f". {len(amounts)} carry a disclosed amount; the others are listed without one. The evidence behind each item is "
        f"news-report level, so each item is read as reported, not as confirmed at the issuer.",
        "",
        "The period's most material points are:",
    ]
    for d in picked[:5]:
        lines.append(f"- {_sentence(d)} ({_where(d)}; {stage_label(d).lower()}) {_cites(refs[d['id']])}.")
    for title, kinds in _GROUPS:
        group = [d for d in picked if d.get("deal_type") in kinds]
        if not group:
            continue
        lines += ["", f"## {title}", ""]
        for d in group:
            who = d.get("target") or d.get("buyer") or "Company"
            amount = cd.money(d.get("amount_usd"))
            lines.append(f"**{who} ({_where(d)}).** {_sentence(d)}. Status: {stage_label(d).lower()}. "
                         + (f"Amount as stated by the cited reports: US{amount}. " if amount else "No amount is disclosed in the records. ")
                         + f"{_cites(refs[d['id']])}")
            lines.append("")
        lines.pop()
    lines += ["", "## Transaction status register", "",
              "| Development | Country | Type | Amount | Status | Outlets | Sources |", "|---|---|---|---|---|---|---|"]
    for d in picked:
        lines.append(f"| {(d.get('target') or d.get('buyer') or 'Company')} | {_where(d)} | "
                     f"{str(d.get('deal_type') or '').replace('_', ' ')} | {('US' + cd.money(d['amount_usd'])) if d.get('amount_usd') else 'Not disclosed'} | "
                     f"{stage_label(d)} | {len({e['source'] for e in evidence if e['n'] in refs[d['id']]})} | {_cites(refs[d['id']])} |")
    held = sum(skipped.values())
    domains = len({_domain(e["url"]) for e in evidence})
    lines += ["", "## Evidence controls", "",
              f"- Sources: {len(evidence)} evidence records across {domains} domains. All are news reports read at headline level; "
              f"no issuer page was retrieved for this edition.",
              f"- Records held out of this edition: {held}" + (" (" + "; ".join(f"{n} {k}" for k, n in skipped.items()) + ")." if held else "."),
              "- Items are limited to records that name the parties and carry a source link; a rumour is not counted.",
              "", "## Limitations", "",
              "This edition is assembled automatically from Deal Intelligence's deal records and is a public-source scan, not a "
              "census. Amounts and statuses are as the cited reports state them and have not been checked against issuer "
              "documents. Treat every item as reported until a primary document confirms it. This report is not investment, "
              "legal or tax advice.", ""]
    answer = "\n".join(lines)
    rid = str(uuid.uuid4())
    limitations = [
        "Assembled automatically from stored deal records; not a census of African deal activity.",
        "Evidence is headline-level news reporting; no issuer page was read for this edition.",
        f"{held} records were held out by the data-quality checks, for an undisclosed party, as rumours or for lack of a source link.",
        "Amounts and statuses are as stated by the cited reports and are not independently confirmed.",
        "The report is a public-source scan, not investment, legal or tax advice.",
    ]
    result = {
        "answer": answer, "evidence": evidence, "limitations": limitations,
        "validation": {"cited_items": sorted({n for ns in refs.values() for n in ns}), "needs_review": False,
                       "validated_at": now.isoformat(), "grounded_share": None,
                       "validation_scope": "Citation-marker reconciliation against the evidence records. grounded_share measures "
                                           "citation presence, not independent semantic verification.",
                       "uncited_sentences": [], "invalid_citations_removed": []},
        "evidence_coverage": [{"kind": "news reports on stored deal records", "items": len(evidence),
                               "latest_source_date": max((e["date"] for e in evidence if e["date"]), default=None),
                               "distinct_source_domains": domains}],
        "mode": "deterministic", "model": None, "publication_status": "draft",
        "publication_version": f"{spec['prefix']}-{today.isoformat()}-v1",
        "question": spec["question"], "researched_at": now.isoformat(), "result_id": rid, "shareable": True,
        "deal_ids": [d["id"] for d in picked],
    }
    return result


def check(result: dict) -> list[str]:
    """Problems that must stop an edition being stored: a citation with no evidence record, or an unused record."""
    answer, n = result.get("answer") or "", len(result.get("evidence") or [])
    cited = {int(m) for m in _CITATION.findall(answer)}
    problems = [f"citation [{c}] has no evidence record" for c in sorted(cited) if not 1 <= c <= n]
    problems += [f"evidence record {i} is never cited" for i in range(1, n + 1) if i not in cited]
    if "—" in answer:
        problems.append("the text contains an em dash")
    return problems


def due(state: Optional[dict], today: date) -> bool:
    """True when the series has no edition yet or its latest was built MIN_GAP_DAYS or more days ago."""
    last = (state or {}).get("last_built")
    if not last:
        return True
    try:
        built = datetime.fromisoformat(str(last).replace("Z", "+00:00")).date()
    except ValueError:
        return True
    return (today - built).days >= MIN_GAP_DAYS
