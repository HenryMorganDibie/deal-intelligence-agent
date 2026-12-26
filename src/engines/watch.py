"""
Corporate event monitoring and alerts.

A watchlist names companies, countries and event types. Every corporate event
and deal in the daily feed is matched against it:
  * a company matches when its name appears as a whole phrase in the headline
    or as a party to the deal;
  * a country matches when the event or deal is placed there;
  * event types, when given, restrict events to those signal types.

Alerts are delivered three ways, none of which needs an account: the
watchlist page, an RSS feed (any reader, Slack or email-by-RSS service can
subscribe), and an optional webhook that receives new matches as JSON after
each daily run.
"""
from __future__ import annotations

import asyncio
import hashlib
import html
import json
import re
from difflib import SequenceMatcher
from datetime import datetime, timezone
from email.utils import format_datetime
from typing import Iterable, Optional
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

import httpx

from src.engines import document_forensics
from src.engines.investors import canonical as _canonical, parties


def _phrase(name: str) -> re.Pattern:
    words = [re.escape(w) for w in name.split() if w]
    return re.compile(r"(?<![\w])" + r"\s+".join(words) + r"(?![\w])", re.IGNORECASE)


def matches_event(event: dict, wl: dict) -> list[str]:
    """Reasons an event matches a watchlist (empty when it does not)."""
    types = set(wl.get("signal_types") or [])
    if types and event.get("signal_type") not in types:
        return []
    why = [f"company: {c}" for c in wl.get("companies") or [] if c.strip() and _phrase(c).search(event.get("headline", ""))]
    countries = set(wl.get("countries") or [])
    if countries & set(event.get("countries") or [event.get("country")]):
        why.append(f"country: {', '.join(sorted(countries & set(event.get('countries') or [event.get('country')])))}")
    return why


def matches_deal(deal: dict, wl: dict) -> list[str]:
    if not wl.get("include_deals", True):
        return []
    names = [n for n in [deal.get("target"), deal.get("buyer"), deal.get("seller"), *(deal.get("investors") or [])] if n]
    roles = parties(deal)
    names += [n for n, _ in roles]
    leads = {_canonical(n) for n in deal.get("lead_investors") or []}
    why = []
    for c in wl.get("companies") or []:
        if not c.strip():
            continue
        # A followed investor matches under any of its names ("BII" is British International Investment), and
        # the reason says in what role it took part.
        wanted = _canonical(c)
        role = next((r for n, r in roles if n == wanted or _phrase(c).search(n)), None)
        if role in ("investor", "lender", "lp", "gp", "acquirer", "seller"):
            why.append(f"{role}: {wanted}" + (" (lead)" if wanted in leads else ""))
        elif any(_phrase(c).search(n) for n in names) or _phrase(c).search(deal.get("headline") or ""):
            why.append(f"company: {c}")
    countries = set(wl.get("countries") or [])
    hit = countries & set(deal.get("countries") or [deal.get("country")])
    if hit:
        why.append(f"country: {', '.join(sorted(hit))}")
    return why


def _evidence(alert: dict, record: dict) -> dict:
    """Expose only source evidence already present in the underlying record."""
    sources = record.get("sources") if isinstance(record.get("sources"), list) else []
    valid_sources = [s for s in sources if isinstance(s, dict) and (s.get("url") or s.get("publisher"))]
    verification = record.get("verification")
    if isinstance(verification, dict):
        verification_tier = verification.get("tier") or verification.get("tier_label")
        independent_stories = verification.get("independent_stories")
    else:
        verification_tier = verification if isinstance(verification, str) else None
        independent_stories = record.get("independent_stories")
    if not isinstance(independent_stories, int) or independent_stories < 0:
        independent_stories = None
    if not valid_sources and (alert.get("url") or alert.get("publisher")):
        valid_sources = [{"publisher": alert.get("publisher"), "url": alert.get("url"),
                          "date": record.get("published") or record.get("day") or record.get("announced"),
                          "title": alert.get("title")}]
    documents = document_forensics.reviews_for(s.get("url") for s in valid_sources)
    return {
        **alert,
        **({"document_checks": documents} if documents else {}),
        "country": record.get("country"),
        "countries": record.get("countries") or ([record.get("country")] if record.get("country") else []),
        "source_count": len(valid_sources),
        "independent_stories": independent_stories,
        "verification": verification_tier,
        "sources": [
            {"publisher": s.get("publisher"), "url": s.get("url"), "date": s.get("date"), "title": s.get("title")}
            for s in valid_sources[:10]
        ],
    }


