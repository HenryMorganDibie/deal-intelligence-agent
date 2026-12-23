"""Sovereign debt for the 54 African countries, from World Bank data only.

Two sources, both fetched by `refresh()` into src/data/country_debt.json and read from there at request time:

  * World Development Indicators (annual): public and publicly guaranteed (PPG) external debt, its debt service,
    central government debt as a share of GDP, IBRD and IDA lending, IMF credit, short-term external debt.
  * The World Bank's Quarterly Public Sector Debt database (QPSD): central government debt split by creditor
    (domestic or external), currency (domestic or foreign), instrument (debt securities or loans) and maturity (short
    term, long term due within a year, long term due after a year), as a share of GDP. Only the countries that report to
    it are covered (ten African countries at the time of writing); the rest have no quarterly breakdown, which the
    result says instead of estimating one.

Nothing here is estimated or derived. A figure is shown as the source publishes it, with its year or quarter.
"""
from __future__ import annotations

import json
import logging
import time
from pathlib import Path
from typing import Optional

import httpx

log = logging.getLogger(__name__)

PATH = Path(__file__).resolve().parent.parent / "data" / "country_debt.json"

WDI = {
    "DT.DOD.DPPG.CD": ("Public and publicly guaranteed external debt", "US$"),
    "DT.TDS.DPPG.CD": ("Debt service on public and publicly guaranteed external debt", "US$"),
    "GC.DOD.TOTL.GD.ZS": ("Central government debt, total", "% of GDP"),
    "DT.DOD.MWBG.CD": ("IBRD loans and IDA credits", "US$"),
    "DT.DOD.DIMF.CD": ("Use of IMF credit", "US$"),
    "DT.DOD.DSTC.CD": ("Short-term external debt", "US$"),
}
# QPSD indicators: central government, nominal value, % of GDP.
QPSD = {
    "total": "DP.DOD.DECT.CR.CG.Z1",
    "domestic_creditors": "DP.DOD.DECD.CR.CG.Z1",
    "external_creditors": "DP.DOD.DECX.CR.CG.Z1",
    "domestic_currency": "DP.DOD.DECN.CR.CG.Z1",
    "foreign_currency": "DP.DOD.DECF.CR.CG.Z1",
    "debt_securities": "DP.DOD.DLDS.CR.CG.Z1",
    "loans": "DP.DOD.DLLO.CR.CG.Z1",
    "short_term": "DP.DOD.DSTC.CR.CG.Z1",
    "long_term_due_within_year": "DP.DOD.DLTC.CR.L1.CG.Z1",
    "long_term_due_after_year": "DP.DOD.DLTC.CR.M1.CG.Z1",
}
SINCE = 2005
NOT_COVERED = [
    {"item": "Bond-by-bond issuance and maturity schedule",
     "reason": "No free public source lists each government bond or Eurobond with its maturity date. The quarterly "
               "maturity split, shown where a country reports one, is the closest published measure."},
    {"item": "Debt-service calendar",
     "reason": "The World Bank publishes debt service paid each year, not the dates of payments still to come."},
]


def refresh(path: Path = PATH, until: Optional[int] = None) -> dict:
    """Download every series for all 54 countries and write the committed snapshot. A series that comes back empty
    keeps the previous snapshot unchanged: a partial refresh never replaces known-good data."""
    from src.engines.country_risk import _fetch_indicator
    until = until or time.gmtime().tm_year + 1
    wdi: dict[str, dict] = {}
    qpsd: dict[str, dict] = {}
    with httpx.Client(timeout=120, follow_redirects=True) as client:
        for code in WDI:
            wdi[code] = _fetch_indicator(client, code, None, SINCE, until)
        for key, code in QPSD.items():
            qpsd[key] = _fetch_indicator(client, code, 20, SINCE, until)
    empty = [c for c, v in wdi.items() if not v] + [k for k in ("total", "domestic_creditors", "external_creditors") if not qpsd[k]]
    if empty:
        raise RuntimeError("World Bank debt refresh returned nothing for: " + ", ".join(empty) + "; snapshot left unchanged.")
    snapshot = {"retrieved": time.strftime("%Y-%m-%d", time.gmtime()), "wdi": wdi, "qpsd": qpsd,
                "source": "World Bank World Development Indicators and Quarterly Public Sector Debt database"}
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


