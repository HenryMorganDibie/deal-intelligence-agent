"""Country intelligence primitives built from the platform's existing public datasets.

The module deliberately separates observed facts from interpretation:
- annual macro series retain observation years and indicator-specific direction;
- capital-flow counts distinguish deal records from investor appearances;
- missing observations remain missing and are never coerced to zero;
- scenario outputs are explicitly sensitivities, not forecasts.
"""
from __future__ import annotations

from collections import Counter
from datetime import date, timedelta
from typing import Any

MACRO_INDICATORS = {
    "NY.GDP.MKTP.KD.ZG": {"label": "Real GDP growth", "unit": "%", "direction": "higher_better"},
    "FP.CPI.TOTL.ZG": {"label": "Consumer price inflation", "unit": "%", "direction": "lower_better"},
    "PA.NUS.FCRF": {"label": "Official exchange rate", "unit": "local currency per USD", "direction": "lower_better",
                    "note": "A rise means local-currency depreciation; redenominations can break comparability."},
    "FI.RES.TOTL.MO": {"label": "Foreign reserves", "unit": "months of imports", "direction": "higher_better"},
    "BN.CAB.XOKA.GD.ZS": {"label": "Current account balance", "unit": "% of GDP", "direction": "higher_better"},
    "DT.DOD.DECT.GN.ZS": {"label": "External debt stocks", "unit": "% of GNI", "direction": "lower_better"},
    "NY.GDP.PCAP.CD": {"label": "GDP per capita", "unit": "current US$", "direction": "higher_better"},
    # Context indicators: a rise is neither good nor bad on its own, so the trend reads "rising" or "falling".
    "DT.ODA.ODAT.GN.ZS": {"label": "Net aid received", "unit": "% of GNI", "direction": "context",
                          "note": "Official development assistance only. Humanitarian aid, grants from other sources and "
                                  "development bank lending are not included."},
    "DT.ODA.ODAT.PC.ZS": {"label": "Net aid received per person", "unit": "current US$", "direction": "context"},
    "DT.TDS.DECT.EX.ZS": {"label": "Debt service", "unit": "% of exports", "direction": "lower_better",
                          "note": "External debt service as a share of exports of goods, services and primary income."},
    "GC.REV.XGRT.GD.ZS": {"label": "Government revenue excluding grants", "unit": "% of GDP", "direction": "higher_better",
                          "note": "Coverage is patchy: several countries report no figure, which is shown as missing."},
}

# Where the supplemental Africa API snapshot carries a figure for the same quantity as an annual indicator, it is shown
# beside it when its period is later than the annual observation year. The annual series (history, trend) is unchanged.
CURRENT_TWINS = {
    "FP.CPI.TOTL.ZG": "inflation_cpi_latest_yoy_pct",
    "PA.NUS.FCRF": "official_exchange_rate_latest_lcu_per_usd",
}


# Where the Africa API has no figure for an indicator, the IMF outlook's estimate for the latest year after the annual
# observation (up to the current year) stands in, labelled as an estimate or a projection.
IMF_TWINS = {"FP.CPI.TOTL.ZG": "PCPIPCH"}
# Africa API signals that are listed elsewhere or have an annual twin in the macro table, so are not added as rows.
_NOT_EXTRA_ROWS = {"policy_rate_pct", "fx_usd_daily", *CURRENT_TWINS.values()}


def _usable_current(current_signals: dict | None) -> dict[str, dict]:
    """Observations by metric, leaving out any the snapshot flags as inconsistent. One flagged out of date is kept
    (the caller marks it) because it can still be later than the annual figure it sits beside."""
    out: dict[str, dict] = {}
    for o in (current_signals or {}).get("observations") or []:
        if o.get("inconsistent") or _number(o.get("value")) is None:
            continue
        out.setdefault(o.get("metric_key"), o)
    return out


def _period_year(period: Any) -> int | None:
    head = str(period or "")[:4]
    return int(head) if head.isdigit() else None


def _number(value: Any) -> float | None:
    try:
        n = float(value)
        return n if n == n and abs(n) != float("inf") else None
    except (TypeError, ValueError):
        return None

