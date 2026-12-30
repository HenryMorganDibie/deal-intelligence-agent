"""Freeze the figures for the NGX corporate actions report from their sources.

    python scripts/build_corporate_actions_report_data.py \\
        --seed seed/ngx_corporate_actions_seed.json \\
        --scan actions_2024.json --scan-log scan2024b.log

Writes web/lib/corporate-actions-report-data.ts (read by the report page) and
web/public/reports/ngx-corporate-actions-2026-v1.csv (the downloadable figures) from the same rows, so the page and the CSV
cannot disagree. Counts for the scan are read from the scanner's own log, not typed in. The primary source check
(the 107 flagged events read against NGX's daily price lists) is recorded in drafts/cscs/detector_results.md and entered
below as constants, because it was a one off reading and not a script output.
"""
from __future__ import annotations

import argparse
import csv
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.engines import corporate_actions as ca  # noqa: E402

REPORT_DATE = "30 December 2026"

# The fourth pass check, drafts/cscs/detector_results.md: every flagged event read against NGX's price list for that day.
CHECK = {
    "events": 107, "funds": 2, "shares": 105, "adjusted": 103, "unadjusted": 2,
    "factorLow": 0.16, "factorHigh": 10, "factorMedian": 0.88, "dividendSized": 77,
    "closedAbove": 12, "closedBelow": 20,
    "unadjustedBreaks": [
        {"symbol": "IMG", "date": "2022-06-10", "move": "11.00 to 9.15", "note": "Flat at 9.15 afterwards. No notice found."},
        {"symbol": "NAHCO", "date": "2026-05-04", "move": "258.00 to 198.65",
         "note": "First list after the 1 May holiday. No notice found. Not resolved."},
    ],
}


def implied_reference(a: ca.CorporateAction) -> float | None:
    """The reference price the stated terms give, where they give one. A reconstruction scales the price by held/new."""
    if a.prev_close is None:
        return None
    if a.action_type == "cash_dividend" and a.cash_per_share:
        return a.prev_close - a.cash_per_share
    if a.action_type in ("bonus", "multiple") and a.ratio_new and a.ratio_held:
        return (a.prev_close - (a.cash_per_share or 0.0)) / (1 + a.ratio_new / a.ratio_held)
    if a.action_type == "reconstruction" and a.ratio_new and a.ratio_held:
        return a.prev_close * a.ratio_held / a.ratio_new
    return None


