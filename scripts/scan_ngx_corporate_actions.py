"""Find the days NGX moved a share's reference price, from the exchange's own daily price lists.

    python scripts/scan_ngx_corporate_actions.py --start 2024-01-01 --end 2024-12-31 --out actions_2024.json
    python scripts/scan_ngx_corporate_actions.py --start 2024-01-01 --end 2024-01-31 --limit 5 --dry-run

For each list in the range the PCLOSE column (the reference price for the day) is compared with the share's previous
close; a difference of a tick or more is a row of evidence `exchange_reference`, type `unclassified` (see
src/engines/corporate_actions.py for what that does and does not prove). Funds, ETFs, REITs, bonds and sukuk are left
out. The first day of a range has no previous close in it, so start a day earlier than the range you want.

The output is a JSON file of rows. Nothing is written to the database; loading is a separate step, through
admin_corporate_actions_upsert, after the rows have been read. One request every 0.7 seconds, like the archive backfill.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import time
from collections import Counter, defaultdict
from datetime import date
from pathlib import Path
from urllib.parse import quote

import httpx

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.engines import corporate_actions as ca  # noqa: E402
from src.engines import ngx_archive as na  # noqa: E402
from src.engines import ngx_price_events as pe  # noqa: E402
from src.engines import price_history as ph  # noqa: E402


def get(client: httpx.Client, url: str, tries: int = 4, **kw) -> httpx.Response | None:
    """GET with a few retries on network errors (a reset connection must not lose a year of reading).

    A 403 is a refusal and is not retried. Returns None when every try fails; the caller counts that list as unreadable.
    """
    for attempt in range(tries):
        try:
            return client.get(url, **kw)
        except httpx.HTTPError as exc:
            print(f"  network error on {url[-60:]} (try {attempt + 1} of {tries}): {type(exc).__name__}", flush=True)
            time.sleep(5 * 2 ** attempt)
    return None


def library_files(client: httpx.Client) -> list[str]:
    """Every file path in NGX's DownloadsContent library, following its pages."""
    url, refs = na.LIST_ITEMS, []
    while url:
        r = get(client, url, headers={"Accept": "application/atom+xml"})
        if r is None:
            raise SystemExit("the library list could not be read")
        r.raise_for_status()
        refs += re.findall(r"<d:FileRef>([^<]*)<", r.text)
        nxt = re.search(r'<link rel="next" href="([^"]+)"', r.text)
        url = nxt.group(1).replace("&amp;", "&") if nxt else None
        time.sleep(1)
    return refs


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--start", type=date.fromisoformat, required=True)
    ap.add_argument("--end", type=date.fromisoformat, required=True)
    ap.add_argument("--out", type=Path, help="where to write the JSON rows")
    ap.add_argument("--limit", type=int, help="read at most this many lists")
    ap.add_argument("--dry-run", action="store_true", help="read nothing; list how many price lists are in range")
    args = ap.parse_args()

    series: dict[str, list[tuple[date, float, float | None]]] = defaultdict(list)
    read = missing = 0
    seen: set[date] = set()
    mislabelled: list[tuple[date, date]] = []
    with httpx.Client(headers=ph.HEADERS, timeout=90, follow_redirects=True) as client:
        files = na.zip_refs(library_files(client))
        days = [d for d in sorted(files) if args.start <= d <= args.end]
        if args.limit:
            days = days[:args.limit]
        print(f"NGX library: {len(files)} price lists; {len(days)} in range", flush=True)
        if args.dry_run:
            return 0
        for day in days:
            r = get(client, na.LIBRARY + quote(files[day]))
            time.sleep(ph.PAUSE)
            parsed_day, rows = na.parse_zip(r.content) if r is not None and r.status_code == 200 else (None, {})
            if not rows:
                missing += 1
                print(f"  {day}: no readable price list", flush=True)
                continue
            if parsed_day and parsed_day != day:
                # The library holds a copy of another day's list under this date; the real list for `day` is absent.
                mislabelled.append((day, parsed_day))
                if parsed_day in seen:
                    continue
            seen.add(parsed_day or day)
            read += 1
            for symbol, v in rows.items():
                if pe.is_equity_symbol(symbol):
                    series[symbol].append((parsed_day or day, v["close"], v.get("pclose")))

    found = [a for symbol, pts in series.items() for a in ca.adjustments_from_lists("ngx", symbol, "NG", "NGN", pts)]
    compared = Counter(d for pts in series.values() for d, _, _ in pts[1:])
    found, gaps = ca.split_gap_days(sorted(found, key=lambda a: (a.effective_date, a.symbol)), dict(compared))
    found, held = ca.hold_long_gaps(found)
    found, crowded = ca.split_crowded_days(found)
    found, raised = ca.split_raised_references(found)
    bad = [(a.symbol, a.effective_date, ca.problems(a)) for a in found if ca.problems(a)]
    by_year = Counter(a.effective_date.year for a in found)
    print(f"lists read {read}, unreadable {missing}; {len(series)} shares; {len(found)} adjustment days "
          f"({', '.join(f'{y}: {n}' for y, n in sorted(by_year.items()))}); rows the table would refuse: {len(bad)}", flush=True)
    print(f"held for a source, previous close more than {ca.MAX_GAP_DAYS} days before the ex-day ({len(held)}): "
          f"{', '.join(f'{a.symbol} {a.effective_date}' for a in held)}", flush=True)
    print(f"crowded days set aside, {ca.MAX_ADJUSTED_PER_DAY} or more shares ({len(crowded)}): "
          f"{', '.join(f'{d} ({n} shares)' for d, n in sorted(crowded.items()))}", flush=True)
    print(f"reference above the previous close, set aside ({len(raised)}): "
          f"{', '.join(f'{a.symbol} {a.effective_date}' for a in raised)}", flush=True)
    print(f"mislabelled lists (file date, date inside): {[(str(a), str(b)) for a, b in mislabelled]}", flush=True)
    print(f"gap days set aside as unverifiable ({len(gaps)}): "
          f"{', '.join(f'{d} ({n} shares)' for d, n in sorted(gaps.items()))}", flush=True)
    for b in bad[:10]:
        print("  refused:", b, flush=True)
    if args.out:
        args.out.write_text(json.dumps([ca.to_row(a) for a in found if not ca.problems(a)], indent=1))
        print(f"wrote {args.out}", flush=True)
        held_path = args.out.with_suffix('.held.json')
        held_path.write_text(json.dumps([ca.to_row(a) for a in held], indent=1))
        print(f"wrote {held_path}", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
