"""Refresh, maintain and discover founder programmes from their own pages, with no person in the loop.

    python scripts/update_founder_programmes.py                # refresh, maintain and (with TAVILY_API_KEY) discover
    python scripts/update_founder_programmes.py --no-discovery # refresh and maintain only
    python scripts/update_founder_programmes.py --max-new 0    # same, by count

Writes src/data/founder_programmes_auto.json and src/data/founder_programme_checks.json. The curated file is never
rewritten. A page that refuses an automated read (a 401, 403, 429 or a bot check) is recorded and left alone; it is not
retried another way. See src/engines/founder_programme_update.py for the rules.
"""
from __future__ import annotations

import argparse
import os
import sys
from datetime import date
from pathlib import Path

import httpx

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.engines import founder_programme_update as update  # noqa: E402

HEADERS = {"User-Agent": "DealIntelligenceBot/1.0 (+https://deal-intelligence.app)", "Accept": "text/html"}
TAVILY = "https://api.tavily.com/search"


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--no-discovery", action="store_true")
    parser.add_argument("--max-new", type=int, default=update.MAX_NEW_PER_RUN)
    args = parser.parse_args()
    today = date.today().isoformat()
    key = os.environ.get("TAVILY_API_KEY", "").strip()

    with httpx.Client(timeout=25, follow_redirects=True) as client:
        def fetch(url: str) -> dict:
            try:
                response = client.get(url, headers=HEADERS)
            except httpx.HTTPError:
                return {"status": None, "final_url": None, "text": ""}
            return {"status": response.status_code, "final_url": str(response.url), "text": response.text}

        def search(query: str) -> list:
            response = client.post(TAVILY, headers={"Authorization": f"Bearer {key}"},
                                   json={"query": query, "max_results": 10, "search_depth": "basic"})
            return response.json().get("results", []) if response.status_code == 200 else []

        discover = bool(key) and not args.no_discovery and args.max_new > 0
        if not discover:
            print("Discovery is off: " + ("no TAVILY_API_KEY." if not key else "disabled for this run."))
        summary = update.run(fetch, search if discover else None, today, max_new=args.max_new)

    for label in ("refreshed", "reverted", "updated", "dropped", "added"):
        for name in summary.get(label, []):
            print(f"{label}: {name}")
    out = os.environ.get("GITHUB_STEP_SUMMARY")
    if out:
        with open(out, "a", encoding="utf-8") as handle:
            handle.write("### Founder programmes, automatic update\n\n")
            for label in ("refreshed", "reverted", "updated", "dropped", "added"):
                handle.write(f"- {label}: {', '.join(summary.get(label, [])) or 'none'}\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
