#!/usr/bin/env python3
"""Select and archive Corporate of the Week from the full company universe and dated event feed."""
from __future__ import annotations

import argparse
import json
import math
import os
import re
import sys
import subprocess
import unicodedata
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode, quote, urlsplit
from urllib.request import Request, urlopen

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from src.data.african_companies import AFRICAN_COMPANIES  # noqa: E402  (standard library only)
from src.data.africa_countries import countries_in_text, regulator_acronyms  # noqa: E402
from src.engines.event_filters import is_corporate_event, is_public_institution, listed_names, named_company  # noqa: E402

DEFAULT_API = "https://api.deal-intelligence.app"
DEFAULT_OUTPUT = Path("web/data/corporate-of-week.json")
TYPE_WEIGHT = {
    "acquisition": 12, "merger": 12, "exit": 11, "ipo": 11,
    "equity_funding": 10, "debt_financing": 8, "joint_venture": 7,
    "fund_raise": 7, "other": 4,
}
GENERIC_TARGETS = {
    "africa", "african", "company", "startup", "startups", "firm", "group",
    "fund", "consortium", "government", "unknown", "undisclosed", "generic",
    # Common scraped headline fragments, not company names.
    "million", "millions", "billion", "billions", "president", "président", "presidente",
    "public", "first", "company limited", "private limited", "violators", "une", "bank", "fresh", "pay", "boost", "obuasi",
}

# Regulators, exchanges, development lenders and state bodies act on companies; they are not the
# "corporate" of a corporate event ("NGX fines 15 companies" is about the companies, not NGX).
INSTITUTIONS = re.compile(
    r"(?i)^(?:" + "|".join(re.escape(a) for a in regulator_acronyms()) + r"|IFC|AfDB|World Bank|IMF|BII|"
    r"Afreximbank|DFC|Proparco|FMO|EIB|EBRD|UN|UNICEF|WHO|police|ministry|government|court|senate|"
    r"parliament|presidency|army|military)$")
# Currencies are capitalised in headlines ("1B Birr") but are not companies.
CURRENCIES = {"birr", "naira", "rand", "cedi", "cedis", "shilling", "shillings", "dirham", "kwacha", "franc",
              "francs", "dinar", "pound", "dollar", "dollars", "euro", "euros", "leone", "dalasi"}
# A story placed in a market outside Africa is out of scope unless it also names an African one.
FOREIGN_MARKET = re.compile(
    r"\b(?:U\.S\.|USA|American|UK|British|India|Indian|China|Chinese|Saudi|UAE|Dubai|Pakistan\w*|"
    r"Australia\w*|Canad\w*|German\w*|Japan\w*|Korea\w*|Brazil\w*|Mexic\w*|Europe\w*|Philippin\w*|"
    r"Malaysia\w*|Singapore\w*|Indonesia\w*|Vietnam\w*|Russia\w*|Turk\w*|Romania\w*|Wall Street|Nasdaq|NYSE)\b")
SINGLE_WORD_MIN_APPEARANCES = 2     # a one-word name from one garbled record ("Kenya", "Team") is not a company
_INSTITUTIONAL_NOUNS = {"stock exchange", "exchange", "central bank", "securities exchange", "state", "federal government",
                        "national assembly", "supreme court", "high court", "treasury", "customs", "tax authority",
                        "u s", "us", "usa", "uk", "u k", "eu", "uae"}
_PLACE_WORDS = {"south", "north", "east", "west", "central", "southern", "northern", "eastern", "western",
                "africa", "african", "sub", "saharan", "sahel", "maghreb"}

# News stories dominated by transactions, politics, or sports are not corporate
# operating signals for this section, even when a parser labels them as leadership.
NON_CORPORATE_HEADLINE = re.compile(
    r"\b(?:merger|merges|merged|fusion|acquisition|acquires|acquired|takeover|buyout|"
    r"stake in|exit plans|raises? (?:usd|\$|€|£|\d)|funding round|"
    r"political party|\bpdp\b|\bfc\b|football|liga|league president|"
    r"mourns|election campaign|school scandal|sexual misconduct|truck driver|"
    r"what happens if he cannot pay|ex-lawmaker|major bank hit with)\b",
    re.IGNORECASE,
)


def normalise(value: str | None) -> str:
    # Fold accents before filtering to ASCII so Président and president share a key.
    folded = unicodedata.normalize("NFKD", value or "").encode("ascii", "ignore").decode("ascii")
    return re.sub(r"[^a-z0-9]+", " ", folded.casefold()).strip()