def _canonical_url(value: Optional[str]) -> Optional[str]:
    if not value or not isinstance(value, str):
        return None
    try:
        parsed = urlsplit(value.strip())
        if parsed.scheme.lower() not in ("http", "https") or not parsed.hostname:
            return None
        host = parsed.hostname.lower()
        if host.startswith("www."):
            host = host[4:]
        port = parsed.port
        netloc = host if port is None or (parsed.scheme.lower() == "https" and port == 443) or (parsed.scheme.lower() == "http" and port == 80) else f"{host}:{port}"
        query = [(k, v) for k, v in parse_qsl(parsed.query, keep_blank_values=True)
                 if not k.lower().startswith("utm_") and k.lower() not in {"fbclid", "gclid", "mc_cid", "mc_eid", "ref", "source"}]
        return urlunsplit((parsed.scheme.lower(), netloc, parsed.path.rstrip("/") or "/", urlencode(sorted(query)), ""))
    except (ValueError, UnicodeError):
        return None


def _normalized_title(value: str) -> str:
    text = re.sub(r"[^a-z0-9]+", " ", (value or "").casefold())
    # Remove common headline filler that obscures stories syndicated with different wording.
    stop = {"the", "a", "an", "to", "for", "of", "in", "on", "at", "by", "with", "its", "new", "says"}
    return " ".join(token for token in text.split() if token not in stop)


def _identity_keys(alert: dict) -> list[str]:
    """Use canonical URLs as exact keys; headline similarity is date-aware in _is_duplicate_alert."""
    url = _canonical_url(alert.get("url"))
    return [f"url|{url}"] if url else []


def _date_distance(left: str, right: str) -> Optional[int]:
    try:
        a = datetime.fromisoformat(str(left)[:10]).date()
        b = datetime.fromisoformat(str(right)[:10]).date()
        return abs((a - b).days)
    except (TypeError, ValueError):
        return None


def _type_family(alert: dict) -> str:
    raw = str(alert.get("signal_type") or alert.get("deal_type") or "").casefold()
    aliases = {
        "fundraising": "funding", "fundraise": "funding", "capital_raise": "funding",
        "acquisition": "m&a", "merger": "m&a", "mergers_and_acquisitions": "m&a",
        "investment": "funding", "equity_investment": "funding",
        "debt_financing": "debt", "loan": "debt", "debt_funding": "debt",
    }
    return aliases.get(raw.replace(" ", "_").replace("-", "_"), raw)


def _company_entities(alert: dict) -> set[str]:
    entities = set()
    for reason in alert.get("why", []):
        if reason.startswith("company:"):
            entities.add(_normalized_title(reason.split(":", 1)[1]))
    return {entity for entity in entities if entity}


def _transaction_anchors(alert: dict) -> set[str]:
    """Extract specific transaction facts that help distinguish separate events."""
    title = (alert.get("title") or "").casefold()
    anchors = set()
    # Amounts and named financing rounds are useful event-level anchors.
    for amount in re.findall(r"(?<![a-z0-9])(?:\$|usd\s*)?\d+(?:\.\d+)?\s*(?:million|mn|m|billion|bn|b|thousand|k)?(?![a-z0-9])", title):
        normalized = re.sub(r"\s+", "", amount.replace("usd", "").replace("$", ""))
        normalized = re.sub(r"(?:million|mn|m)$", "million", normalized)
        normalized = re.sub(r"(?:billion|bn|b)$", "billion", normalized)
        normalized = re.sub(r"(?:thousand|k)$", "thousand", normalized)
        if normalized:
            anchors.add("amount:" + normalized)
    for round_name in re.findall(r"\b(?:pre[- ]?seed|seed|series\s+[a-f]|series\s+[a-f]\s+extension|bridge round|debt round|ipo)\b", title):
        anchors.add("round:" + re.sub(r"\s+", " ", round_name))
    return anchors


