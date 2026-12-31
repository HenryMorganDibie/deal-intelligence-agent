"""Submit one specific page to the deals pipeline, or preview what the pipeline would do with it.

  python scripts/submit_source.py --url https://... --title "..." --date 2026-03-19 --publisher "..." [--snippet "..."]
         [--country NG] [--add]

Without --add nothing is stored. With --add the entry is written to src/data/submitted_sources.json, and the next
collection run reads it as an ordinary feed item. The extractor and review rules decide the outcome either way.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.engines import submitted_sources  # noqa: E402


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    for name in ("url", "title", "date", "publisher"):
        p.add_argument(f"--{name}", required=True)
    p.add_argument("--snippet", default="")
    p.add_argument("--country", default=None)
    p.add_argument("--add", action="store_true", help="store the entry, even when the preview would reject it")
    a = p.parse_args()
    entry = {"url": a.url, "title": a.title, "date": a.date, "publisher": a.publisher,
             "snippet": a.snippet, "country_hint": a.country}
    result = submitted_sources.preview(entry)
    print(json.dumps(result, indent=2, ensure_ascii=False))
    if a.add:
        try:
            submitted_sources.add(entry)
        except ValueError as exc:
            print(f"not stored: {exc}", file=sys.stderr)
            return 1
        print(f"stored in {submitted_sources.PATH}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
