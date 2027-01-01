"""Fail loudly when a stored market feed has gone stale, so a dead source never sits unnoticed.

    SUPABASE_URL=... SUPABASE_PUBLISHABLE_KEY=... DEAL_INTEL_API_SECRET=... python scripts/check_data_freshness.py
    python scripts/check_data_freshness.py --from-file rows.json      # offline, for tests

Reads one row per feed from the market_feed_freshness function (newest snapshot date and, for share quotes, how many
shares were priced in the last 7 days). A feed past its limit is an error and fails the run. A feed listed in
src/data/feed_freshness_known.json is reported as a warning with its reason instead, so an understood outage does not
hide a new one, and a known feed that has recovered is flagged so it can be removed from the list.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path
from typing import Optional

KNOWN_FILE = Path(__file__).resolve().parents[1] / "src" / "data" / "feed_freshness_known.json"

# Longest age (days) a feed may reach before it is an error. Share quotes are recorded on weekdays, so a weekend
# gap of up to three days is normal; four leaves room for one public holiday.
# "closes" and "close_index" are the stored daily closes and index closes behind the NGX and NSE week in review.
MAX_AGE = {"quotes": 4, "indices": 4, "fx": 4, "intraday": 3, "closes": 4, "close_index": 4}
MAX_AGE_TBILL = 14            # auctions are weekly or monthly
MAX_AGE_OTHER = 4             # ETFs, funds, deposits
MAX_AGE_POLICY = 7
MAX_AGE_RUNNER = 10           # fallback scopes written only when the main source is refused
MIN_FRESH_SHARE = 0.5         # below this, many shares have not traded: shown as a warning, not an error
MIN_LISTED_FOR_SHARE = 10
# Exchanges that publish a list of companies but no daily prices: their rows carry no price or date by design.
LISTING_ONLY = {"esx"}
# Fallback scopes written only when the main source is refused. While the main scope is within its own limit, an old
# fallback row is expected and is not a problem. deposits_runner has no such pair: the main job stores no deposits.
RUNNER_MAIN = {"policy_rates_runner": "policy_rates"}


def limit_for(kind: str, scope: str) -> int:
    if kind == "instruments":
        if scope.startswith("tbill_"):
            return MAX_AGE_TBILL
        if scope.startswith("policy_rates") and not scope.endswith("_runner"):
            return MAX_AGE_POLICY
        if scope.endswith("_runner"):
            return MAX_AGE_RUNNER
        return MAX_AGE_OTHER
    return MAX_AGE.get(kind, MAX_AGE_OTHER)


def evaluate(rows: list[dict], known: Optional[dict[str, str]] = None) -> tuple[list[str], list[str], list[str]]:
    """(errors, warnings, notices) for one reading of every feed."""
    known = known or {}
    errors: list[str] = []
    warnings: list[str] = []
    notices: list[str] = []
    seen = set()
    by_key = {f"{r['kind']}/{r['scope']}": r for r in rows}
    for row in rows:
        kind, scope = row["kind"], row["scope"]
        key = f"{kind}/{scope}"
        seen.add(key)
        problems = []
        age, limit = row.get("age_days"), limit_for(kind, scope)
        if age is None or age > limit:
            problems.append(f"newest {'close' if kind.startswith('close') else 'snapshot'} is {age} days old (limit {limit}), dated {row.get('latest')}")
        if kind == "closes" and (row.get("listed") or 0) >= MIN_LISTED_FOR_SHARE and (row.get("fresh") or 0) < MIN_FRESH_SHARE * row["listed"]:
            problems.append(f"the newest day, {row.get('latest')}, has closes for only {row.get('fresh')} of the {row['listed']} listings stored on a full day")
        if kind == "quotes" and scope not in LISTING_ONLY and (row.get("listed") or 0) > 0 and (row.get("fresh") or 0) == 0:
            problems.append(f"none of {row['listed']} listed shares priced in the last 7 days")
        main = by_key.get(f"instruments/{RUNNER_MAIN[scope]}") if kind == "instruments" and scope in RUNNER_MAIN else None
        if problems and main is not None and main.get("age_days") is not None \
                and main["age_days"] <= limit_for("instruments", RUNNER_MAIN[scope]):
            problems = []                                   # the main scope is fresh, so the stale fallback is expected
        if problems:
            text = f"{key}: " + "; ".join(problems)
            if key in known:
                warnings.append(f"{text} (known: {known[key]})")
            else:
                errors.append(text)
            continue
        if key in known:
            notices.append(f"{key} has recovered; remove it from src/data/feed_freshness_known.json")
        listed, fresh = row.get("listed") or 0, row.get("fresh") or 0
        if kind == "quotes" and scope not in LISTING_ONLY and listed >= MIN_LISTED_FOR_SHARE and fresh / listed < MIN_FRESH_SHARE:
            warnings.append(f"{key}: only {fresh} of {listed} listed shares priced in the last 7 days (illiquid names or a partial source)")
    for key, reason in known.items():
        if key not in seen:
            errors.append(f"{key}: no snapshot has ever been stored (known: {reason})")
    return errors, warnings, notices


def fetch(url: str, key: str, secret: str) -> list[dict]:
    import httpx
    r = httpx.post(f"{url}/rest/v1/rpc/market_feed_freshness",
                   headers={"apikey": key, "Authorization": f"Bearer {key}", "Content-Type": "application/json"},
                   json={"secret": secret}, timeout=60)
    r.raise_for_status()
    return r.json()


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--from-file", help="read the rows from a JSON file instead of Supabase")
    args = parser.parse_args()
    if args.from_file:
        rows = json.loads(Path(args.from_file).read_text())
    else:
        url, key, secret = (os.environ.get(k, "").strip() for k in ("SUPABASE_URL", "SUPABASE_PUBLISHABLE_KEY", "DEAL_INTEL_API_SECRET"))
        if not (url and key and secret):
            print("missing SUPABASE_URL, SUPABASE_PUBLISHABLE_KEY or DEAL_INTEL_API_SECRET", file=sys.stderr)
            return 2
        rows = fetch(url, key, secret)
    known = json.loads(KNOWN_FILE.read_text()) if KNOWN_FILE.exists() else {}
    errors, warnings, notices = evaluate(rows, known)
    for line in notices:
        print(f"::notice::{line}")
    for line in warnings:
        print(f"::warning::{line}")
    for line in errors:
        print(f"::error::{line}")
    print(f"{len(rows)} feeds checked: {len(errors)} new problem(s), {len(warnings)} warning(s), {len(notices)} recovered.")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