def _is_duplicate_alert(left: dict, right: dict) -> bool:
    """Merge only when there is strong evidence the reports describe one event.

    Shared company, country, event type, date, or generic headline similarity is
    not enough: without a canonical URL or matching transaction-specific anchors,
    two distinct events must remain separate.
    """
    # Events and deals are separate records with different downstream links and
    # semantics. Similar headlines must not collapse one kind into the other.
    if left.get("kind") != right.get("kind"):
        return False

    left_url, right_url = _canonical_url(left.get("url")), _canonical_url(right.get("url"))
    if left_url and right_url and left_url == right_url:
        return True

    left_title = _normalized_title(left.get("title") or "")
    right_title = _normalized_title(right.get("title") or "")
    if not left_title or not right_title:
        return False

    left_day, right_day = left.get("day") or "", right.get("day") or ""
    distance = _date_distance(left_day, right_day)
    if distance is None or distance > 3:
        return False

    left_countries = {str(x).upper() for x in (left.get("countries") or ([left.get("country")] if left.get("country") else []))}
    right_countries = {str(x).upper() for x in (right.get("countries") or ([right.get("country")] if right.get("country") else []))}
    if left_countries and right_countries and not (left_countries & right_countries):
        return False

    left_type, right_type = _type_family(left), _type_family(right)
    if left_type and right_type and left_type != right_type:
        return False

    shared_companies = _company_entities(left) & _company_entities(right)
    left_anchors, right_anchors = _transaction_anchors(left), _transaction_anchors(right)
    left_amounts = {a for a in left_anchors if a.startswith("amount:")}
    right_amounts = {a for a in right_anchors if a.startswith("amount:")}
    # Conflicting reported amounts are strong evidence these are different events,
    # even if both headlines mention the same round name.
    if left_amounts and right_amounts and not (left_amounts & right_amounts):
        return False
    # A same-day, identical normalized headline for the same tracked company,
    # with compatible country and event type, is strong cross-source evidence
    # even when the headline omits an amount or named round.
    if shared_companies and distance == 0 and left_title == right_title:
        return True

    # Otherwise require a shared tracked company and a shared transaction-specific fact.
    if not shared_companies or not (left_anchors & right_anchors):
        return False

    left_tokens, right_tokens = set(left_title.split()), set(right_title.split())
    overlap = len(left_tokens & right_tokens) / max(1, len(left_tokens | right_tokens))
    similarity = SequenceMatcher(None, left_title, right_title).ratio()
    return similarity >= 0.45 or overlap >= 0.30


def _merge_alert(prior: dict, incoming: dict) -> None:
    prior["duplicate_reports_merged"] = prior.get("duplicate_reports_merged", 0) + 1 + incoming.get("duplicate_reports_merged", 0)
    prior["why"] = sorted(set(prior.get("why", []) + incoming.get("why", [])))
    sources = prior.get("sources", []) + incoming.get("sources", [])
    unique = {}
    for source in sources:
        key = _canonical_url(source.get("url")) or source.get("url") or (source.get("publisher"), source.get("title"))
        unique[key] = source
    prior["sources"] = list(unique.values())[:10]
    prior["source_count"] = max(prior.get("source_count", 0), incoming.get("source_count", 0), len(unique))
    prior["countries"] = sorted({str(x).upper() for x in prior.get("countries", []) + incoming.get("countries", []) if x})
    if not prior.get("country"):
        prior["country"] = incoming.get("country")
    if not prior.get("url"):
        prior["url"] = incoming.get("url")
    if not prior.get("publisher"):
        prior["publisher"] = incoming.get("publisher")
    prior_stories = prior.get("independent_stories")
    incoming_stories = incoming.get("independent_stories")
    if isinstance(incoming_stories, int) and (not isinstance(prior_stories, int) or incoming_stories > prior_stories):
        prior["independent_stories"] = incoming_stories
    tiers = {prior.get("verification"), incoming.get("verification")}
    if "corroborated" in tiers:
        prior["verification"] = "corroborated"
    elif not prior.get("verification"):
        prior["verification"] = incoming.get("verification")