def _trend(key: str, latest: float | None, previous: float | None) -> str:
    if latest is None or previous is None:
        return "insufficient_history"
    if abs(latest - previous) <= max(abs(previous) * 0.02, 0.01):
        return "broadly_stable"
    if MACRO_INDICATORS[key]["direction"] == "context":
        return "rising" if latest > previous else "falling"
    higher_is_better = MACRO_INDICATORS[key]["direction"] == "higher_better"
    improved = latest > previous if higher_is_better else latest < previous
    return "improving" if improved else "deteriorating"

def macro_profile(iso3: str, snapshot: dict, years: int = 8, current_signals: dict | None = None,
                  outlook: dict | None = None) -> dict:
    """Latest annual observations, a short history and direction-aware changes."""
    series = snapshot.get("series") or {}
    labels = snapshot.get("labels") or {}
    all_years = sorted({int(y) for key in MACRO_INDICATORS
                        for y in ((series.get(key) or {}).get(iso3) or {}) if str(y).isdigit()})
    selected_years = all_years[-max(2, min(years, 20)):]
    rows = []
    current = _usable_current(current_signals)
    for key, meta in MACRO_INDICATORS.items():
        values = (series.get(key) or {}).get(iso3) or {}
        redenominated_in = None
        if key == "PA.NUS.FCRF" and values:
            # A redenomination can make LCU-per-USD fall by an order of magnitude.
            # Never label that unit reset as currency appreciation.
            from src.engines.country_risk import fx_series_after_break
            values, redenominated_in = fx_series_after_break(values)
        observations = [{"year": int(y), "value": _number(values.get(str(y)))} for y in selected_years
                        if _number(values.get(str(y))) is not None and str(y) in values]
        observations = observations[-years:]
        latest = observations[-1] if observations else None
        previous = observations[-2] if len(observations) > 1 else None
        rows.append({
            "indicator": key, "label": meta["label"], "source_label": labels.get(key, meta["label"]),
            "unit": meta["unit"], "direction": meta["direction"], "note": meta.get("note"),
            "latest": latest, "previous": previous,
            "change": round(latest["value"] - previous["value"], 4) if latest and previous else None,
            "trend": _trend(key, latest["value"] if latest else None, previous["value"] if previous else None),
            "history": observations,
            "observation_year": latest["year"] if latest else None,
            "redenominated_in": redenominated_in,
            "more_recent": None,
        })
        twin = current.get(CURRENT_TWINS.get(key, ""))
        year = _period_year(twin.get("as_of_period")) if twin else None
        if twin and year and (latest is None or year > latest["year"]):
            rows[-1]["more_recent"] = {
                "value": _number(twin.get("value")), "period": twin.get("as_of_period"), "frequency": twin.get("frequency"),
                "source": twin.get("source"), "unit": twin.get("unit"), "out_of_date": bool(twin.get("out_of_date")),
            }
        imf_key = IMF_TWINS.get(key)
        imf = next((r for r in (outlook or {}).get("rows") or [] if r.get("indicator") == imf_key), None) if imf_key else None
        if imf and not rows[-1]["more_recent"]:
            cutoff = _period_year((outlook or {}).get("projected_from"))
            later = [(int(y), _number(v)) for y, v in (imf.get("values") or {}).items()
                     if str(y).isdigit() and _number(v) is not None and (cutoff is None or int(y) <= cutoff)
                     and (latest is None or int(y) > latest["year"])]
            if later:
                y, v = max(later)
                rows[-1]["more_recent"] = {
                    "value": v, "period": str(y), "frequency": "annual", "source": "IMF World Economic Outlook",
                    "unit": "%", "out_of_date": False,
                    "estimate_kind": "projection" if cutoff is not None and y >= cutoff else "estimate"}
    populated = sum(1 for row in rows if row["latest"])
    latest_years = [r["observation_year"] for r in rows if r["observation_year"]]
    return {
        "source": "World Bank World Development Indicators, with the Africa API and the IMF World Economic Outlook for more recent figures",
        "source_url": "https://api.worldbank.org/v2/country",
        "retrieved": snapshot.get("retrieved"),
        "coverage": {"available": populated, "expected": len(rows),
                     "share": round(populated / len(rows), 3) if rows else 0},
        "latest_observation_year": max(latest_years) if latest_years else None,
        "rows": rows,
        "current_source": "Africa API (source kept per observation)",
        "interpretation": "Direction compares the latest two available annual observations for each indicator. Different indicators can have different observation years. Direction is descriptive, not a forecast or a composite country rating.",
    }

