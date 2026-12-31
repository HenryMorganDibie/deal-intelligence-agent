"""Sources submitted by hand for the deals pipeline.

A submitted source is one specific page (a lender, issuer or ministry release, or a news report) that the
configured feeds did not return. It enters the pipeline as an ordinary feed item, so the same extractor, the same
quality review and the same reclassification rules decide whether it becomes a deal record. Nothing here sets a
deal type, an amount, a stage or a verification status, and a submitted page that the rules reject stays rejected.
"""
from __future__ import annotations

import re
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Iterable, Optional
from urllib.parse import urlparse

from src.utils.storage import load_json, save_json

PATH = Path(__file__).resolve().parents[1] / "data" / "submitted_sources.json"
FEED = "submitted source"
_DASHES = re.compile("[\u2013\u2014]")


def load(path: Path = PATH) -> list[dict]:
    data = load_json(path, list)
    return [e for e in data if isinstance(e, dict)]


def problems(entry: dict, today: Optional[date] = None) -> list[str]:
    """Why an entry cannot be accepted; an empty list means it can."""
    out: list[str] = []
    url = str(entry.get("url") or "").strip()
    parsed = urlparse(url)
    if parsed.scheme.lower() != "https" or not parsed.hostname:
        out.append("the url must be an https address")
    for key in ("title", "publisher"):
        if not str(entry.get(key) or "").strip():
            out.append(f"{key} is required")
    try:
        day = date.fromisoformat(str(entry.get("date") or ""))
        if day > (today or datetime.now(timezone.utc).date()):
            out.append("the date is in the future")
    except ValueError:
        out.append("the date must be an ISO date (YYYY-MM-DD)")
    if any(_DASHES.search(str(entry.get(k) or "")) for k in ("title", "snippet", "publisher")):
        out.append("text must not contain em or en dashes")
    return out


def to_items(entries: Iterable[dict]) -> list[dict]:
    """Feed items in the shape market_feed.to_deals reads."""
    items = []
    for e in entries:
        if problems(e):
            continue
        items.append({
            "title": str(e["title"]).strip(), "snippet": str(e.get("snippet") or "").strip(),
            "date": str(e["date"]), "publisher": str(e["publisher"]).strip(), "url": str(e["url"]).strip(),
            "country_hint": e.get("country_hint") or None, "africa_source": False, "feed": FEED,
        })
    return items


def preview(entry: dict) -> dict:
    """What the pipeline would do with an entry: extraction, then the same review the stored records get."""
    from src.engines import deal_quality, deals
    bad = problems(entry)
    if bad:
        return {"accepted": False, "stage": "validation", "reasons": bad}
    item = to_items([entry])[0]
    deal = deals.extract_deal(item["title"], item["snippet"], published=item["date"], publisher=item["publisher"],
                              url=item["url"], country_hint=item["country_hint"], africa_source=False)
    if not deal:
        return {"accepted": False, "stage": "extraction", "reasons": ["the extractor reads no transaction in the title and snippet"]}
    proposed = deal_quality.review(deal) or deals.reclassify(deal) or {}
    excluded = proposed.get("excluded")
    return {"accepted": not excluded, "stage": "review" if excluded else "accepted",
            "reasons": [excluded] if excluded else [], "deal": {k: deal.get(k) for k in
            ("deal_type", "target", "investor", "amount_usd", "country", "announced")}}


def add(entry: dict, path: Path = PATH) -> dict:
    """Store a valid entry once per url. Returns the stored entry; raises ValueError when it is invalid."""
    bad = problems(entry)
    if bad:
        raise ValueError("; ".join(bad))
    keep = ("url", "title", "date", "publisher", "snippet", "country_hint")
    clean = {k: entry[k] for k in keep if entry.get(k)}
    rows = load(path)
    if any(r.get("url") == clean["url"] for r in rows):
        return next(r for r in rows if r.get("url") == clean["url"])
    rows.append(clean)
    save_json(path, rows, indent=2, ensure_ascii=False)
    return clean