def scan_facts(log: str) -> dict:
    def grab(pattern: str, cast=int):
        m = re.search(pattern, log)
        if not m:
            raise SystemExit(f"scan log lacks: {pattern}")
        return cast(m.group(1))
    gaps = re.search(r"gap days set aside as unverifiable \((\d+)\): (.*)", log)
    return {
        "listsInRange": grab(r"(\d+) in range"),
        "listsRead": grab(r"lists read (\d+)"),
        "listsUnreadable": grab(r"unreadable (\d+)"),
        "unreadableDays": re.findall(r"  (\d{4}-\d{2}-\d{2}): no readable price list", log),
        "shares": grab(r"; (\d+) shares;"),
        "adjustmentDays": grab(r"(\d+) adjustment days"),
        "mislabelled": [{"fileDate": a, "contentDate": b}
                        for a, b in re.findall(r"\('(\d{4}-\d{2}-\d{2})', '(\d{4}-\d{2}-\d{2})'\)", log)],
        "gapDays": [{"date": d, "shares": int(n)} for d, n in re.findall(r"(\d{4}-\d{2}-\d{2}) \((\d+) shares\)", gaps.group(2))],
    }


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=Path, required=True)
    ap.add_argument("--scan", type=Path, required=True)
    ap.add_argument("--scan-log", type=Path, required=True)
    args = ap.parse_args()

    seed = [ca.from_row(r) for r in json.loads(args.seed.read_text())]
    scan_all = [ca.from_row(r) for r in json.loads(args.scan.read_text())]
    kept, held = ca.hold_long_gaps(scan_all)
    seeded = {(a.exchange, a.symbol, a.effective_date) for a in seed}
    scan_rows = [a for a in kept if (a.exchange, a.symbol, a.effective_date) not in seeded]
    facts = scan_facts(args.scan_log.read_text())
    facts.update(stored=len(scan_rows), heldRows=len(held), alsoSourced=len(kept) - len(scan_rows))
    assert facts["adjustmentDays"] == len(scan_all), (facts["adjustmentDays"], len(scan_all))

    sourced = []
    for a in seed:
        implied = implied_reference(a)
        diff = None if implied is None or a.reference is None else round(100 * (a.reference - implied) / implied, 2)
        src = a.sources[0]
        sourced.append({
            "symbol": a.symbol, "company": a.company, "effective": a.effective_date.isoformat(),
            "previousDay": a.previous_day.isoformat() if a.previous_day else None,
            "previousClose": a.prev_close, "reference": a.reference, "close": a.close,
            "type": a.action_type, "terms": a.terms, "evidence": a.evidence,
            "impliedReference": None if implied is None else round(implied, 4), "differencePct": diff,
            "sourceUrl": src["url"], "sourceTitle": src.get("title"), "publisher": src.get("publisher"),
            "sourceDate": src.get("date"),
        })

    held_out = [{"symbol": a.symbol, "effective": a.effective_date.isoformat(),
                 "previousDay": a.previous_day.isoformat(), "previousClose": a.prev_close, "reference": a.reference,
                 "days": (a.effective_date - a.previous_day).days} for a in held]

    ts = (
        "/** Frozen figures for the NGX corporate actions report. Generated by scripts/build_corporate_actions_report_data.py\n"
        " * from seed/ngx_corporate_actions_seed.json and the 2024 scan; do not edit by hand. The page, the PDFs and the\n"
        " * CSV are all built from these values. */\n\n"
        f"export const REPORT_DATE = {json.dumps(REPORT_DATE)};\n\n"
        f"export const CHECK = {json.dumps(CHECK, indent=2)} as const;\n\n"
        f"export const SCAN_2024 = {json.dumps(facts, indent=2)} as const;\n\n"
        "export type SourcedAction = {\n  symbol: string; company: string | null; effective: string; previousDay: string | null;\n"
        "  previousClose: number | null; reference: number | null; close: number | null; type: string; terms: string | null;\n"
        "  evidence: string; impliedReference: number | null; differencePct: number | null; sourceUrl: string;\n"
        "  sourceTitle: string | null; publisher: string | null; sourceDate: string | null;\n};\n\n"
        f"export const SOURCED: SourcedAction[] = {json.dumps(sourced, indent=2)};\n\n"
        f"export const HELD = {json.dumps(held_out, indent=2)} as const;\n"
    )
    out_ts = ROOT / "web" / "lib" / "corporate-actions-report-data.ts"
    out_ts.write_text(ts)

    out_csv = ROOT / "web" / "public" / "reports" / "ngx-corporate-actions-2026-v1.csv"
    with out_csv.open("w", newline="") as fh:
        w = csv.writer(fh, lineterminator="\n")
        w.writerow(["status", "exchange", "symbol", "company", "effective_date", "previous_day", "previous_close", "reference",
                    "adjustment", "close", "action_type", "evidence", "terms", "source_url"])
        for status, rows in (("stored", seed), ("stored", scan_rows), ("held for a source", held)):
            for a in rows:
                w.writerow([status, a.exchange, a.symbol, a.company or "", a.effective_date, a.previous_day or "", a.prev_close,
                            a.reference, a.adjustment, a.close, a.action_type, a.evidence, a.terms or "",
                            a.sources[0]["url"] if a.sources else ""])
    print(f"wrote {out_ts.relative_to(ROOT)} and {out_csv.relative_to(ROOT)}: {len(seed)} sourced, {len(scan_rows)} scan, {len(held)} held")


if __name__ == "__main__":
    main()
