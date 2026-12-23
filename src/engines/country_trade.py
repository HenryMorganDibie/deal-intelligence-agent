"""Goods trade for the 54 African countries, from UN Comtrade.

`refresh()` reads each country's own declarations (the country as reporter) from the UN Comtrade public API and writes
src/data/country_trade.json; the country page reads that file. For every country that has declared:

  * exports and imports of goods to the world for each of the last eight years (annual, current US$);
  * its trade partners in the latest year with data: top ten for exports and for imports, each as a share of the
    country's own total, with partners named by the UN's country list (regional residual groups such as "Other Asia,
    nes" are left out, so the shares of the ten need not add up to 100%);
  * its top commodity chapters (HS two-digit) in that year, by value.

Values are as Comtrade publishes them: exports are FOB, imports CIF. Nothing is estimated or mirrored from partner
countries' reports; a country with no declaration shows that instead of a figure.
"""
from __future__ import annotations

import json
import logging
import time
from pathlib import Path
from typing import Optional

import httpx

log = logging.getLogger(__name__)

PATH = Path(__file__).resolve().parent.parent / "data" / "country_trade.json"
API = "https://comtradeapi.un.org/public/v1/preview/C/A/HS"
REFERENCE = "https://comtradeapi.un.org/files/v1/app/reference/{}.json"
YEARS_BACK = 8
TOP = 10
PRODUCTS = 8
_PARAMS = {"partner2Code": 0, "customsCode": "C00", "motCode": 0}
_PAUSE = 3.5            # seconds between calls: the public preview API is shared and rate limited


def _get_json(client: httpx.Client, url: str, params: Optional[dict] = None) -> dict:
    for attempt in range(5):
        try:
            r = client.get(url, params=params)
            if r.status_code == 429:
                time.sleep(min(60, 8 * (attempt + 1)))
                continue
            if 400 <= r.status_code < 500:
                raise RuntimeError(f"UN Comtrade refused {url.rsplit('/', 1)[-1]}: HTTP {r.status_code}")
            r.raise_for_status()
            return r.json()
        except (httpx.HTTPError, ValueError) as e:
            log.warning("comtrade %s attempt %d failed: %s", url.rsplit("/", 1)[-1], attempt + 1, e)
            time.sleep(2 ** attempt)
    raise RuntimeError(f"UN Comtrade did not answer {url.rsplit('/', 1)[-1]}")


def _rows(client: httpx.Client, **params) -> list[dict]:
    time.sleep(_PAUSE)
    return _get_json(client, API, {**_PARAMS, **params}).get("data") or []


def _value(row: dict) -> Optional[float]:
    v = row.get("primaryValue")
    return float(v) if isinstance(v, (int, float)) and v > 0 else None


def reporter_codes(client: httpx.Client) -> dict[str, int]:
    """ISO3 -> UN reporter code for the 54 countries."""
    from src.data.africa_countries import COUNTRIES
    ours = {c.iso3 for c in COUNTRIES}
    ref = _get_json(client, REFERENCE.format("Reporters")).get("results") or []
    return {r["reporterCodeIsoAlpha3"]: int(r["id"]) for r in ref if r.get("reporterCodeIsoAlpha3") in ours}


def _partner_names(client: httpx.Client) -> dict[int, tuple[str, str]]:
    ref = _get_json(client, REFERENCE.format("partnerAreas")).get("results") or []
    return {int(p["id"]): (p.get("PartnerDesc") or p.get("text"), p["PartnerCodeIsoAlpha3"]) for p in ref
            if not p.get("isGroup") and p.get("PartnerCodeIsoAlpha3") and not str(p["PartnerCodeIsoAlpha3"]).startswith("_")}


def _chapter_names(client: httpx.Client) -> dict[str, str]:
    ref = _get_json(client, REFERENCE.format("HS")).get("results") or []
    return {x["id"]: x["text"].split(" - ", 1)[-1] for x in ref if len(str(x.get("id"))) == 2 and x.get("aggrLevel") == 2}


