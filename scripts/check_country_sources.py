"""Fail when the country-page source files in the repository are older than their publishers' release cycle allows.

The files are refreshed by workflows (IMF outlook, World Bank indicators, sovereign debt and trade). A workflow can
fail quietly for weeks, for example when a publisher refuses the runner, and the country pages then keep showing
last cycle's numbers without saying so. This check turns that into a visible failure.

  IMF World Economic Outlook  published in April and October. The file must have been retrieved after the latest
                              release, with 14 days of grace for the release itself and for retries.
  World Bank files            refreshed monthly; older than MAX_MONTHLY_DAYS means the refresh has stopped.

Run: python scripts/check_country_sources.py
"""
from __future__ import annotations

import json
import sys
from datetime import date, timedelta
from pathlib import Path

DATA = Path(__file__).resolve().parents[1] / "src" / "data"
# The WEO is released in mid April and mid October; these dates fall after the release.
IMF_RELEASE_AFTER = ((4, 20), (10, 20))
IMF_GRACE_DAYS = 14
MAX_MONTHLY_DAYS = 45
# The World Bank's Africa Economic Update comes out in April and October and the regional file is updated by hand, so it
# is overdue once the edition it holds is older than this (a month after the next edition is normally published).
REGIONAL_FILE = "world_bank_regional_outlook.json"
REGIONAL_MAX_DAYS = 210
MONTHLY_FILES = {
    "country_indicators.json": "World Bank indicators (monthly refresh)",
    "country_debt.json": "sovereign debt and trade (monthly refresh)",
}


def latest_imf_release_boundary(today: date) -> date:
    """The most recent April or October release cut-off on or before `today`."""
    candidates = [date(y, m, d) for y in (today.year - 1, today.year) for m, d in IMF_RELEASE_AFTER]
    return max(c for c in candidates if c <= today)


def evaluate(retrieved: dict[str, str | None], today: date) -> list[str]:
    """Problems found, one line each, for a mapping of file name to its `retrieved` date (YYYY-MM-DD)."""
    problems: list[str] = []
    imf = _parse(retrieved.get("imf_outlook.json"))
    boundary = latest_imf_release_boundary(today)
    if imf is None:
        problems.append("imf_outlook.json: no readable retrieval date")
    elif imf < boundary and today >= boundary + timedelta(days=IMF_GRACE_DAYS):
        problems.append(f"imf_outlook.json: retrieved {imf}, before the release cut-off of {boundary}; the IMF figures are from "
                        f"the previous outlook and the refresh has not picked up the new one; download the IMF file and run "
                        f"scripts/load_imf_weo_file.py")
    published = _parse(retrieved.get(REGIONAL_FILE))
    if published is None:
        problems.append(f"{REGIONAL_FILE}: no readable publication date")
    elif (today - published).days > REGIONAL_MAX_DAYS:
        problems.append(f"{REGIONAL_FILE}: holds the edition published {published}, {(today - published).days} days ago; "
                        f"a newer Africa Economic Update is due, so update the regional figures from its release")
    for name, label in MONTHLY_FILES.items():
        got = _parse(retrieved.get(name))
        if got is None:
            problems.append(f"{name}: no readable retrieval date")
        elif (today - got).days > MAX_MONTHLY_DAYS:
            problems.append(f"{name}: retrieved {got}, {(today - got).days} days ago; the {label} has stopped")
    return problems


def _parse(text: str | None) -> date | None:
    try:
        return date.fromisoformat(str(text)[:10])
    except ValueError:
        return None


def main() -> int:
    retrieved = {}
    for name in ["imf_outlook.json", REGIONAL_FILE, *MONTHLY_FILES]:
        try:
            saved = json.loads((DATA / name).read_text())
            retrieved[name] = saved.get("published") if name == REGIONAL_FILE else saved.get("retrieved")
        except (OSError, ValueError):
            retrieved[name] = None
    problems = evaluate(retrieved, date.today())
    for line in problems:
        print(f"::error::{line}")
    if not problems:
        print("Country source files are within their release cycles: " +
              ", ".join(f"{k} {v}" for k, v in retrieved.items()))
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