def matches(wl: dict, events: Iterable[dict], deals: Iterable[dict], since: Optional[str] = None,
            limit: int = 200) -> list[dict]:
    """Matched alerts, newest first; same-ID, syndicated, and paraphrased cross-source duplicates are aggressively merged."""
    by_key: dict[str, dict] = {}
    identity_to_key: dict[str, str] = {}
    for kind, records, date_key in (("event", events, "day"), ("deal", deals, "announced")):
        for record in records:
            day = record.get(date_key) or ""
            if since and day < since:
                continue
            reasons = matches_event(record, wl) if kind == "event" else matches_deal(record, wl)
            if not reasons:
                continue
            record_id = str(record.get("id") or "")
            if not record_id:
                continue
            key = f"{kind}:{record_id}"
            if kind == "event":
                alert = {"kind": kind, "id": record_id, "day": record.get("day"),
                         "title": record.get("headline") or "", "signal_type": record.get("signal_type"),
                         "url": record.get("url"), "publisher": record.get("publisher"), "why": reasons}
            else:
                sources = record.get("sources") if isinstance(record.get("sources"), list) else []
                primary = next((s for s in sources if isinstance(s, dict) and (s.get("url") or s.get("publisher"))), {})
                alert = {"kind": kind, "id": record_id, "day": record.get("announced"),
                         "title": record.get("headline") or "", "deal_type": record.get("deal_type"),
                         "amount_usd": record.get("amount_usd"), "url": primary.get("url"),
                         "publisher": primary.get("publisher"), "why": reasons}
            alert = _evidence(alert, record)
            alert["duplicate_reports_merged"] = 0
            identity_key = next((identity_to_key[f"{kind}|{k}"] for k in _identity_keys(alert) if f"{kind}|{k}" in identity_to_key), None)
            if not identity_key:
                identity_key = next((existing_key for existing_key, existing_alert in by_key.items()
                                     if _is_duplicate_alert(existing_alert, alert)), None)
            if key in by_key:
                _merge_alert(by_key[key], alert)
                for identity in _identity_keys(alert):
                    identity_to_key[f"{kind}|{identity}"] = key
                continue
            if identity_key and identity_key in by_key:
                _merge_alert(by_key[identity_key], alert)
                for identity in _identity_keys(alert):
                    identity_to_key[f"{kind}|{identity}"] = identity_key
                continue
            by_key[key] = alert
            for identity in _identity_keys(alert):
                identity_to_key[f"{kind}|{identity}"] = key
    out = list(by_key.values())
    out.sort(key=lambda a: a.get("day") or "", reverse=True)
    return out[:max(0, limit)]


# ── Price moves ──────────────────────────────────────────────────────────────────

_TICKER = re.compile(r"^[A-Z0-9.&-]{2,12}$")


def _quote_matches(company: str, quote: dict) -> bool:
    """A followed company is this listing: its name as a phrase in the listing's name (Dangote Cement), the
    listing's name as a phrase in it (MTN Nigeria in MTN Nigeria Communications), or the ticker typed as one."""
    c = company.strip()
    name = str(quote.get("name") or "").strip()
    if not c or not name:
        return False
    if _TICKER.match(c) and c.upper() == str(quote.get("symbol") or "").upper():
        return True
    if len(c) >= 4 and _phrase(c).search(name):
        return True
    if " " in name:
        return len(name) >= 6 and bool(_phrase(name).search(c))
    # A one-word listing (Safaricom) matches a followed name that starts with it (Safaricom PLC), not one that only
    # contains it somewhere.
    return len(name) >= 5 and c.split()[0].lower() == name.lower()


