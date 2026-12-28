"""Print or export the funding gap scan: open solicitations against completed deals, by country and sector.

    python scripts/funding_gap.py                         # the local deals store
    python scripts/funding_gap.py --from-db               # the live database (needs the API's SUPABASE_* settings)
    python scripts/funding_gap.py --from-file deals.json  # a JSON list of deal records, or an object of them
    python scripts/funding_gap.py --csv gap.csv           # also write a CSV

Read-only. See src/engines/funding_gap.py for what the numbers do and do not mean.
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.engines import deals as deals_mod  # noqa: E402
from src.engines import funding_gap  # noqa: E402


def _usd(v) -> str:
    return "unknown" if v is None else f"${v / 1e6:,.0f}m"


def load_from_db() -> list[dict]:
    """Every record the product can show, read the way the API reads it. Raises RuntimeError when the database is not
    configured here or cannot be read."""
    from src import hosted_market
    if not hosted_market._configured():
        raise RuntimeError("The database is not configured here: set the API's Supabase URL, key and secret first.")
    try:
        return list(hosted_market._load_visible("deals"))
    except Exception as exc:                                    # the API wraps a failed read as an HTTP 503
        raise RuntimeError(f"The database could not be read: {exc}") from exc


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    src = ap.add_mutually_exclusive_group()
    src.add_argument("--from-file")
    src.add_argument("--from-db", action="store_true", help="read the live database instead of the local store")
    ap.add_argument("--csv")
    ap.add_argument("--min-open", type=int, default=1)
    args = ap.parse_args(argv)
    if args.from_file:
        raw = json.loads(Path(args.from_file).read_text(encoding="utf-8"))
        records = list(raw.values()) if isinstance(raw, dict) else list(raw)
    elif args.from_db:
        try:
            records = load_from_db()
        except RuntimeError as exc:
            print(exc, file=sys.stderr)
            return 2
    else:
        records = list(deals_mod.load_deals().values())
    today = date.today()
    info = funding_gap.summarise(records, today)
    rows = funding_gap.scan(records, today, min_open=args.min_open)
    print(f"Compared {info['from']} to {info['to']} ({info['days']} days): {info['open_solicitations']} open "
          f"solicitations, {info['unplaced']} without a sector, {info['undated']} with no usable date (left out).")
    print(funding_gap.BASIS)
    for r in rows:
        print(f"{r['country_name']:<22}{r['sector']:<16}open {r['open_solicitations']:>3}  sought {_usd(r['sought_usd']):>10}  "
              f"completed {r['completed_deals']:>3}  {_usd(r['completed_usd']):>10}  {r['signal']}")
    if args.csv:
        with open(args.csv, "w", newline="", encoding="utf-8") as fh:
            csv.writer(fh).writerows(funding_gap.to_csv_rows(rows))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