def request_json(url: str) -> dict:
    headers = {"Accept": "application/json", "User-Agent": "DealIntelligence-CorporateOfWeek/1.0"}
    # The API's internal routes answer trusted callers only. Stored secrets often carry a trailing newline,
    # which is not allowed in a header, so it is trimmed.
    secret = os.environ.get("DEAL_INTEL_API_SECRET", "").strip()
    if secret:
        headers["X-Deal-Intel-Client"] = secret
    if os.environ.get("DEAL_INTEL_USE_HETZNER_SSH") == "1":
        parsed = urlsplit(url)
        path = parsed.path + (("?" + parsed.query) if parsed.query else "")
        result = subprocess.run(
            [sys.executable, "scripts/hetzner_api_call.py", path],
            check=True, capture_output=True, text=True, timeout=330,
        )
        payload = json.loads(result.stdout)
    else:
        req = Request(url, headers=headers)
        with urlopen(req, timeout=30) as response:
            if response.status != 200:
                raise RuntimeError(f"API returned HTTP {response.status} for {url}")
            payload = json.loads(response.read().decode("utf-8"))
    if not isinstance(payload, dict):
        raise RuntimeError(f"API returned an unexpected payload for {url}")
    return payload


def within_period(value: str | None, start: date, end: date) -> bool:
    try:
        parsed = date.fromisoformat(str(value)[:10])
    except (TypeError, ValueError):
        return False
    return start <= parsed <= end


def is_generic_company(value: str | None) -> bool:
    key = normalise(value)
    return (
        not key
        or len(key) < 3
        or key in GENERIC_TARGETS
        or (len(key.split()) == 1 and key in {
            "public", "first", "president", "million", "billion", "company", "unknown"
        })
    )


def matched_events(company: str, events: list[dict]) -> list[dict]:
    """Events whose headline names the company as written (case-sensitive): "leadership team" is not "Team"."""
    if len(normalise(company)) < 3:
        return []
    name = re.escape(company.strip())
    if " " not in company.strip():
        # A one-word name must lead the headline as its subject ("Fawry appoints ..."), optionally after a
        # short "Topic:" prefix, not appear somewhere inside it.
        pattern = re.compile(r"^(?:[^:]{0,40}:\s*)?" + name + r"(?:['’]s)?(?![\w-])")
    else:
        pattern = re.compile(r"(?<![\w-])" + name + r"(?:['’]s)?(?![\w-])")
    plain = company.strip()
    # A name the headline itself establishes as a company ("Court dismisses Intels' bid") matches anywhere.
    return [event for event in events
            if plain in str(event.get("headline") or "") and (pattern.search(str(event.get("headline") or ""))
                                                              or named_company(str(event.get("headline") or "")) == plain)]


def is_african_event(event: dict) -> bool:
    headline = str(event.get("headline") or "")
    if FOREIGN_MARKET.search(headline) and not (countries_in_text(headline) or re.search(r"(?i)\bafric", headline)):
        return False
    return True


def company_universe(deals: list[dict], corpus: list[str], events: list[dict] | None = None) -> dict[str, str]:
    """Names that identify a company: deal targets, every listed African company, the curated list, and a
    company an event headline names itself ("Lafarge Africa Plc", "Intels' bid"), minus generic nouns,
    institutions and currencies. A one-word "name" the corpus also writes in lowercase is a word."""
    counts: dict[str, int] = {}
    display: dict[str, str] = {}
    for deal in deals:
        # Targets only: the database places every deal in Africa by its target, while buyers are often
        # foreign (Meta, Siemens), and their own news is not an African corporate event.
        name = str(deal.get("target") or "").strip()
        key = normalise(name)
        if key:
            counts[key] = counts.get(key, 0) + 1
            display.setdefault(key, name)
    curated = {normalise(name): name for name in AFRICAN_COMPANIES}
    text = " ".join(corpus)
    out = dict(curated)
    # Listed companies and names an event gives itself are companies without a deal on record; a one-word
    # listed name still has to pass the lowercase test ("Equity", "Transcorp" is fine).
    named = {normalise(n): n for n in listed_names()}
    for event in events or []:
        if (n := named_company(str(event.get("headline") or ""))):
            named.setdefault(normalise(n), n)
    for key, name in named.items():
        if key in out or is_generic_company(name) or INSTITUTIONS.match(name) or is_public_institution(name) \
                or key in CURRENCIES \
                or key in _INSTITUTIONAL_NOUNS or all(w in _PLACE_WORDS for w in key.split()):
            continue
        if " " not in key and re.search(r"(?<![\w])" + re.escape(key) + r"(?![\w])", text):
            continue
        out[key] = name
    for key, n in counts.items():
        name = display[key]
        if key in curated or is_generic_company(name) or INSTITUTIONS.match(name) or is_public_institution(name) \
                or key in CURRENCIES \
                or FOREIGN_MARKET.fullmatch(name.rstrip(".")) or key in _INSTITUTIONAL_NOUNS:
            continue
        words = key.split()
        # Places are not companies: "Kenya", "South", "Congo", "East Africa".
        if all(w in _PLACE_WORDS for w in words) or (countries_in_text(name) and all(
                countries_in_text(w) or w in _PLACE_WORDS for w in name.split())):
            continue
        if len(words) == 1:
            if n < SINGLE_WORD_MIN_APPEARANCES:
                continue
            # Any lowercase use in the corpus ("leadership team", "full-year", "a woman") marks a word.
            if re.search(r"(?<![\w])" + re.escape(key) + r"(?![\w])", text):
                continue
        out[key] = name
    return out


