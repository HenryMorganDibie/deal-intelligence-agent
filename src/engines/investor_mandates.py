"""Source-linked investment focus statements and founder approach routes published by selected investors.

Only explicit firm-published statements are represented in src/data/investor_mandates.json. Missing entries mean
that a mandate has not been curated, not that the investor has no mandate.

Each entry may carry an `approach`: the route the firm itself publishes for founders to pitch or make contact
(a pitch form, a programme application or a general contact page), with the page it is on and the date it was
checked. Only firm-level pages are recorded. No individual's name, email address, phone number or profile is held.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

_PATH = Path(__file__).resolve().parent.parent / "data" / "investor_mandates.json"

ROUTES = ("pitch_form", "programme_application", "contact_page", "no_unsolicited", "not_stated")


def _key(value: str) -> str:
    return re.sub(r"[^a-z0-9]+", "", value.casefold())


def _load() -> tuple[dict, ...]:
    with _PATH.open(encoding="utf-8") as handle:
        return tuple(json.load(handle))


_MANDATES = _load()

_BY_NAME = {
    _key(name): mandate
    for mandate in _MANDATES
    for name in (mandate["name"], *mandate.get("aliases", ()))
}


def all_mandates() -> list[dict]:
    """Every curated entry, as copies."""
    return [get(m["name"]) for m in _MANDATES]


def get(name: str) -> dict | None:
    """Return a copy of the source-backed mandate, if one is curated."""
    mandate = _BY_NAME.get(_key(name))
    if not mandate:
        return None
    approach = mandate.get("approach")
    return {**mandate,
            "aliases": list(mandate.get("aliases", [])),
            "geographies": list(mandate.get("geographies", [])),
            "stages": list(mandate.get("stages", [])),
            "sectors": list(mandate.get("sectors", [])),
            "sources": [dict(s) for s in mandate["sources"]],
            "approach": dict(approach) if approach else None}