def _latest(series: dict | None) -> Optional[dict]:
    years = {y: v for y, v in (series or {}).items() if v is not None}
    if not years:
        return None
    year = max(years, key=lambda y: int(y[:4]) * 10 + (int(y[5]) if len(y) > 5 else 0))
    return {"period": year, "value": years[year]}


def _history(series: dict | None, n: int = 12) -> list[dict]:
    keys = sorted((series or {}), key=lambda y: (int(y[:4]), y))
    return [{"period": k, "value": series[k]} for k in keys if series[k] is not None][-n:]


def profile(iso3: str, snapshot: Optional[dict] = None, outlook: Optional[dict] = None) -> dict:
    """Sovereign debt for one country: annual World Bank series, the IMF gross government debt row from the outlook
    already on the page, and the quarterly central government breakdown where the country reports one."""
    snap = snapshot if snapshot is not None else load()
    annual = []
    for code, (label, unit) in WDI.items():
        series = ((snap.get("wdi") or {}).get(code) or {}).get(iso3)
        latest = _latest(series)
        if latest:
            annual.append({"code": code, "label": label, "unit": unit, "latest": latest, "history": _history(series),
                           "source": "World Bank World Development Indicators"})
    imf = next((r for r in (outlook or {}).get("rows") or [] if r.get("indicator") == "GGXWDG_NGDP"), None)
    imf_row = None
    if imf:
        imf_row = {"label": "General government gross debt", "unit": "% of GDP", "values": imf["values"],
                   "projected_from": (outlook or {}).get("projected_from"), "source": "IMF World Economic Outlook"}
    quarterly = None
    totals = ((snap.get("qpsd") or {}).get("total") or {}).get(iso3)
    latest = _latest(totals)
    if latest:
        period = latest["period"]
        parts = {key: (((snap.get("qpsd") or {}).get(key) or {}).get(iso3) or {}).get(period) for key in QPSD}
        quarterly = {
            "period": period, "unit": "% of GDP", "basis": "Central government debt, nominal value",
            "total": parts["total"],
            "by_creditor": {"domestic": parts["domestic_creditors"], "external": parts["external_creditors"]},
            "by_currency": {"domestic": parts["domestic_currency"], "foreign": parts["foreign_currency"]},
            "by_instrument": {"debt_securities": parts["debt_securities"], "loans": parts["loans"]},
            "by_maturity": {"short_term": parts["short_term"], "long_term_due_within_year": parts["long_term_due_within_year"],
                            "long_term_due_after_year": parts["long_term_due_after_year"]},
            "history": [{"period": h["period"], "total": h["value"],
                         "domestic": (((snap.get("qpsd") or {}).get("domestic_creditors") or {}).get(iso3) or {}).get(h["period"]),
                         "external": (((snap.get("qpsd") or {}).get("external_creditors") or {}).get(iso3) or {}).get(h["period"])}
                        for h in _history(totals, 12)],
            "note": "Components are published separately by the World Bank and are not forced to add up to the total. "
                    "Debt securities and loans are two of several instruments.",
            "source": "World Bank Quarterly Public Sector Debt database",
        }
    status = "available" if quarterly and annual else "partial" if annual or imf_row else "not_available"
    return {"status": status, "annual": annual, "imf_gross_debt": imf_row, "quarterly": quarterly,
            "quarterly_reason": None if quarterly else "This country does not report to the World Bank's quarterly public "
                                                       "sector debt database, so no creditor, currency or maturity split is shown.",
            "not_covered": NOT_COVERED, "retrieved": snap.get("retrieved"),
            "sources": [{"name": "World Bank World Development Indicators", "url": "https://data.worldbank.org/"},
                        {"name": "World Bank Quarterly Public Sector Debt database",
                         "url": "https://www.worldbank.org/en/programs/debt-statistics/qpsd"}]}
