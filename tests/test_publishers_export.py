"""The homepage ticker lists every publisher the collector reads."""
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_committed_publisher_list_matches_the_collector_configuration():
    result = subprocess.run([sys.executable, str(ROOT / "scripts" / "export_publishers.py"), "--check"])
    assert result.returncode == 0, "run: python scripts/export_publishers.py"


def test_every_configured_news_feed_is_listed_once():
    from src.tools import africa_tool as tool
    listed = json.loads((ROOT / "web" / "data" / "publishers.json").read_text(encoding="utf-8"))["news"]
    assert len(listed) == len(set(listed))
    for name in tool.AFRICAN_NEWS_FEEDS:
        assert name.split(" (")[0] in listed or name in listed
