"""Fill days missing from an exchange's stored daily closes from sikafinance's history (Nairobi by default).

    python scripts/fill_price_gaps.py --dry-run
    python scripts/fill_price_gaps.py --market nse --days 30

Safe to run any time and as often as wanted: it writes only (listing, day) pairs with no stored close, only on days
at least 30 listings have a source close for, and nothing at all if the source's closes do not match ours on the days
both have (src/engines/price_gaps.py). Needs SUPABASE_URL, SUPABASE_PUBLISHABLE_KEY and DEAL_INTEL_API_SECRET.
"""
from __future__ import annotations

import argparse
import sys
import time
from datetime import date, timedelta
from pathlib import Path

import httpx

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src import hosted_market as hm  # noqa: E402
from src.engines import price_gaps  # noqa: E402
from src.engines import price_history as ph  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--market", default="nse", choices=sorted(ph.SIKA_PLACE.keys() & {"nse"}))
    parser.add_argument("--days", type=int, default=21)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    if not hm._configured():
        print("::error::SUPABASE_URL, SUPABASE_PUBLISHABLE_KEY and DEAL_INTEL_API_SECRET are required.")
        return 1
    today = date.today()
    since, until = today - timedelta(days=args.days), today - timedelta(days=1)
    r = hm._rpc_sync("get_prices", {"p_since": since.isoformat()}, 60)
    r.raise_for_status()
    stored = {s: d for s, d in ((r.json() or {}).get(args.market) or {}).items() if not s.startswith("^")}
    fetched: dict[str, list] = {}
    with httpx.Client(headers=ph.HEADERS, timeout=30, follow_redirects=True) as client:
        page = client.get(f"https://www.sikafinance.com/marches/aaz?placeCode={ph.SIKA_PLACE[args.market]}")
        time.sleep(ph.PAUSE)
        sika_map = ph.sika_tickers(page.text if page.status_code == 200 else "")
        for sym in sorted(stored):
            points, _ = ph.history_for(client, args.market, sym, sika_map, since, until)
            if points:
                fetched[sym] = points
            time.sleep(ph.PAUSE)
    result = price_gaps.plan(stored, fetched, args.market)
    days_have = {d for series in stored.values() for d in series}
    print(f"{args.market}: {len(fetched)} listings read, {result['overlap']} closes compared, median gap {result['median_gap']}")
    print("weekdays with no stored close:", ", ".join(price_gaps.missing_weekdays(days_have, since, until)) or "none")
    if not result["ok"]:
        print(f"::warning::nothing filled: {result['reason']}")
        return 0
    if result.get("rejected"):
        print(f"left out, because their history does not match our stored closes: {', '.join(result['rejected'])}")
    print(f"{len(result['rows'])} closes to fill on {', '.join(result['days']) or 'no day'}")
    if args.dry_run or not result["rows"]:
        return 0
    saved = 0
    for i in range(0, len(result["rows"]), 200):
        w = hm._rpc_sync("save_prices", {"p_rows": result["rows"][i:i + 200]}, 60)
        if w.status_code != 200:
            print(f"::error::saving failed: {w.status_code} {w.text[:200]}")
            return 1
        saved += int(w.json() or 0)
    print(f"{saved} closes saved")
    return 0


if __name__ == "__main__":
    sys.exit(main())