def capital_flows(iso2: str, deals: list[dict], today: date) -> dict:
    """Descriptive deal and investor-home-country analytics without summing duplicated capital."""
    from src.engines import investor_origin

    start = today - timedelta(days=364)  # inclusive: exactly 365 calendar days
    previous_start = start - timedelta(days=365)
    relevant = []
    prior = []
    for deal in deals:
        if iso2 not in (deal.get("countries") or [deal.get("country")]):
            continue
        raw_date = str(deal.get("announced") or "")[:10]
        if raw_date < start.isoformat() or raw_date > today.isoformat():
            if previous_start.isoformat() <= raw_date < start.isoformat():
                prior.append(deal)
            continue
        relevant.append(deal)

    def summary(rows: list[dict]) -> dict:
        disclosed = [(_number(d.get("amount_usd"))) for d in rows]
        disclosed = [v for v in disclosed if v is not None and v > 0]
        return {"deal_records": len(rows), "deals_with_disclosed_amount": len(disclosed),
                "disclosed_amount_usd": round(sum(disclosed), 2) if disclosed else None,
                "disclosure_rate": round(len(disclosed) / len(rows), 3) if rows else None}

    homes: Counter = Counter()
    known_deals = 0
    for deal in relevant:
        countries = investor_origin.deal_investor_countries(deal)
        if countries:
            known_deals += 1
            homes.update(countries)
    appearances = sum(homes.values())
    origin_rows = []
    for country, count in homes.most_common(15):
        name = investor_origin.country_name(country) or country
        origin_rows.append({"country": country, "name": name, "deal_origin_country_appearances": count,
                            "share_of_known_appearances": round(count / appearances, 4) if appearances else None,
                            "domestic": country == iso2})
    sectors = Counter((d.get("sector") or "unclassified") for d in relevant)
    types = Counter((d.get("deal_type") or "unclassified") for d in relevant)
    cross_border = [d for d in relevant if len(set(d.get("countries") or [d.get("country")]) - {None}) > 1]
    current, previous = summary(relevant), summary(prior)
    current["period_start"] = start.isoformat()
    current["period_end"] = today.isoformat()
    previous["period_start"] = previous_start.isoformat()
    previous["period_end"] = (start - timedelta(days=1)).isoformat()
    delta = None
    if previous["deal_records"]:
        delta = round((current["deal_records"] / previous["deal_records"] - 1) * 100, 1)
    return {
        "current_period": current, "previous_period": previous,
        "deal_count_change_pct": delta,
        "investor_origin": {"deals_with_known_investor_origin": known_deals,
                            "deals_with_unknown_origin": len(relevant) - known_deals,
                            "known_deal_origin_country_appearances": appearances, "origins": origin_rows,
                            "counting_note": "Counts one appearance per home country per deal record. Multiple investors from the same country in one deal are counted once; this is not a count of unique investors or capital amounts."},
        "sector_mix": [{"sector": k, "deal_records": v} for k, v in sectors.most_common()],
        "deal_type_mix": [{"deal_type": k, "deal_records": v} for k, v in types.most_common()],
        "cross_border": {"deal_records": len(cross_border),
                         "disclosed_amount_usd": round(sum(_number(d.get("amount_usd")) or 0 for d in cross_border), 2) if any(_number(d.get("amount_usd")) for d in cross_border) else None,
                         "note": "A multi-country transaction is counted in full for each named country; cross-border totals must not be added to country totals."},
        "methodology": "Amounts are sums of disclosed deal amounts only. Undisclosed transactions are not estimated. Records are sourced deal observations, not a census of all investment activity.",
    }

def data_coverage(iso3: str, macro: dict, risk: dict | None = None) -> dict:
    rows = macro.get("rows") or []
    available = [r for r in rows if r.get("latest")]
    missing = [r["label"] for r in rows if not r.get("latest")]
    years = [r["observation_year"] for r in available if r.get("observation_year")]
    return {
        "country_iso3": iso3, "macro_indicators_available": len(available),
        "macro_indicators_expected": len(rows), "macro_coverage": macro.get("coverage", {}).get("share", 0),
        "oldest_latest_observation": min(years) if years else None,
        "newest_latest_observation": max(years) if years else None,
        "missing_macro_indicators": missing,
        "risk_score_partial": bool((risk or {}).get("partial")),
        "risk_missing_components": (risk or {}).get("missing_components") or [],
        "source_limitations": [
            "Annual World Bank indicators are not real-time market prices.",
            "Observation year and dataset retrieval date are different concepts.",
            "A missing observation is unknown, not zero.",
            "Risk-data coverage and market evidence coverage measure different things.",
        ],
    }