_STOPWORDS = {"the", "a", "an", "and", "or", "to", "of", "for", "in", "on", "as", "by", "with", "its", "from", "after", "new"}


def source_matches_deal(company: str, headline: str, source_title: str | None) -> bool:
    """Only count a source as corroboration when its title substantively matches this transaction."""
    title = normalise(source_title)
    company_key = normalise(company)
    if not title or not company_key or not re.search(r"(?<![a-z0-9])" + re.escape(company_key) + r"(?![a-z0-9])", title):
        return False
    headline_tokens = {token for token in normalise(headline).split() if token not in _STOPWORDS and len(token) > 1}
    source_tokens = {token for token in title.split() if token not in _STOPWORDS and len(token) > 1}
    if not headline_tokens or not source_tokens:
        return False
    similarity = len(headline_tokens & source_tokens) / max(1, len(headline_tokens | source_tokens))
    return similarity >= 0.30


def matching_deal_sources(company: str, deal: dict) -> list[dict]:
    headline = str(deal.get("headline") or "")
    matching = []
    for source in deal.get("sources") or []:
        title = source.get("title") or headline
        if source.get("url") and source_matches_deal(company, headline, title):
            matching.append(source)
    return matching


def score_deal(deal: dict, related_events: list[dict], end: date) -> tuple[float, list[str]]:
    reasons: list[str] = []
    kind = str(deal.get("deal_type") or "other")
    score = float(TYPE_WEIGHT.get(kind, TYPE_WEIGHT["other"]))
    reasons.append(f"Transaction category: {kind.replace('_', ' ')}")

    try:
        amount = float(deal["amount_usd"]) if deal.get("amount_usd") is not None else None
    except (TypeError, ValueError):
        amount = None
    if amount and amount > 0:
        amount_points = min(18.0, max(0.0, math.log10(amount / 1_000_000 + 1) * 5))
        score += amount_points
        reasons.append(f"Disclosed transaction size contributes {amount_points:.1f}/18 significance points")

    direct_sources = matching_deal_sources(str(deal.get("target") or ""), deal)
    try:
        reported_stories = max(1, int(deal.get("independent_stories") or len(deal.get("sources") or []) or 1))
    except (TypeError, ValueError):
        reported_stories = 1
    stories = min(reported_stories, len(direct_sources)) if direct_sources else 0
    corroboration_points = min(18.0, max(0.0, (stories - 1) * 6.0))
    score += corroboration_points
    if stories >= 2:
        reasons.append(f"Corroborated by {stories} independent stories matching the transaction headline")
    elif stories == 1:
        reasons.append("Only one source link directly matches the transaction headline; broader company coverage is not counted as corroboration")
    else:
        reasons.append("No source title directly corroborates this transaction headline; no corroboration points awarded")

    announced = str(deal.get("announced") or "")[:10]
    age = max(0, (end - date.fromisoformat(announced)).days) if announced else 7
    recency_points = max(0.0, 10.0 - age * (10.0 / 7.0))
    score += recency_points
    reasons.append(f"Recency: {age} day(s) before the selection period ended")

    if related_events:
        strongest = max(float(event.get("rule_score") or 0) for event in related_events)
        score += min(15.0, strongest * 15.0) + min(6.0, (len(related_events) - 1) * 3.0)
        reasons.append(f"{len(related_events)} related corporate-event signal(s) found in the same period")
    else:
        reasons.append("No matching corporate-event record was found; no event corroboration points awarded")

    if any(source.get("url") for source in deal.get("sources") or []):
        score += 5.0
        reasons.append("At least one inspectable source link is available")
    return round(score, 2), reasons