def _reporter(client: httpx.Client, iso3: str, code: int, names: dict, chapters: dict, this_year: int) -> Optional[dict]:
    series: dict[int, dict] = {}
    empty_run = 0
    # The public API answers one year a call. Newest first: a country with nothing in its four latest years has not
    # declared recently, and the older years are not read.
    for y in range(this_year - 1, this_year - 1 - YEARS_BACK, -1):
        got = False
        for r in _rows(client, reporterCode=code, period=y, partnerCode=0, cmdCode="TOTAL", flowCode="X,M"):
            v = _value(r)
            if v is not None and r.get("flowCode") in ("X", "M"):
                series.setdefault(int(r["period"]), {})["exports" if r["flowCode"] == "X" else "imports"] = v
                got = True
        empty_run = 0 if got else empty_run + 1
        if not series and empty_run >= 4:
            return None
    if not series:
        return None
    year = max(series)
    world = series[year]
    partners: dict[str, list] = {"exports": [], "imports": []}
    for r in _rows(client, reporterCode=code, period=year, cmdCode="TOTAL", flowCode="X,M"):
        pc = int(r.get("partnerCode") or 0)
        v = _value(r)
        if pc == 0 or pc == code or v is None or pc not in names:
            continue
        flow = "exports" if r.get("flowCode") == "X" else "imports"
        total = world.get(flow)
        partners[flow].append({"name": names[pc][0], "iso3": names[pc][1], "value": v,
                               "share": round(v / total, 4) if total else None})
    for flow in partners:
        partners[flow] = sorted(partners[flow], key=lambda p: -p["value"])[:TOP]
    products: dict[str, list] = {"exports": [], "imports": []}
    for r in _rows(client, reporterCode=code, period=year, partnerCode=0, cmdCode="AG2", flowCode="X,M"):
        cmd = str(r.get("cmdCode"))
        v = _value(r)
        if v is None or cmd not in chapters or cmd == "99":
            continue
        flow = "exports" if r.get("flowCode") == "X" else "imports"
        total = world.get(flow)
        products[flow].append({"code": cmd, "name": chapters[cmd], "value": v, "share": round(v / total, 4) if total else None})
    for flow in products:
        products[flow] = sorted(products[flow], key=lambda p: -p["value"])[:PRODUCTS]
    return {"iso3": iso3, "reporter_code": code, "latest_year": year,
            "series": [{"year": y, **series[y]} for y in sorted(series)], "partners": partners, "products": products}


def refresh(path: Path = PATH, only: Optional[list[str]] = None, this_year: Optional[int] = None) -> dict:
    """Read every country (or `only`) and write the snapshot. A country that fails keeps its previous entry; a
    country Comtrade has no declaration from is recorded as having none."""
    this_year = this_year or time.gmtime().tm_year
    try:
        old = json.loads(path.read_text())
    except (OSError, ValueError):
        old = {}
    countries = dict(old.get("countries") or {})
    none_declared = set(old.get("no_declaration") or [])
    failed = []
    with httpx.Client(timeout=60, follow_redirects=True) as client:
        codes = reporter_codes(client)
        names = _partner_names(client)
        chapters = _chapter_names(client)
        for iso3, code in sorted(codes.items()):
            if only and iso3 not in only:
                continue
            try:
                entry = _reporter(client, iso3, code, names, chapters, this_year)
            except RuntimeError as e:
                log.warning("trade refresh kept the old entry for %s: %s", iso3, e)
                failed.append(iso3)
                continue
            if entry:
                countries[iso3] = entry
                none_declared.discard(iso3)
            else:
                countries.pop(iso3, None)
                none_declared.add(iso3)
    snapshot = {"retrieved": time.strftime("%Y-%m-%d", time.gmtime()), "countries": countries,
                "no_declaration": sorted(none_declared), "failed_last_run": failed,
                "source": "UN Comtrade (public API), goods, HS classification, annual, as declared by each reporter",
                "basis": "Current US$. Exports FOB, imports CIF, as Comtrade publishes them."}
    path.write_text(json.dumps(snapshot, indent=0, sort_keys=True))
    return snapshot


_CACHE: dict = {}


def load(path: Path = PATH) -> dict:
    if path != PATH:
        try:
            return json.loads(path.read_text())
        except (OSError, ValueError):
            return {}
    if "snap" not in _CACHE:
        try:
            _CACHE["snap"] = json.loads(path.read_text())
        except (OSError, ValueError):
            _CACHE["snap"] = {}
    return _CACHE["snap"]


def profile(iso3: str, snapshot: Optional[dict] = None) -> dict:
    """Trade intelligence for one country, or the reason there is none."""
    snap = snapshot if snapshot is not None else load()
    entry = (snap.get("countries") or {}).get(iso3)
    sources = [{"name": "UN Comtrade", "url": "https://comtradeplus.un.org/"}]
    if not entry:
        reason = ("UN Comtrade holds no annual goods trade declaration from this country for its latest four years, "
                  "and no figure is estimated or taken from other countries' reports."
                  if iso3 in (snap.get("no_declaration") or []) else
                  "Trade data for this country has not been loaded yet.")
        return {"status": "not_available", "reason": reason, "sources": sources}
    latest = entry["series"][-1]
    balance = (latest["exports"] - latest["imports"]) if latest.get("exports") and latest.get("imports") else None
    return {"status": "available", "latest_year": entry["latest_year"], "series": entry["series"],
            "balance_usd": balance, "partners": entry["partners"], "products": entry["products"],
            "basis": snap.get("basis"), "retrieved": snap.get("retrieved"), "sources": sources,
            "note": "As declared by the country to the UN. The partner shares are of the country's own total and the ten "
                    "shown need not add up to it."}