def price_moves(wl: dict, quotes: dict[str, list[dict]], exchanges: dict[str, dict]) -> list[dict]:
    """Alerts for followed listed companies whose latest close moved by at least the watchlist's threshold.

    `quotes` is the daily snapshot ({exchange: rows}); `exchanges` gives each exchange's name and currency. Only a
    listing's own latest close counts (no stale prices), with a price and, where the exchange reports it, at least
    100 shares traded. One alert per listing per trading day, so a move is sent once."""
    pct = wl.get("price_move_pct")
    companies = [c for c in wl.get("companies") or [] if isinstance(c, str) and c.strip()]
    if not pct or not companies:
        return []
    threshold = float(pct) / 100
    out: dict[str, dict] = {}
    for ex, rows in (quotes or {}).items():
        latest = max((r.get("date") or "" for r in rows), default="")
        meta = exchanges.get(ex) or {}
        for q in rows:
            chg, price, day = q.get("chg_1d"), q.get("price"), q.get("date")
            if not isinstance(chg, (int, float)) or not isinstance(price, (int, float)) or price <= 0:
                continue
            if not day or day != latest or abs(chg) < threshold or abs(chg) > 0.6:      # >60% in a day is a data fault
                continue
            vol = q.get("volume")
            if q.get("trades") == 0 or (isinstance(vol, (int, float)) and vol < 100):   # a handful of shares is noise
                continue
            hit = next((c for c in companies if _quote_matches(c, q)), None)
            if not hit:
                continue
            key = f"{ex}:{q.get('symbol') or q.get('name')}:{day}"
            direction = "up" if chg > 0 else "down"
            venue = meta.get("name") or ex.upper()
            currency = meta.get("currency") or ""
            out[key] = {
                "kind": "price", "id": key, "day": day,
                "title": f"{q.get('name')} closed {direction} {abs(chg) * 100:.1f}% on the {venue}",
                "facts_line": " · ".join(b for b in (
                    f"Price move ({q.get('symbol')})" if q.get("symbol") else "Price move",
                    f"close {price:,.2f} {currency}".strip(), day, venue) if b),
                "url": None, "publisher": venue, "change_pct": round(chg * 100, 2), "price": price,
                "currency": currency, "symbol": q.get("symbol"), "exchange": ex,
                "why": [f"company: {hit}", f"moved {abs(chg) * 100:.1f}% (threshold {float(pct):g}%)"],
            }
    return sorted(out.values(), key=lambda a: abs(a["change_pct"]), reverse=True)


# ── Country signals ─────────────────────────────────────────────────────────────

FX_MOVE_ALERT = 0.05          # a currency 5% weaker or stronger against the dollar within a week
ELECTION_NOTICE_DAYS = 7


def country_signals(wl: dict, signals: dict[str, dict], today: str) -> list[dict]:
    """Alerts for followed countries beyond deals and events: a change of risk tier, a new policy-rate decision, a
    sharp weekly currency move, and an election within a week. `signals` maps ISO codes to:
      risk: {"tier", "previous_tier", "date"}; policy: {"rate", "date", "source"};
      fx: {"currency", "change", "per_usd", "date"}; elections: [{"label", "date"}].
    Each alert's id names the fact (country, signal and its date or value), so each is sent once."""
    out = []
    for code in [c for c in wl.get("countries") or [] if isinstance(c, str)]:
        sig = signals.get(code.upper()) or {}
        name = sig.get("name") or code.upper()
        risk = sig.get("risk") or {}
        if risk.get("tier") and risk.get("previous_tier") and risk["tier"] != risk["previous_tier"]:
            out.append({"kind": "country", "id": f"{code}:risk:{risk.get('date')}:{risk['tier']}", "day": risk.get("date"),
                        "title": f"{name}: country risk moved from {risk['previous_tier']} to {risk['tier']}",
                        "url": f"https://deal-intelligence.app/countries/{code.upper()}", "publisher": "Deal Intelligence",
                        "why": [f"country: {code.upper()}", "risk tier changed"]})
        policy = sig.get("policy") or {}
        rate, previous = policy.get("rate"), policy.get("previous")
        if rate is not None and previous is not None and abs(float(rate) - float(previous)) >= 0.01:
            # The rate itself changed against a week ago: one alert per change.
            way = "raised" if rate > previous else "cut"
            out.append({"kind": "country", "id": f"{code}:policy:{previous:g}->{rate:g}:{policy.get('month')}",
                        "day": policy.get("today") or policy.get("date"),
                        "title": f"{name}: policy rate {way} from {previous:g}% to {rate:g}% ({policy.get('source') or 'central bank'})",
                        "url": policy.get("source_url"), "publisher": policy.get("source") or "Central bank",
                        "why": [f"country: {code.upper()}", "policy rate changed"]})
        elif rate is not None and policy.get("date") and policy.get("recent"):
            # A dated decision in the last fortnight, a hold included.
            out.append({"kind": "country", "id": f"{code}:policy:{policy['date']}:{rate}", "day": policy["date"],
                        "title": f"{name}: policy rate decision, {rate:g}% ({policy.get('source') or 'central bank'}, {policy['date']})",
                        "url": policy.get("source_url"), "publisher": policy.get("source") or "Central bank",
                        "why": [f"country: {code.upper()}", "policy-rate decision"]})
        fx = sig.get("fx") or {}
        if isinstance(fx.get("change"), (int, float)) and abs(fx["change"]) >= FX_MOVE_ALERT:
            way = "weakened" if fx["change"] > 0 else "strengthened"
            out.append({"kind": "country", "id": f"{code}:fx:{fx.get('date')}", "day": fx.get("date"),
                        "title": f"{name}: the {fx.get('currency')} {way} {abs(fx['change']) * 100:.1f}% against the dollar this week",
                        "url": f"https://deal-intelligence.app/countries/{code.upper()}", "publisher": "Deal Intelligence",
                        "why": [f"country: {code.upper()}", f"currency moved {abs(fx['change']) * 100:.1f}% in a week"]})
        for e in sig.get("elections") or []:
            days = (datetime.fromisoformat(e["date"]) - datetime.fromisoformat(today)).days
            if 0 <= days <= ELECTION_NOTICE_DAYS:
                out.append({"kind": "country", "id": f"{code}:election:{e['date']}", "day": today,
                            "title": f"{name}: {e['label']} in {days} day{'s' if days != 1 else ''} ({e['date']})",
                            "url": e.get("page") and f"https://deal-intelligence.app{e['page']}", "publisher": "Deal Intelligence",
                            "why": [f"country: {code.upper()}", "election this week"]})
    for a in out:
        a["facts_line"] = " · ".join(b for b in ("Country signal", a.get("day"), a.get("publisher")) if b)
    return out