def _headline_overlap(left: str, right: str) -> bool:
    left_norm, right_norm = normalise(left), normalise(right)
    if not left_norm or not right_norm:
        return False
    if left_norm == right_norm:
        return True
    left_tokens = {token for token in left_norm.split() if token not in _STOPWORDS and len(token) > 2}
    right_tokens = {token for token in right_norm.split() if token not in _STOPWORDS and len(token) > 2}
    return bool(left_tokens and right_tokens) and len(left_tokens & right_tokens) / max(1, len(left_tokens | right_tokens)) >= 0.65


def select_company(deals: list[dict], events: list[dict], start: date, end: date) -> dict:
    """Select companies with notable non-transaction events, not another copy of the deal feed."""
    corpus = [str(d.get("headline") or "") for d in deals] + [str(e.get("headline") or "") for e in events]
    company_names = company_universe(deals, corpus, events)
    company_deals: dict[str, list[dict]] = {}
    for deal in deals:
        key = normalise(deal.get("target"))
        if key in company_names:
            company_deals.setdefault(key, []).append(deal)

    period_events = [
        event for event in events
        if within_period(event.get("day"), start, end)
        and is_african_event(event)
        and str(event.get("signal_type") or "").casefold() not in {"ma_activity", "m_and_a_activity", "m&a", "merger", "acquisition"}
        and event.get("url")
        and not NON_CORPORATE_HEADLINE.search(str(event.get("headline") or ""))
        and is_corporate_event(str(event.get("headline") or ""), str(event.get("signal_type") or ""))
    ]
    ranked = []
    for key, company in company_names.items():
        relevant = [
            event for event in matched_events(company, period_events)
            if not any(_headline_overlap(str(event.get("headline") or ""), str(deal.get("headline") or ""))
                       for deal in company_deals.get(key, []))
        ]
        if not relevant:
            continue
        relevant.sort(
            key=lambda event: (
                str(event.get("day") or "")[:10],
                float(event.get("rule_score") or 0),
                float(event.get("credibility") or 0),
            ),
            reverse=True,
        )
        featured = relevant[0]
        signal = str(featured.get("signal_type") or "corporate_event")
        event_day = str(featured.get("day") or "")[:10] or None
        publishers = {str(event.get("publisher") or "").casefold() for event in relevant if event.get("publisher")}
        age = max(0, (end - date.fromisoformat(event_day)).days) if event_day else 7
        score = round(
            10.0
            + min(30.0, float(featured.get("rule_score") or 0) * 30.0)
            + min(15.0, float(featured.get("credibility") or 0) * 15.0)
            + max(0.0, 10.0 - age * (10.0 / 7.0))
            + min(10.0, max(0, len(publishers) - 1) * 5.0),
            2,
        )
        sources = []
        seen_urls = set()
        for event in relevant:
            url = event.get("url")
            if not url or url in seen_urls:
                continue
            seen_urls.add(url)
            sources.append({
                "publisher": event.get("publisher") or "Source",
                "title": event.get("headline") or company,
                "url": url,
                "date": event.get("day"),
                "kind": "corporate_event",
            })
        ranked.append({
            "company": company,
            "company_url": "/companies?name=" + quote(company),
            "headline": featured.get("headline") or f"{company}: corporate event",
            "deal_type": signal,
            "amount_usd": None,
            "country": featured.get("country"),
            "sector": featured.get("sector"),
            "announced": event_day,
            "score": score,
            "independent_stories": len(publishers),
            "transaction_records": 0,
            "related_events": len(relevant),
            "reasons": [
                f"Corporate signal: {signal.replace('_', ' ')}",
                f"Event rule confidence: {float(featured.get('rule_score') or 0):.2f}",
                f"{len(relevant)} distinct source-linked corporate event(s) found in the period",
                "Selected from corporate-event monitoring, not the transaction headline feed",
            ],
            "sources": sources[:8],
            "method": (
                "Deterministic ranking of dated, source-linked non-transaction corporate events. "
                "M&A signals and headlines substantially duplicating the deal feed are excluded. "
                "The score is an editorial ranking aid, not a probability or investment recommendation."
            ),
        })
    if not ranked:
        raise RuntimeError(
            f"No eligible, source-linked non-transaction corporate event found between {start} and {end}; "
            "refusing to duplicate the deal feed or publish unsupported entries."
        )
    ranked.sort(
        key=lambda row: (
            str(row.get("announced") or "")[:10],
            row["score"],
            row["independent_stories"],
            row["company"].casefold(),
        ),
        reverse=True,
    )
    # A single news story may name both a parent and subsidiary as separate targets.
    # Keep only one card for substantially identical headlines or overlapping source URLs.
    unique_ranked = []
    for row in ranked:
        row_urls = {source.get("url") for source in row["sources"] if source.get("url")}
        if any(
            normalise(row["headline"]) == normalise(prior["headline"])
            or bool(row_urls & {source.get("url") for source in prior["sources"] if source.get("url")})
            for prior in unique_ranked
        ):
            continue
        unique_ranked.append(row)
    if not unique_ranked:
        raise RuntimeError(
            f"No distinct, source-linked non-transaction corporate event found between {start} and {end}; "
            "refusing to duplicate the deal feed or publish unsupported entries."
        )
    selected_at = datetime.now(timezone.utc).isoformat()
    companies = [
        {
            **row,
            "period_start": start.isoformat(),
            "period_end": end.isoformat(),
            "selected_at": selected_at,
            "selection_version": 5,
        }
        for row in unique_ranked[:5]
    ]
    winner = companies[0]
    return {
        **winner,
        "companies": companies,
        "period_start": start.isoformat(),
        "period_end": end.isoformat(),
        "selected_at": selected_at,
        "selection_version": 5,
        "runner_ups": [
            {"company": row["company"], "score": row["score"], "reasons": row["reasons"][:3]}
            for row in unique_ranked[5:8]
        ],
    }

