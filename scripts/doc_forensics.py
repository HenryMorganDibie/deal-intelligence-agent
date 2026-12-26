#!/usr/bin/env python3
"""Check a PDF or image for tampering and AI-origin signals.

    python scripts/doc_forensics.py FILE_OR_HTTPS_URL [--claimed-date YYYY-MM-DD] [--record]

Prints the report as JSON. `--record` also stores the fingerprint, so a later change at the same address is flagged.
Signals are for review, not verdicts; see the limits in the report.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.engines import document_forensics as df  # noqa: E402


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("source", help="a local file path or an https URL")
    ap.add_argument("--claimed-date", help="the date the document is said to be published, YYYY-MM-DD")
    ap.add_argument("--record", action="store_true", help="store the fingerprint in the archive")
    args = ap.parse_args()

    url = None
    if args.source.lower().startswith("https://"):
        import httpx
        r = httpx.get(args.source, timeout=60, follow_redirects=True)
        r.raise_for_status()
        data, url = r.content, args.source
    else:
        data = Path(args.source).read_bytes()
    report = df.check(data, url, args.claimed_date) if args.record else df.analyze(data, url, args.claimed_date)
    print(json.dumps(report, indent=2, default=str))
    return 1 if report.get("needs_review") else 0


if __name__ == "__main__":
    raise SystemExit(main())
