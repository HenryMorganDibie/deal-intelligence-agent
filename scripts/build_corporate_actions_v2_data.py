"""Freeze the figures for version 2 of the NGX corporate actions report (2014 to 2026).

Two steps, so the figures can be rebuilt without the scanner's scratch files:

    python scripts/build_corporate_actions_v2_data.py snapshot SCAN_DIR
        Reads the per year scan outputs (actions_YYYY.json, actions_YYYY.held.json, the scan logs) and writes
        seed/ngx_scan_2014_2026.json, the rows and per year list facts exactly as the scanner reported them.

    python scripts/build_corporate_actions_v2_data.py build
        Applies the report's rules to that snapshot and writes web/lib/corporate-actions-v2-data.ts, the rows CSV and
        the set aside days CSV. The page, the PDFs and the CSVs are all built from these values.

The rules are the engine's own (src/engines/corporate_actions.py): hold rows whose previous close is more than 7 days
back, set aside any day with 10 or more shares re-priced, set aside rows whose reference is above the previous close.
Days on which a quarter of the board differed were already set aside by the scanner and are read from its logs.
"""
from __future__ import annotations

import argparse
import csv
import json
import re
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.engines import corporate_actions as ca  # noqa: E402

REPORT_DATE = "31 December 2026"
SNAPSHOT = ROOT / "seed" / "ngx_scan_2014_2026.json"
SEED = ROOT / "seed" / "ngx_corporate_actions_seed.json"
CHECK = ROOT / "seed" / "ngx_unreadable_lists_check.json"
OUT_TS = ROOT / "web" / "lib" / "corporate-actions-v2-data.ts"
OUT_ROWS = ROOT / "web" / "public" / "reports" / "ngx-corporate-actions-2026-v2.csv"
OUT_DAYS = ROOT / "web" / "public" / "reports" / "ngx-corporate-actions-2026-v2-set-aside-days.csv"
YEARS = list(range(2014, 2027))
DASHES = ("\u2014", "\u2013")


def year_facts(log: str) -> dict:
    def grab(pattern: str) -> int:
        m = re.search(pattern, log)
        if not m:
            raise SystemExit(f"scan log lacks: {pattern}")
        return int(m.group(1))
    gaps = re.search(r"gap days set aside as unverifiable \((\d+)\): (.*)", log)
    return {
        "listsInRange": grab(r"(\d+) in range"),
        "listsRead": grab(r"lists read (\d+)"),
        "listsUnreadable": grab(r"unreadable (\d+)"),
        "unreadableDays": re.findall(r"  (\d{4}-\d{2}-\d{2}): no readable price list", log),
        "shares": grab(r"; (\d+) shares;"),
        "refusedForDates": grab(r"rows the table would refuse: (\d+)"),
        "mislabelled": [{"fileDate": a, "contentDate": b}
                        for a, b in re.findall(r"\('(\d{4}-\d{2}-\d{2})', '(\d{4}-\d{2}-\d{2})'\)",
                                               re.search(r"mislabelled lists.*", log).group(0))],
        "gapDays": [{"date": d, "shares": int(n)}
                    for d, n in re.findall(r"(\d{4}-\d{2}-\d{2}) \((\d+) shares\)", gaps.group(2))] if gaps else [],
    }


def make_snapshot(scan_dir: Path) -> None:
    """Merge the per year scan outputs. kept_all.json and held_all.json are the merged, de-duplicated rows of every year;
    2024 comes from the single year run recorded in scan2024b.log, the other years from full/scan_YYYY.log."""
    rows: dict[tuple, dict] = {}
    for name in ("kept_all.json", "held_all.json"):
        for r in json.loads((scan_dir / name).read_text()):
            rows[(r["symbol"], r["effective_date"])] = {k: v for k, v in r.items() if not k.startswith("_")}
    facts = {}
    for y in YEARS:
        log = (scan_dir / ("scan2024b.log" if y == 2024 else f"full/scan_{y}.log")).read_text()
        facts[str(y)] = year_facts(log)
    ordered = sorted(rows.values(), key=lambda r: (r["effective_date"], r["symbol"]))
    SNAPSHOT.write_text(json.dumps({"scanned": REPORT_DATE, "years": facts, "rows": ordered}, indent=1) + "\n")
    print(f"wrote {SNAPSHOT.relative_to(ROOT)}: {len(ordered)} rows")


