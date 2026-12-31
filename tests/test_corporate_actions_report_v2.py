"""The frozen figures of the NGX corporate actions report, version 2, follow from the scan snapshot and the engine's rules."""
import json
from datetime import date
from pathlib import Path

import pytest

from src.engines import corporate_actions as ca

ROOT = Path(__file__).resolve().parents[1]
SNAP = ROOT / "seed" / "ngx_scan_2014_2026.json"
SEED = ROOT / "seed" / "ngx_corporate_actions_seed.json"
pytestmark = pytest.mark.skipif(not SNAP.exists(), reason="scan snapshot not present")


@pytest.fixture(scope="module")
def parts():
    snap = json.loads(SNAP.read_text())
    seeded = {(r["symbol"], r["effective_date"]) for r in json.loads(SEED.read_text())}
    scan = [ca.from_row(r) for r in snap["rows"] if (r["symbol"], r["effective_date"]) not in seeded]
    after_hold, held = ca.hold_long_gaps(scan)
    after_crowd, crowded = ca.split_crowded_days(after_hold)
    counted, raised = ca.split_raised_references(after_crowd)
    return scan, held, crowded, counted, raised


def test_every_scan_row_is_counted_set_aside_or_held_once(parts):
    scan, held, crowded, counted, raised = parts
    crowd_rows = [a for a in scan if a.effective_date in crowded]
    assert len(counted) + len(raised) + len(crowd_rows) + len(held) == len(scan)


def test_the_crowded_day_limit_sits_in_a_gap_between_ordinary_and_crowded_days(parts):
    scan, held, crowded, counted, raised = parts
    per_day: dict[date, int] = {}
    for a in scan:
        if a not in held:
            per_day[a.effective_date] = per_day.get(a.effective_date, 0) + 1
    ordinary = max(n for d, n in per_day.items() if d not in crowded)
    assert ordinary < ca.MAX_ADJUSTED_PER_DAY <= min(crowded.values())


def test_a_counted_row_is_a_fall_on_an_ordinary_day_with_a_near_previous_close(parts):
    counted = parts[3]
    assert counted and all(a.reference < a.prev_close for a in counted)
    assert all((a.effective_date - a.previous_day).days <= ca.MAX_GAP_DAYS for a in counted)


def test_the_frozen_page_data_matches_the_rules():
    ts = (ROOT / "web" / "lib" / "corporate-actions-v2-data.ts").read_text()
    snap = json.loads(SNAP.read_text())
    seeded = {(r["symbol"], r["effective_date"]) for r in json.loads(SEED.read_text())}
    scan = [ca.from_row(r) for r in snap["rows"] if (r["symbol"], r["effective_date"]) not in seeded]
    counted = ca.split_raised_references(ca.split_crowded_days(ca.hold_long_gaps(scan)[0])[0])[0]
    assert f'"counted": {len(counted)}' in ts


def test_no_dash_in_the_frozen_text():
    for name in ("corporate-actions-v2-data.ts",):
        assert "\u2014" not in (ROOT / "web" / "lib" / name).read_text()
        assert "\u2013" not in (ROOT / "web" / "lib" / name).read_text()


def test_the_unreadable_list_check_covers_exactly_the_days_the_scan_could_not_read():
    check = json.loads((ROOT / "seed" / "ngx_unreadable_lists_check.json").read_text())
    snap = json.loads(SNAP.read_text())
    scan_days = {d for y in snap["years"].values() for d in y["unreadableDays"]}
    assert set(check["days"]) == scan_days
    assert set(check["days"].values()) <= {"no_reference_column", "empty_equity_table"}
    assert check["bracketCheck"]["matchedKnownReference"] == 0
