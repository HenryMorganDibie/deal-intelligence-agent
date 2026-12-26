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


_AUTO_PATH = Path(__file__).resolve().parent.parent / "data" / "founder_programmes_auto.json"
_REQUIRED = ("name", "kind", "run_by", "offer_text", "equity_taken", "who_can_apply", "route", "url", "note", "sources",
             "evidence_note", "checked_on")


def _load() -> tuple[dict, ...]:
    with _PATH.open(encoding="utf-8") as handle:
        return tuple(json.load(handle))


def load_auto() -> dict:
    """What the weekly job keeps in src/data/founder_programmes_auto.json: programmes it found ("added"), curated
    entries whose wording it re-read from a changed page ("refreshed"), programmes it removed ("dropped") and a count of
    consecutive weeks each added programme failed to qualify or be read ("misses")."""
    try:
        with _AUTO_PATH.open(encoding="utf-8") as handle:
            data = json.load(handle)
    except (OSError, ValueError):
        data = {}
    data = data if isinstance(data, dict) else {}
    return {"added": list(data.get("added") or []), "dropped": list(data.get("dropped") or []),
            "misses": dict(data.get("misses") or {}), "refreshed": dict(data.get("refreshed") or {})}


def save_auto(data: dict) -> None:
    with _AUTO_PATH.open("w", encoding="utf-8") as handle:
        json.dump(data, handle, indent=2, sort_keys=True, ensure_ascii=False)
        handle.write("\n")


def _valid_auto(entry: dict) -> bool:
    return (isinstance(entry, dict) and all(entry.get(k) for k in _REQUIRED) and entry["kind"] in KINDS
            and entry["equity_taken"] in EQUITY and entry["route"] in ROUTES and isinstance(entry["sources"], list)
            and str(entry["url"]).startswith("https://"))


_REFRESHABLE = ("offer_text", "who_can_apply", "equity_taken", "route", "note", "evidence_note", "checked_on")


def _merge() -> tuple[dict, ...]:
    """Curated entries, with the wording the weekly job re-read from a changed page laid over them, then the programmes
    the job added. An invalid or duplicate automatic entry is ignored."""
    auto = load_auto()
    out: list[dict] = []
    for entry in _load():
        over = auto["refreshed"].get(entry["name"])
        if isinstance(over, dict):
            entry = {**entry, **{k: over[k] for k in _REFRESHABLE if over.get(k)}, "origin": "auto_refreshed",
                     "refreshed_on": over.get("refreshed_on") or over.get("checked_on")}
        out.append(entry)
    seen = {e["name"].casefold() for e in out} | {e["url"] for e in out}
    for entry in auto["added"]:
        if _valid_auto(entry) and entry["name"].casefold() not in seen and entry["url"] not in seen:
            out.append({**entry, "origin": "auto"})
            seen |= {entry["name"].casefold(), entry["url"]}
    return tuple(out)


_PROGRAMMES = _merge()


def all_programmes() -> list[dict]:
    """Every programme, curated and automatic, as copies. `origin` says which: curated, auto or auto_refreshed."""
    return [{"origin": "curated", **p, "sources": [dict(s) for s in p["sources"]]} for p in _PROGRAMMES]


def curated_programmes() -> list[dict]:
    """The hand-written entries exactly as stored, for the weekly job to compare against."""
    return [{**p, "sources": [dict(s) for s in p["sources"]]} for p in _load()]


def all_with_review(today: str | None = None) -> list[dict]:
    """Every programme with its freshness: entries that are due a re-check or whose page changed go last."""
    from src.engines import founder_programme_checks as checks

    stored = checks.load()
    rows = [{**p, "review": checks.review_state(p, stored, today)} for p in all_programmes()]
    return sorted(rows, key=lambda r: r["review"]["state"] == "reverify")