def check_text(obj) -> None:
    text = json.dumps(obj, ensure_ascii=False)
    if any(d in text for d in DASHES):
        raise SystemExit("a dash got into the frozen text")


def build() -> None:
    snap = json.loads(SNAPSHOT.read_text())
    seed = [ca.from_row(r) for r in json.loads(SEED.read_text())]
    seeded = {(a.exchange, a.symbol, a.effective_date) for a in seed}
    unread = json.loads(CHECK.read_text())
    assert set(unread["days"]) == {d for y in snap["years"].values() for d in y["unreadableDays"]}, "check file and scan disagree"
    scan_all = [ca.from_row(r) for r in snap["rows"]]
    also_sourced = [a for a in scan_all if (a.exchange, a.symbol, a.effective_date) in seeded]
    scan = [a for a in scan_all if (a.exchange, a.symbol, a.effective_date) not in seeded]

    after_hold, held = ca.hold_long_gaps(scan)
    after_crowd, crowded_days = ca.split_crowded_days(after_hold)
    counted, raised = ca.split_raised_references(after_crowd)
    crowd_rows = [a for a in after_hold if a.effective_date in crowded_days]
    assert len(scan) == len(held) + len(crowd_rows) + len(raised) + len(counted)
    assert not any(a.effective_date in crowded_days for a in also_sourced), "a sourced row sits on a crowded day"

    def ratio(a):
        return a.reference / a.prev_close

    # Per year facts, then what the rules did to each year.
    years = []
    for y in YEARS:
        f = snap["years"][str(y)]
        yr = lambda rows: [a for a in rows if a.effective_date.year == y]  # noqa: E731
        years.append({
            "year": y, "listsInRange": f["listsInRange"], "listsRead": f["listsRead"],
            "listsUnreadable": f["listsUnreadable"], "unreadableDays": f["unreadableDays"],
            "mislabelled": len(f["mislabelled"]), "shares": f["shares"],
            "gapDays": len(f["gapDays"]), "refusedForDates": f["refusedForDates"],
            "heldRows": len(yr(held)), "crowdedDays": sum(1 for d in crowded_days if d.year == y),
            "crowdedRows": len(yr(crowd_rows)), "raisedRows": len(yr(raised)),
            "counted": len(yr(counted)), "sourced": len([a for a in seed if a.effective_date.year == y]),
        })

    bands_def = [("More than 50% lower", 0.0, 0.5), ("25% to 50% lower", 0.5, 0.75), ("10% to 25% lower", 0.75, 0.9),
                 ("3% to 10% lower", 0.9, 0.97), ("0.5% to 3% lower", 0.97, 0.995), ("Under 0.5% lower", 0.995, 1.0)]
    bands = [{"label": lab, "rows": sum(1 for a in counted if lo <= ratio(a) < hi)} for lab, lo, hi in bands_def]
    months = [sum(1 for a in counted if a.effective_date.month == m) for m in range(1, 13)]
    by_symbol = Counter(a.symbol for a in counted)
    top = [{"symbol": s, "days": n} for s, n in by_symbol.most_common(10)]
    largest = [{"symbol": a.symbol, "effective": a.effective_date.isoformat(), "previousClose": a.prev_close,
                "reference": a.reference, "factor": round(ratio(a), 3)}
               for a in sorted(counted, key=ratio) if ratio(a) < 0.75]
    per_day = Counter(a.effective_date for a in after_hold)
    crowded_out = []
    for d, n in sorted(crowded_days.items()):
        rows_d = [a for a in crowd_rows if a.effective_date == d]
        crowded_out.append({"date": d.isoformat(), "shares": n,
                            "aboveCloseShare": round(sum(1 for a in rows_d if a.reference > a.prev_close) / n, 2)})
    other_up = sum(1 for a in counted + raised if a.reference > a.prev_close)
    up_outside = len(raised)
    up_on_crowded = sum(1 for a in crowd_rows if a.reference > a.prev_close)
    quiet_max = max(n for d, n in per_day.items() if d not in crowded_days)
    gap_days = sorted(((g["date"], g["shares"]) for y in YEARS for g in snap["years"][str(y)]["gapDays"]))
    assert other_up == up_outside

    held_out = [{"symbol": a.symbol, "effective": a.effective_date.isoformat(), "previousDay": a.previous_day.isoformat(),
                 "previousClose": a.prev_close, "reference": a.reference, "days": (a.effective_date - a.previous_day).days}
                for a in sorted(held, key=lambda a: a.effective_date)]
    totals = {
        "listsInRange": sum(y["listsInRange"] for y in years), "listsRead": sum(y["listsRead"] for y in years),
        "listsUnreadable": sum(y["listsUnreadable"] for y in years), "mislabelled": sum(y["mislabelled"] for y in years),
        "gapDays": len(gap_days), "refusedForDates": sum(y["refusedForDates"] for y in years),
        "scanRows": len(scan_all), "alsoSourced": len(also_sourced), "held": len(held),
        "crowdedDays": len(crowded_days), "crowdedRows": len(crowd_rows), "raised": len(raised),
        "counted": len(counted), "sourced": len(seed), "stored": len(counted) + len(seed),
        "inTable": len(counted) + len(seed) + len(crowd_rows) + len(raised),
        "shares": len(by_symbol), "quietDayMax": quiet_max, "upOnCrowdedDays": up_on_crowded,
        "firstDay": min(a.effective_date for a in counted).isoformat(),
        "lastDay": max(a.effective_date for a in counted).isoformat(),
        "aprToJun": sum(months[3:6]), "marToSep": sum(months[2:9]),
        "belowHalf": bands[0]["rows"], "underHalfPercent": bands[5]["rows"],
        "medianDropPct": round(100 * (1 - sorted(ratio(a) for a in counted)[len(counted) // 2]), 2),
    }
    # Recall: how many of the sourced actions the scan finds on its own, and why it misses the rest.
    gap_set = {d for d, _ in gap_days}
    scan_keys = {(a.symbol, a.effective_date) for a in scan_all}
    missed = []
    for a in seed:
        if (a.symbol, a.effective_date) in scan_keys:
            continue
        back = (a.effective_date - a.previous_day).days if a.previous_day else None
        why = ("the ex-day is one the scan set aside as unverifiable" if a.effective_date.isoformat() in gap_set
               else f"the scan did not surface it; the previous close we hold is {back} days before the ex-day")
        missed.append({"symbol": a.symbol, "effective": a.effective_date.isoformat(), "why": why})
    totals["sourcedFound"] = len(seed) - len(missed)
    layouts = Counter(unread["days"].values())
    totals["noReferenceColumn"] = layouts["no_reference_column"]
    totals["emptyEquityTable"] = layouts["empty_equity_table"]
    totals["bracketDays"] = unread["bracketCheck"]["daysChecked"]
    totals["bracketFigures"] = unread["bracketCheck"]["bracketedFigures"]
    totals["bracketMatched"] = unread["bracketCheck"]["matchedKnownReference"]
    totals["impliedCandidates"] = unread["impliedCheck"]["candidates"]
    totals["impliedFalls"] = unread["impliedCheck"]["falls"]
    totals["impliedRises"] = unread["impliedCheck"]["rises"]
    out = {"totals": totals, "years": years, "bands": bands, "months": months, "top": top, "largest": largest,
           "crowded": crowded_out, "held": held_out, "missed": missed}
    check_text(out)

    ts = (
        "/** Frozen figures for version 2 of the NGX corporate actions report. Generated by\n"
        " * scripts/build_corporate_actions_v2_data.py from seed/ngx_scan_2014_2026.json and\n"
        " * seed/ngx_corporate_actions_seed.json; do not edit by hand. The page, the PDFs and the CSVs are built from these. */\n\n"
        f"export const REPORT_DATE_V2 = {json.dumps(REPORT_DATE)};\n\n"
        f"export const TOTALS = {json.dumps(totals, indent=2)} as const;\n\n"
        "export type YearFacts = {\n  year: number; listsInRange: number; listsRead: number; listsUnreadable: number; unreadableDays: string[];\n"
        "  mislabelled: number; shares: number; gapDays: number; refusedForDates: number; heldRows: number; crowdedDays: number;\n"
        "  crowdedRows: number; raisedRows: number; counted: number; sourced: number;\n};\n\n"
        f"export const YEARS: YearFacts[] = {json.dumps(years, indent=2)};\n\n"
        f"export const BANDS = {json.dumps(bands, indent=2)} as const;\n\n"
        f"export const MONTH_COUNTS = {json.dumps(months)} as const;\n\n"
        f"export const TOP_SHARES = {json.dumps(top, indent=2)} as const;\n\n"
        f"export const LARGEST = {json.dumps(largest, indent=2)} as const;\n\n"
        f"export const CROWDED = {json.dumps(crowded_out, indent=2)} as const;\n\n"
        f"export const HELD_V2 = {json.dumps(held_out, indent=2)} as const;\n\n"
        f"export const MISSED = {json.dumps(missed, indent=2)} as const;\n"
    )
    OUT_TS.write_text(ts)

    def cells(a, status, reason):
        return [status, reason, a.exchange, a.symbol, a.company or "", a.effective_date, a.previous_day or "", a.prev_close,
                a.reference, a.adjustment, a.close, a.action_type, a.evidence, a.terms or "",
                a.sources[0]["url"] if a.sources else ""]

    with OUT_ROWS.open("w", newline="") as fh:
        w = csv.writer(fh, lineterminator="\n")
        w.writerow(["status", "reason", "exchange", "symbol", "company", "effective_date", "previous_day", "previous_close",
                    "reference", "adjustment", "close", "action_type", "evidence", "terms", "source_url"])
        for a in seed:
            w.writerow(cells(a, "counted", "tied to a source we read"))
        for a in counted:
            w.writerow(cells(a, "counted", "exchange list alone, type not named"))
        for a in sorted(crowd_rows, key=lambda a: (a.effective_date, a.symbol)):
            w.writerow(cells(a, "set aside", f"{crowded_days[a.effective_date]} shares re-priced on one day, a day with a missing or mislabelled list"))
        for a in sorted(raised, key=lambda a: (a.effective_date, a.symbol)):
            w.writerow(cells(a, "set aside", "reference above the previous close, not an entitlement of any ordinary kind"))
        for a in sorted(held, key=lambda a: (a.effective_date, a.symbol)):
            w.writerow(cells(a, "held for a source", f"previous close is {(a.effective_date - a.previous_day).days} days before the ex-day"))
    with OUT_DAYS.open("w", newline="") as fh:
        w = csv.writer(fh, lineterminator="\n")
        w.writerow(["date", "reason", "shares_showing_a_difference"])
        for d, n in gap_days:
            w.writerow([d, "a quarter or more of the board differed: list missing or mislabelled", n])
        for d, n in sorted(crowded_days.items()):
            w.writerow([d.isoformat(), "10 or more shares re-priced on one day: list missing or mislabelled", n])
        for y in YEARS:
            for d in snap["years"][str(y)]["unreadableDays"]:
                why = ("the file holds a price and a percent change but no previous close column, so the reference price cannot be read"
                       if unread["days"][d] == "no_reference_column" else "the equity table in the file is empty")
                w.writerow([d, f"price list could not be read: {why}", ""])
    print(f"wrote {OUT_TS.relative_to(ROOT)}, {OUT_ROWS.name}, {OUT_DAYS.name}")
    print(json.dumps(totals))


def main() -> None:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("snapshot")
    s.add_argument("scan_dir", type=Path)
    sub.add_parser("build")
    args = ap.parse_args()
    make_snapshot(args.scan_dir) if args.cmd == "snapshot" else build()


if __name__ == "__main__":
    main()
