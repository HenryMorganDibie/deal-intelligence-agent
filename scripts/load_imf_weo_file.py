"""Load the IMF World Economic Outlook figures from a file you download yourself, into src/data/imf_outlook.json.

Use this when scripts/refresh_imf_outlook.py cannot reach the IMF's API (the IMF sometimes refuses the workflow runner),
or simply after each release in April and October:

  1. Open the IMF's World Economic Outlook database page for the new edition in a browser and download the full data
     file ("By Countries", all subjects), a tab-separated file with one row per country and subject and one column per
     year.
  2. Run:  python scripts/load_imf_weo_file.py path/to/the-file.xls [--edition "October 2026"]
  3. Review `git diff --stat src/data/imf_outlook.json`, then commit and push. The API deploy serves the new file.

The loader reads the same four subjects the country pages show (growth, inflation, government debt, current account),
keeps the same window of years as the API refresh, and refuses to write anything when a subject or too many countries
are missing, so a wrong or cut-off file cannot replace good data. Nothing is fetched from the network.
"""
from __future__ import annotations

import argparse
import csv
import io
import json
import re
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.data import africa_countries  # noqa: E402
from src.engines.country_dashboard import IMF_INDICATORS  # noqa: E402

OUT = Path(__file__).resolve().parents[1] / "src" / "data" / "imf_outlook.json"
MIN_COUNTRIES = 45                      # of the 54; the IMF leaves a few without a figure for some subjects
MISSING = {"", "n/a", "na", "--", "-", "..."}


class WeoFileError(ValueError):
    """The file is not a usable World Economic Outlook download."""


def decode(raw: bytes) -> str:
    """The IMF's files have been UTF-16, UTF-8 (with or without a mark) and Latin-1 over the years."""
    if raw[:2] in (b"\xff\xfe", b"\xfe\xff"):
        return raw.decode("utf-16")
    for encoding in ("utf-8-sig", "latin-1"):
        try:
            return raw.decode(encoding)
        except UnicodeDecodeError:
            continue
    raise WeoFileError("the file's text encoding could not be read")


def parse(text: str, today: date, iso3: set[str] | None = None) -> tuple[dict[str, dict], str | None]:
    """Return ({indicator: {ISO3: {year: value}}}, edition text or None) for the African countries in the file."""
    iso3 = iso3 if iso3 is not None else {c.iso3 for c in africa_countries.COUNTRIES}
    years = {str(y) for y in range(today.year - 6, today.year + 6)}
    edition = None
    found = re.search(r"World Economic Outlook(?: Database)?,?\s+((?:April|October)\s+20\d\d)", text, re.I)
    if found:
        edition = found.group(1).title()
    first = text.lstrip("\ufeff").split("\n", 1)[0]
    delimiter = "\t" if first.count("\t") >= first.count(",") else ","
    reader = csv.reader(io.StringIO(text.lstrip("\ufeff")), delimiter=delimiter)
    header = [h.strip() for h in next(reader, [])]
    lower = [h.lower() for h in header]
    for needed in ("iso", "weo subject code"):
        if needed not in lower:
            raise WeoFileError(f"column '{needed}' not found; this does not look like the IMF 'By Countries' file")
    i_iso, i_subject = lower.index("iso"), lower.index("weo subject code")
    year_columns = {h: i for i, h in enumerate(header) if h in years}
    if not year_columns:
        raise WeoFileError("no year columns in the expected range were found")
    series: dict[str, dict] = {indicator: {} for indicator in IMF_INDICATORS}
    for row in reader:
        if len(row) <= max(i_iso, i_subject):
            continue
        code, subject = row[i_iso].strip().upper(), row[i_subject].strip()
        if subject not in series or code not in iso3:
            continue
        values = {}
        for year, index in year_columns.items():
            if index >= len(row):
                continue
            cell = row[index].strip().replace(",", "")
            if cell.lower() in MISSING:
                continue
            try:
                values[year] = float(cell)
            except ValueError:
                continue
        if values:
            series[subject][code] = values
    return series, edition


def check(series: dict[str, dict]) -> list[str]:
    """Reasons the parsed data must not be saved; empty when it is complete enough."""
    return [f"{indicator}: {len(rows)} countries (at least {MIN_COUNTRIES} are required)"
            for indicator, rows in series.items() if len(rows) < MIN_COUNTRIES]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0])
    parser.add_argument("file", type=Path)
    parser.add_argument("--edition", help='for example "October 2026"; read from the file when it states one')
    parser.add_argument("--out", type=Path, default=OUT, help="where to write (default: src/data/imf_outlook.json)")
    args = parser.parse_args(argv)
    try:
        series, edition = parse(decode(args.file.read_bytes()), date.today())
    except (OSError, WeoFileError) as exc:
        print(f"Nothing saved: {exc}", file=sys.stderr)
        return 1
    problems = check(series)
    if problems:
        print("Nothing saved, the file is incomplete:\n  " + "\n  ".join(problems), file=sys.stderr)
        return 1
    edition = args.edition or edition
    out = {"retrieved": date.today().isoformat(),
           "source": "IMF World Economic Outlook" + (f", {edition}" if edition else "") + " (file download)",
           "series": series}
    previous = json.loads(args.out.read_text()) if args.out.exists() else {}
    if previous.get("series") == series:
        print("IMF outlook unchanged")
        return 0
    args.out.write_text(json.dumps(out, indent=1, sort_keys=True) + "\n")
    print(f"IMF outlook saved from {args.file.name}: {sum(len(v) for v in series.values())} country series"
          + (f", edition {edition}" if edition else ", edition not stated in the file (pass --edition)"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