def quality_metrics(alerts: list[dict]) -> dict:
    """Descriptive coverage metrics, not estimates of precision or factual accuracy."""
    count = len(alerts)
    with_source = sum(bool(a.get("url") or a.get("sources")) for a in alerts)
    with_independent_evidence = sum(
        isinstance(a.get("independent_stories"), int) and a["independent_stories"] >= 2 for a in alerts
    )
    known_verification = sum(bool(a.get("verification")) for a in alerts)
    duplicate_reports_merged = sum(max(0, int(a.get("duplicate_reports_merged") or 0)) for a in alerts)
    return {
        "alert_count": count,
        "duplicate_reports_merged": duplicate_reports_merged,
        "with_source_evidence": with_source,
        "source_evidence_coverage_pct": round(100 * with_source / count, 1) if count else None,
        "with_two_or_more_independent_stories": with_independent_evidence,
        "with_verification_label": known_verification,
        "accuracy_estimate": None,
        "note": "Coverage describes available metadata; it is not a measured accuracy or confidence score.",
    }


def rss(wl: dict, alerts: list[dict], link: str) -> str:
    """RSS 2.0 feed of a watchlist's alerts."""
    def item(a: dict) -> str:
        try:
            pub = format_datetime(datetime.fromisoformat(a["day"]).replace(tzinfo=timezone.utc)) if a.get("day") else ""
        except ValueError:
            pub = ""
        label = (a.get("signal_type") or a.get("deal_type") or a["kind"]).replace("_", " ")
        desc = f"{label}. Matched on {'; '.join(a['why'])}." + (f" Source: {a['publisher']}." if a.get("publisher") else "")
        return (f"<item><title>{html.escape(a.get('title') or '')}</title>"
                f"<link>{html.escape(a.get('url') or link)}</link>"
                f"<guid isPermaLink=\"false\">{html.escape(a['kind'] + ':' + a['id'])}</guid>"
                f"<pubDate>{pub}</pubDate><description>{html.escape(desc)}</description></item>")
    return ("<?xml version=\"1.0\" encoding=\"UTF-8\"?><rss version=\"2.0\"><channel>"
            f"<title>{html.escape(wl.get('name') or 'Watchlist')} | Deal Intelligence</title>"
            f"<link>{html.escape(link)}</link>"
            "<description>Corporate events and deals matching this watchlist.</description>"
            + "".join(item(a) for a in alerts[:100]) + "</channel></rss>")




