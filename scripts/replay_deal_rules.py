#!/usr/bin/env python3
"""Replay the current deal rules over every stored deal and report drift. Report only: nothing is written.

Two checks per visible, unreviewed record:
  pending_rules      deal_quality.review or deals.reclassify would still change the record. Every ingest applies
                     these, so a record listed here after an ingest means the ingest did not reach it.
  extractor_rejects  (transactions only, not investment opportunities) no source headline of the record passes deals.extract_deal any more (tried with and without
                     African context). Headlines are stored without their snippets, so a few listed records are
                     real deals the extractor reads only with the snippet; the list is a review queue, not a verdict.

Exit status: 1 when pending_rules is not empty, otherwise 0. The summary is written to GITHUB_STEP_SUMMARY."""
from __future__ import annotations

import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from src.engines import deal_quality, deals  # noqa: E402


def replay(records: list[dict]) -> dict:
    pending: list[dict] = []
    rejected: list[dict] = []
    checked = 0
    for r in records:
        if not deals.is_visible(r) or r.get("reviewed_on"):
            continue
        checked += 1
        proposed = deal_quality.review(r) or deals.reclassify(r) or {}
        # The rules restate a correction already stored; only a value that differs is still pending.
        change = {k: v for k, v in proposed.items() if r.get(k) != v}
        row = {"id": r.get("id"), "country": r.get("country"), "headline": (r.get("headline") or "")[:120]}
        if change:
            pending.append({**row, "change": change.get("excluded") or sorted(change)})
        if deals.is_investment_opportunity(r):
            continue                      # a solicitation is not read by the deal extractor, so it cannot drift from it
        sources = r.get("sources") or [{}]
        accepted = False
        for s in sources:
            title = s.get("title") or r.get("headline") or ""
            for ctx in ({}, {"africa_source": True, "country_hint": r.get("country")}):
                if deals.extract_deal(title, publisher=s.get("publisher") or "", **ctx):
                    accepted = True
                    break
            if accepted:
                break
        if not accepted:
            rejected.append(row)
    return {"checked": checked, "pending_rules": pending, "extractor_rejects": rejected}


def render(result: dict) -> str:
    lines = [f"Deal rule replay: {result['checked']} stored deals checked",
             f"- pending rule changes: {len(result['pending_rules'])}",
             f"- extractor no longer accepts: {len(result['extractor_rejects'])}"]
    for title, key in (("Pending rule changes", "pending_rules"), ("Extractor rejects (review queue)", "extractor_rejects")):
        if result[key]:
            lines += ["", f"{title}:"]
            lines += [f"  {x['id']} [{x['country']}] {x['headline']}" + (f"  -> {x['change']}" if "change" in x else "")
                      for x in result[key]]
    return "\n".join(lines)


def main() -> int:
    from src import hosted_market
    records = hosted_market._load_rpc_pages("deals", hosted_market.HISTORY_START.isoformat(), visible=True)
    result = replay(records)
    text = render(result)
    print(text)
    summary = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary:
        with open(summary, "a", encoding="utf-8") as fh:
            fh.write("```\n" + text + "\n```\n")
    return 1 if result["pending_rules"] else 0


if __name__ == "__main__":
    sys.exit(main())