def stress_scenarios(risk: dict | None) -> dict:
    """A transparent score-sensitivity illustration; it is not a probability forecast."""
    score = (risk or {}).get("score")
    if not isinstance(score, (int, float)):
        return {"available": False, "reason": "A baseline country risk score is unavailable."}
    shocks = [
        {"name": "Illustrative score increase", "assumed_score_change": 5},
        {"name": "Illustrative score increase", "assumed_score_change": 10},
        {"name": "Illustrative score decrease", "assumed_score_change": -5},
    ]
    return {"available": True, "baseline_score": score,
            "scenarios": [{"name": s["name"], "assumed_score_change": s["assumed_score_change"],
                           "illustrative_score": round(max(0, min(100, score + s["assumed_score_change"])), 1)}
                          for s in shocks],
            "methodology": "Mechanical sensitivity to an assumed change in the existing 0–100 score. These shocks are user-independent illustrations, not modelled macroeconomic forecasts, probabilities or investment recommendations."}


def opportunity_signals(iso2: str, deals: list[dict], today: date) -> dict:
    """Compare recorded sector mix with Africa; descriptive signals, not investment recommendations."""
    since = (today - timedelta(days=365)).isoformat()
    recent = [d for d in deals if since <= str(d.get("announced") or "")[:10] <= today.isoformat()]
    local = [d for d in recent if iso2 in (d.get("countries") or [d.get("country")])]
    africa_mix = Counter(d.get("sector") for d in recent if d.get("sector"))
    local_mix = Counter(d.get("sector") for d in local if d.get("sector"))
    africa_n, local_n = sum(africa_mix.values()), sum(local_mix.values())
    sectors = []
    for sector, count in local_mix.most_common(10):
        local_share = count / local_n if local_n else None
        africa_share = africa_mix[sector] / africa_n if africa_n else None
        sectors.append({
            "sector": sector, "country_deals": count,
            "country_share": round(local_share, 4) if local_share is not None else None,
            "africa_share": round(africa_share, 4) if africa_share is not None else None,
            "relative_specialisation": round(local_share / africa_share, 2)
                if local_share is not None and africa_share else None,
            "disclosed_deals": sum(1 for d in local if d.get("sector") == sector and _number(d.get("amount_usd")) is not None),
        })
    return {
        "period": {"since": since, "until": today.isoformat()},
        "country_deal_records": len(local), "africa_deal_records": len(recent),
        "sectors": sectors,
        "methodology": "Sector share in this country's recorded deals divided by the sector share in recorded African deals. This is descriptive specialisation, not a measure of market size, expected returns or suitability.",
    }


def most_specialised_sector(sectors: list[dict]) -> dict | None:
    """Return the sector with the highest valid relative-specialisation ratio."""
    return max((item for item in sectors if item.get("relative_specialisation") is not None),
               key=lambda item: item["relative_specialisation"], default=None)


def current_signal_rows(current_signals: dict | None, policy_rate: dict | None) -> list[dict]:
    """Recent figures with no annual series (policy rate, interbank rates), for the macro table. The policy rate is the
    dashboard's (the central bank's own figure where read, else the Africa API's); one flagged inconsistent is left out."""
    rows = []
    if policy_rate and _number(policy_rate.get("rate")) is not None:
        rows.append({"label": "Policy rate", "value": _number(policy_rate["rate"]), "unit": "%", "period": policy_rate.get("date"),
                     "frequency": "per decision", "source": policy_rate.get("source"), "out_of_date": False,
                     "unconfirmed": policy_rate.get("date_kind") == "observation"})
    for o in (current_signals or {}).get("observations") or []:
        if o.get("metric_key") in _NOT_EXTRA_ROWS or o.get("inconsistent") or _number(o.get("value")) is None:
            continue
        rows.append({"label": o.get("label") or o.get("name"), "value": _number(o.get("value")),
                     "unit": "%" if o.get("unit") == "percent" or str(o.get("metric_key", "")).endswith("_pct") else o.get("unit"),
                     "period": o.get("as_of_period"), "frequency": o.get("frequency"), "source": o.get("source") or "Africa API",
                     "out_of_date": bool(o.get("out_of_date")), "unconfirmed": False})
    return rows


