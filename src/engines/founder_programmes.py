"""Grants, accelerators and prizes open to African founders, as their own official pages describe them.

Each entry in src/data/founder_programmes.json records the offer in the programme's own words, who can apply, whether
it states that equity is taken, and the page where founders apply, with the date it was checked. Deadlines and whether
a call is open now are deliberately not recorded: they change, so founders are sent to the page.
"""
from __future__ import annotations

import json
from pathlib import Path

_PATH = Path(__file__).resolve().parent.parent / "data" / "founder_programmes.json"

KINDS = ("grant", "accelerator", "fellowship", "competition", "fund")
ROUTES = ("programme_application", "contact_page", "not_stated")
EQUITY = ("yes", "no", "not_stated")


def _load() -> tuple[dict, ...]:
    with _PATH.open(encoding="utf-8") as handle:
        return tuple(json.load(handle))


_PROGRAMMES = _load()


def all_programmes() -> list[dict]:
    """Every curated programme, as copies."""
    return [{**p, "sources": [dict(s) for s in p["sources"]]} for p in _PROGRAMMES]


def all_with_review(today: str | None = None) -> list[dict]:
    """Every programme with its freshness: entries that are due a re-check or whose page changed go last."""
    from src.engines import founder_programme_checks as checks

    stored = checks.load()
    rows = [{**p, "review": checks.review_state(p, stored, today)} for p in all_programmes()]
    return sorted(rows, key=lambda r: r["review"]["state"] == "reverify")
