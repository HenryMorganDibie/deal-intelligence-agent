#!/usr/bin/env python3
"""Refresh higher-frequency country signals into a committed, key-free snapshot.

The free Africa API plan allows five requests per minute. This deliberately
paces one request every 12.2 seconds and batches each country's available
signals into a single request.
"""
from __future__ import annotations

import json
import logging
import os
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import httpx

# Executing this file as `python scripts/...` puts scripts/, not the repo root,
# on sys.path. Add the repository root so the src package imports reliably.
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.data.africa_countries import COUNTRIES
from src.engines import country_risk

logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
log = logging.getLogger("refresh-current-macro-signals")
OUTPUT = country_risk.CURRENT_SIGNALS_PATH
API_URL = "https://api.africa-api.com/v1/countries/{code}/signals"
REQUEST_INTERVAL_SECONDS = 12.5


# Figures kept from an earlier refresh are dropped once they are this old, rather than shown indefinitely.
MAX_RETAINED_DAYS = 30
# The plan allows 1,000 requests a month. The figures are monthly or quarterly, so each country is asked at most once
# a week (54 countries: about 230 requests a month) instead of on every run (two a day: about 3,200).
REFRESH_EVERY_DAYS = 7


def _age_days(stamp: str) -> float:
    try:
        then = datetime.fromisoformat(stamp.replace("Z", "+00:00"))
    except ValueError:
        return float("inf")
    return (datetime.now(timezone.utc) - then).total_seconds() / 86400


def main() -> int:
    api_key = os.environ.get("AFRICA_API_KEY", "").strip()
    if not api_key:
        log.warning("AFRICA_API_KEY is not set; keeping the existing supplemental snapshot unchanged.")
        return 0

    try:
        old_snapshot = json.loads(OUTPUT.read_text())
        old_countries = old_snapshot.get("countries", {}) if isinstance(old_snapshot, dict) else {}
    except (OSError, ValueError):
        old_snapshot, old_countries = {}, {}

    countries: dict[str, dict] = {}
    unused: dict[str, dict] = dict(old_snapshot.get("unused_by_country") or {})   # kept for countries not asked this run
    failures = 0
    success_count = 0
    skipped = 0
    headers = {"Authorization": f"Bearer {api_key}", "Accept": "application/json"}
    with httpx.Client(timeout=20, follow_redirects=True, headers=headers) as client:
        requested = 0
        quota_hit = False
        for country in COUNTRIES:
            code = country.iso2.upper()
            previous = old_countries.get(code)
            # Entries from before fetch times were recorded count as fetched when that snapshot was written.
            fetched = (previous or {}).get("fetched_at") or old_snapshot.get("generated_at") or ""
            if isinstance(previous, dict) and not previous.get("retained") \
                    and fetched and _age_days(fetched) < REFRESH_EVERY_DAYS:
                countries[code] = {**previous, "fetched_at": fetched}     # asked this week: not asked again
                skipped += 1
                continue
            if requested and not quota_hit:
                time.sleep(REQUEST_INTERVAL_SECONDS)
            try:
                if quota_hit:
                    raise httpx.HTTPError("monthly request quota reached earlier in this run")
                requested += 1
                response = client.get(API_URL.format(code=country.iso2.lower()))
                if response.status_code == 429:
                    quota_hit = True
                    log.warning("Africa API quota reached; keeping earlier figures for the remaining countries")
                response.raise_for_status()
                payload = response.json()
                result = country_risk._normalize_current_macro_payload(country, payload)
                leftovers = country_risk.unused_payload_fields(country, payload)
                if any(leftovers.values()):
                    unused[code] = leftovers
                else:
                    unused.pop(code, None)
                result["country_code"] = country.iso2.upper()
                result["country_name"] = country.name
                result["fetched_at"] = datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")
                countries[country.iso2.upper()] = result
                success_count += 1
                log.info("%s: %s (%d higher-frequency observations)", country.iso2, result["status"],
                         len(result["observations"]))
            except (httpx.HTTPError, ValueError, TypeError, KeyError) as exc:
                failures += 1
                # Keep the last successful country's snapshot if one exists. Never
                # replace good published data with a transient provider failure.
                previous = old_countries.get(country.iso2.upper())
                since = (previous or {}).get("retained_since") or (previous or {}).get("fetched_at") \
                    or (previous or {}).get("generated_at")
                if isinstance(previous, dict) and previous.get("observations") and since \
                        and _age_days(since) <= MAX_RETAINED_DAYS:
                    # Marked so the page can say these figures are from an earlier refresh.
                    countries[country.iso2.upper()] = {**previous, "retained": True, "retained_since": since}
                else:
                    countries[country.iso2.upper()] = {
                        "status": "unavailable",
                        "source": "Africa API",
                        "source_url": "https://africa-api.com/docs/signals",
                        "generated_at": None,
                        "country_code": country.iso2.upper(),
                        "country_name": country.name,
                        "observations": [],
                        "message": "The supplemental source could not be reached during the last refresh; annual World Bank indicators remain available.",
                    }
                log.warning("%s refresh failed (%s); retained previous data where available",
                            country.iso2, type(exc).__name__)

    if success_count == 0 and skipped == 0:
        raise RuntimeError("No country signal requests succeeded; existing snapshot was left unchanged.")

    snapshot = {
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z"),
        "source": "Africa API country signals endpoint",
        "source_url": "https://africa-api.com/docs/signals",
        "countries_requested": len(COUNTRIES),
        "countries_refreshed": success_count,
        "countries_kept_from_this_week": skipped,
        "countries_failed": failures,
        "countries": countries,
        # Audit: what the provider returned that the site does not use, per country, from each country's last request.
        "unused_by_country": unused,
        "unused_metric_keys": sorted({o["metric_key"] for u in unused.values() for o in u.get("skipped_observations", []) if o.get("metric_key")}),
    }
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    temporary = OUTPUT.with_suffix(".json.tmp")
    temporary.write_text(json.dumps(snapshot, indent=2, sort_keys=True) + "\n")
    temporary.replace(OUTPUT)
    log.info("Wrote %s: %d/%d countries refreshed, %d request failures",
             OUTPUT, success_count, len(COUNTRIES), failures)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