def build(iso2: str, iso3: str, deals: list[dict], events: list[dict], risk: dict,
          current_signals: dict, dashboard: dict, today: date | None = None,
          snapshot: dict | None = None) -> dict:
    """Assemble source-aware country intelligence using already-loaded platform datasets."""
    from src.engines import country_dashboard as cd
    today = today or date.today()
    snapshot = snapshot if snapshot is not None else __import__("src.engines.country_risk", fromlist=["load_snapshot"]).load_snapshot()
    macro = macro_profile(iso3, snapshot, current_signals=current_signals, outlook=dashboard.get("outlook"))
    macro["signals"] = current_signal_rows(current_signals, (dashboard.get("rates") or {}).get("policy_rate"))
    macro["current_retained_since"] = ((current_signals or {}).get("retained_since") or (current_signals or {}).get("generated_at")) if (current_signals or {}).get("retained") else None
    capital = capital_flows(iso2, deals, today)
    coverage = data_coverage(iso3, macro, risk)
    coverage["dashboard_datasets"] = {
        "exchange_market": bool(dashboard.get("market")),
        "policy_rate": bool((dashboard.get("rates") or {}).get("policy_rate")),
        "treasury_bills": bool((dashboard.get("rates") or {}).get("tbills")),
        "local_stablecoin_fx": bool((dashboard.get("rates") or {}).get("stablecoin")),
        "imf_outlook": bool(dashboard.get("outlook")),
        "higher_frequency_signals": bool((current_signals or {}).get("observations")),
    }
    coverage["note"] = "Availability is not completeness or accuracy. Missing data is not interpreted as zero."
    since = (today - timedelta(days=180)).isoformat()
    recent_events = [e for e in events if iso2 in (e.get("countries") or [e.get("country")])
                     and since <= str(e.get("day") or "")[:10] <= today.isoformat()]
    political = {
        "period": {"since": since, "until": today.isoformat()},
        "monitored_events": len(recent_events),
        "event_types": [{"type": k, "count": v} for k, v in Counter(e.get("signal_type") or "unclassified" for e in recent_events).most_common()],
        "elections": dashboard.get("elections") or cd.elections(iso2, today),
        "recent_events": [
            {**event, "headline": event.get("headline_en") or event.get("headline"),
             "sources": (event.get("sources") if isinstance(event.get("sources"), list) else [])
                        + ([{"url": event.get("source_url"), "title": event.get("source") or "Original source"}]
                           if event.get("source_url") else [])}
            for event in sorted(recent_events, key=lambda e: e.get("day") or "", reverse=True)[:10]
        ],
        "interpretation": "Monitored events and elections are an evidence feed, not a comprehensive political-risk measure. Event volume is not a proxy for instability.",
    }
    return {
        "country": {"iso2": iso2, "iso3": iso3},
        "generated_at": today.isoformat(),
        "macro": macro,
        "capital_flows": capital,
        "opportunities": opportunity_signals(iso2, deals, today),
        "political": political,
        "coverage": coverage,
        "trade": {"status": "not_available", "reason": "No validated country-normalised bilateral trade time series is currently ingested. No trade values are estimated."},
        "sovereign_debt": {"status": "partial", "available": ["World Bank external debt stocks (% of GNI)", "IMF government gross debt (% of GDP) where available"],
                           "missing": ["Sovereign bond issuance and maturity schedules", "Debt-service calendar", "Domestic versus external issuance breakdown"]},
        "scenarios": stress_scenarios(risk),
        "imf_outlook": dashboard.get("outlook"),
        "sources": [
            {"name": "World Bank World Development Indicators", "url": "https://data.worldbank.org/"},
            {"name": "World Bank Worldwide Governance Indicators", "url": "https://www.worldbank.org/en/publication/worldwide-governance-indicators"},
            {"name": "IMF World Economic Outlook", "url": "https://www.imf.org/en/Publications/WEO"},
            {"name": "Deal Intelligence transaction records", "url": "/deals"},
        ],
    }
