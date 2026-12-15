"""Write web/data/publishers.json: every publisher and source the platform reads, for the homepage ticker.

The lists come from the collector's own configuration (src/tools/africa_tool.py), so the homepage cannot drift from
what is actually read. tests/test_publishers_export.py fails when the committed file is out of date.

    python scripts/export_publishers.py          # rewrite the file
    python scripts/export_publishers.py --check  # exit 1 when it is out of date
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
OUT = ROOT / "web" / "data" / "publishers.json"

OFFICIAL = ["SEC EDGAR", "Form 8-K item codes", "Form 4 open-market trades", "Schedule 13D", "NGX disclosures",
            "NSE Kenya documents", "JSE SENS"]
GLOBAL_PRESS = ["Reuters", "Bloomberg", "Financial Times"]
_LANGUAGE_EDITION = re.compile(r"\s*\((?:FR|PT)\)$")


def build() -> dict:
    from src.tools import africa_tool as tool

    news: list[str] = []
    for name in tool.AFRICAN_NEWS_FEEDS:
        shown = _LANGUAGE_EDITION.sub("", name)          # "APO Group (FR)" is the same publisher as "APO Group"
        if shown not in news:
            news.append(shown)
    capital = [row[0] for row in tool.PE_CAPITAL_SOURCES]
    return {
        "official": [*OFFICIAL, *tool.AFRICAN_REGULATORS],
        "global_press": GLOBAL_PRESS,
        "news": news,
        "private_capital": capital,
    }


def main() -> int:
    text = json.dumps(build(), indent=2, ensure_ascii=False) + "\n"
    if "--check" in sys.argv:
        return 0 if OUT.exists() and OUT.read_text(encoding="utf-8") == text else 1
    OUT.write_text(text, encoding="utf-8")
    print(f"wrote {OUT.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
