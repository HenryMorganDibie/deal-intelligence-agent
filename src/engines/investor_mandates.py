"""Source-linked investment focus statements published by selected investors.

Only explicit firm-published statements are represented here. Missing entries mean
that a mandate has not been curated, not that the investor has no mandate.
"""
from __future__ import annotations

import re

_MANDATES = (
    {
        "name": "TLcom Capital",
        "aliases": ("TLcom",),
        "focus": "Africa-focused venture investing in founders with potential to scale globally, from seed through growth.",
        "geographies": ["Africa"],
        "stages": ["Pre-seed", "Seed", "Series A", "Series B"],
        "sectors": [],
        "ticket_size": None,
        "checked_on": "2026-12-19",
        "sources": [
            {"label": "Official portfolio and investment-stage filters", "url": "https://www.tlcomcapital.com/portfolio"},
            {"label": "Official firm homepage", "url": "https://www.tlcomcapital.com/"},
        ],
        "evidence_note": "Geography and stages reflect the firm's published portfolio filters; no cheque-size range is stated here.",
    },
    {
        "name": "Novastar Ventures",
        "aliases": ("Novastar",),
        "focus": "Africa-focused venture capital backing founders building consequential businesses for everyday needs and enduring value.",
        "geographies": ["Africa"],
        "stages": [],
        "sectors": [],
        "ticket_size": None,
        "checked_on": "2026-12-19",
        "sources": [
            {"label": "How we invest", "url": "https://www.novastarventures.com/how-we-invest/"},
            {"label": "Official firm homepage", "url": "https://www.novastarventures.com/"},
        ],
        "evidence_note": "The cited pages describe the firm's investing principles; they do not state a stage or cheque-size limit.",
    },
    {
        "name": "Ventures Platform",
        "aliases": (),
        "focus": "Pan-African venture investing in companies addressing non-consumption, infrastructure gaps, and barriers to access.",
        "geographies": ["Africa"],
        "stages": [],
        "sectors": [],
        "ticket_size": None,
        "checked_on": "2026-12-19",
        "sources": [
            {"label": "Official firm homepage and investment thesis", "url": "https://www.venturesplatform.com/"},
        ],
        "evidence_note": "The firm describes its thesis and African focus; specific stage and cheque-size limits are not stated on this page.",
    },
)


def _key(value: str) -> str:
    return re.sub(r"[^a-z0-9]+", "", value.casefold())


_BY_NAME = {
    _key(name): mandate
    for mandate in _MANDATES
    for name in (mandate["name"], *mandate["aliases"])
}


def get(name: str) -> dict | None:
    """Return a copy of the source-backed mandate, if one is curated."""
    mandate = _BY_NAME.get(_key(name))
    return {**mandate, "sources": list(mandate["sources"])} if mandate else None
