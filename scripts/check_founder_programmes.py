"""Read each founder programme's own pages and record whether they changed.

    python scripts/check_founder_programmes.py                  # read every page, save src/data/founder_programme_checks.json
    python scripts/check_founder_programmes.py --accept NAME    # after re-reviewing NAME, take its current page text as the baseline

The curated entries are never rewritten. A page that refuses an automated read is recorded as blocked and left for a
manual check; it is not retried another way. Exits 1 only when a page no longer exists, so the weekly run flags it.
"""
from __future__ import annotations

import argparse
import os
import sys
from datetime import date
from pathlib import Path

import httpx

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.engines import founder_programme_checks as checks  # noqa: E402
from src.engines import founder_programmes  # noqa: E402

HEADERS = {"User-Agent": "DealIntelligenceBot/1.0 (+https://deal-intelligence.app)", "Accept": "text/html"}


def read_page(client: httpx.Client, url: str) -> dict:
    try:
        response = client.get(url, headers=HEADERS)
    except httpx.HTTPError:
        return checks.classify(url, None, None, "")
    return checks.classify(url, response.status_code, str(response.url), response.text)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--accept", metavar="NAME", help="programme name whose current page text is now the reviewed baseline")
    args = parser.parse_args()
    today = date.today().isoformat()
    programmes = founder_programmes.all_programmes()
    stored = checks.load()

    if args.accept:
        match = next((p for p in programmes if p["name"].casefold() == args.accept.casefold()), None)
        if not match:
            print(f"::error::No programme named {args.accept!r}.")
            return 1
        done = [checks.accept(stored, u, today) for u in {match["url"], *(s["url"] for s in match["sources"])}]
        checks.save(stored)
        print(f"Accepted {sum(done)} page(s) for {match['name']}.")
        return 0

    gone = 0
    with httpx.Client(timeout=25, follow_redirects=True) as client:
        for programme in programmes:
            for url in sorted({programme["url"], *(s["url"] for s in programme["sources"])}):
                result = read_page(client, url)
                stored[url] = checks.record(stored.get(url), result, today)
                state = stored[url]
                line = f"{programme['name']}: {url} -> {state['status']}"
                if state.get("changed_on"):
                    line += f", text changed {state['changed_on']}"
                print(line)
                if state["status"] == "gone":
                    gone += 1
                    print(f"::error::{programme['name']}: official page no longer exists at {url}")
                elif state["status"] in ("moved",) or state.get("changed_on"):
                    print(f"::warning::{programme['name']}: re-verify against {url}")
    watch = checks.watchlist()
    with httpx.Client(timeout=25, follow_redirects=True) as client:
        for entry in checks.retry_targets(watch):
            result = read_page(client, entry["url"])
            stored[entry["url"]] = checks.record(stored.get(entry["url"]), result, today)
            print(f"Watchlist: {entry['name']}: {entry['url']} -> {stored[entry['url']]['status']}")
    readable = checks.now_readable(watch, stored)
    for entry in readable:
        print(f"::warning::{entry['name']} can now be read in full at {entry['url']}; research it before listing it.")
    summary = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary:
        lines = ["### Founder programme watchlist", ""]
        lines += [f"- Now readable, needs research: {e['name']} ({e['url']})" for e in readable] or ["- No watchlist page is readable yet."]
        skipped = [e["name"] for e in watch if e["mode"] in ("refused", "needs_address", "no_page")]
        lines += ["", f"Not retried by the job (refused, no address or no official page): {', '.join(skipped) or 'none'}."]
        with open(summary, "a", encoding="utf-8") as handle:
            handle.write("\n".join(lines) + "\n")
    checks.save(stored)
    review = [(p["name"], checks.review_state(p, stored)) for p in programmes]
    due = [name for name, r in review if r["state"] == "reverify"]
    print(f"{len(programmes)} programmes read; {len(due)} due a re-check: {', '.join(due) or 'none'}.")
    return 1 if gone else 0


if __name__ == "__main__":
    sys.exit(main())