def build(api_base: str, output: Path, today: date | None = None) -> dict:
    today = today or datetime.now(timezone.utc).date()
    end = today - timedelta(days=1)
    start = end - timedelta(days=6)
    # Build the company universe from the full historical deal index, not only this
    # week's transactions. Otherwise companies with relevant leadership, earnings,
    # regulatory, or distress events but no fresh deal are silently excluded.
    deals: list[dict] = []
    offset = 0
    page_size = 100
    total_matching: int | None = None
    while total_matching is None or offset < total_matching:
        deals_payload = request_json(
            f"{api_base.rstrip('/')}/api/deals?{urlencode({'limit': page_size, 'offset': offset})}"
        )
        page = deals_payload.get("deals")
        if not isinstance(page, list):
            raise RuntimeError("API response did not contain the expected deals list")
        if total_matching is None:
            try:
                total_matching = int(deals_payload.get("total_matching", len(page)))
            except (TypeError, ValueError):
                total_matching = len(page)
        deals.extend(page)
        if not page or len(page) < page_size:
            break
        offset += len(page)

    events_payload = request_json(
        f"{api_base.rstrip('/')}/api/events?{urlencode({'since': start.isoformat(), 'limit': 500})}"
    )
    events = events_payload.get("events")
    if not isinstance(events, list):
        raise RuntimeError("API response did not contain the expected events list")
    selected = select_company(deals, events, start, end)

    previous = {"current": None, "history": []}
    if output.exists():
        try:
            loaded = json.loads(output.read_text(encoding="utf-8"))
            if isinstance(loaded, dict):
                previous = loaded
        except (OSError, ValueError):
            raise RuntimeError(f"Existing archive at {output} is unreadable; refusing to overwrite it")
    history = [row for row in previous.get("history", []) if row.get("period_end") != selected["period_end"]]
    history.append(selected)
    history.sort(key=lambda row: row.get("period_end") or "")
    result = {
        "schema_version": 1,
        "updated_at": datetime.now(timezone.utc).isoformat(),
        "current": selected,
        "history": history[-104:],
    }
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return selected


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--api-base", default=DEFAULT_API)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()
    try:
        selected = build(args.api_base, args.output)
    except (HTTPError, URLError, TimeoutError, OSError, ValueError, RuntimeError) as exc:
        print(f"Corporate of the Week update failed: {exc}", file=sys.stderr)
        return 1
    print(json.dumps({
        "companies": [row["company"] for row in selected.get("companies", [selected])],
        "period_start": selected["period_start"],
        "period_end": selected["period_end"],
        "company_count": len(selected.get("companies", [selected])),
    }))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