def alert_fingerprint(alert: dict) -> str:
    """Fingerprint meaningful alert facts so material corrections can be re-alerted."""
    if alert.get("kind") in ("price", "country"):   # the id already names the fact; sent once
        return hashlib.sha256(f"{alert.get('kind')}|{alert.get('id')}".encode("utf-8")).hexdigest()
    source_count = alert.get("source_count")
    evidence_bucket = None
    if isinstance(source_count, int):
        evidence_bucket = "multiple" if source_count >= 2 else ("single" if source_count == 1 else "none")
    material = {
        "kind": alert.get("kind"),
        "title": alert.get("title"),
        "day": alert.get("day"),
        "type": alert.get("signal_type") or alert.get("deal_type"),
        "amount_usd": alert.get("amount_usd"),
        "verification": alert.get("verification"),
        "independent_stories": alert.get("independent_stories"),
        "evidence_bucket": evidence_bucket,
        "why": sorted(alert.get("why") or []),
    }
    canonical = json.dumps(material, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()




def delivery_due(frequency: str, now: Optional[datetime] = None,
                 last_delivered_at: Optional[str] = None) -> bool:
    """Daily webhooks run every ingestion; weekly digests run once per Friday UTC."""
    if frequency == "daily":
        return True
    if frequency != "weekly":
        return False
    current = now or datetime.now(timezone.utc)
    if current.weekday() != 4:
        return False
    if last_delivered_at:
        try:
            previous = datetime.fromisoformat(last_delivered_at.replace("Z", "+00:00"))
            if previous.isocalendar()[:2] == current.isocalendar()[:2]:
                return False
        except ValueError:
            pass
    return True


def delivery_idempotency_key(wl_id: str, alerts: list[dict]) -> str:
    """Stable key for the same watchlist/event batch across retries."""
    keys = sorted(f"{a.get('kind', '')}:{a.get('id', '')}:{alert_fingerprint(a)}" for a in alerts)
    digest = hashlib.sha256((str(wl_id) + "|" + "|".join(keys)).encode("utf-8")).hexdigest()
    return "deal-intel-" + digest[:40]


async def deliver_webhook(url: str, payload: dict, idempotency_key: str) -> dict:
    """Bounded retry for transient webhook errors; never follows redirects."""
    last_status = None
    last_error = None
    for attempt in range(1, 4):
        try:
            async with httpx.AsyncClient(timeout=6.0, follow_redirects=False) as client:
                response = await client.post(
                    url, json=payload,
                    headers={"Idempotency-Key": idempotency_key, "X-Deal-Intel-Delivery": idempotency_key},
                )
            last_status = response.status_code
            if 200 <= response.status_code < 300:
                return {"delivered": True, "attempts": attempt, "status_code": last_status, "error": None}
            last_error = f"http_{response.status_code}"
            if response.status_code < 500 and response.status_code not in (408, 425, 429):
                break
        except (httpx.TimeoutException, httpx.NetworkError, httpx.ProtocolError) as exc:
            last_error = type(exc).__name__
        if attempt < 3:
            await asyncio.sleep(0.5 * attempt)
    return {"delivered": False, "attempts": attempt, "status_code": last_status, "error": last_error}



def webhook_payload(wl: dict, alerts: list[dict], link: str) -> dict:
    return {"watchlist": {"id": str(wl.get("id")), "name": wl.get("name"), "url": link},
            "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "alerts": alerts}


_PRIVATE_HOST = re.compile(r"^(localhost|127\.|10\.|192\.168\.|172\.(1[6-9]|2\d|3[01])\.|0\.|169\.254\.|\[?::1|\[?f[cd])",
                           re.IGNORECASE)


def valid_webhook(url: Optional[str]) -> bool:
    """HTTPS to a public host only (no internal addresses)."""
    if not url:
        return True
    m = re.match(r"^https://([^/:?#]+)", url.strip())
    return bool(m) and not _PRIVATE_HOST.match(m.group(1)) and "." in m.group(1) and len(url) <= 500
