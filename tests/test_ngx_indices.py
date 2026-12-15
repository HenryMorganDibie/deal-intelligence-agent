from datetime import date
from pathlib import Path

import pytest

from src.engines import ngx_indices as n

TEXT = (Path(__file__).parent / "fixtures_ngx_coverpage.txt").read_text()   # NGX Daily Official List for 14/12/2026


def test_parse_reads_asi_cap_and_every_index_on_both_pages():
    p = n.parse_coverpage(TEXT)
    assert p["list_date"] == "2026-12-14"
    assert p["asi"]["2026-12-14"] == 225958.05
    assert p["cap"]["2026-12-08"] == 228635213856077.13
    assert len(p["asi"]) == 5
    assert len(p["indices"]) == 19                    # 11 on page one, 8 on page two
    assert p["indices"]["NGXBNK"]["values"]["2026-12-14"] == 2174.51
    assert p["indices"]["NGXINDUSTR"]["values"]["2026-12-10"] == 10674.09
    assert p["indices"]["NGXOILGAS"]["name"] == "NGX Oil/Gas Index"


def test_parse_rejects_other_documents():
    with pytest.raises(ValueError):
        n.parse_coverpage("Some other notice")
    with pytest.raises(ValueError):
        n.parse_coverpage("Daily Official List For 14/12/2026\nnothing else")


def test_table_changes_and_sector_order():
    t = n.table(n.merge([n.parse_coverpage(TEXT)]), date(2026, 12, 15))
    assert t["as_of"] == "2026-12-14" and t["age_days"] == 1 and not t["stale"]
    assert [r["symbol"] for r in t["sectors"]] == ["NGXBNK", "NGXINS", "NGXCNSMRGDS", "NGXOILGAS", "NGXINDUSTR"]
    bank = t["sectors"][0]
    assert bank["day_pct"] == pytest.approx(-1.04, abs=0.01)          # 2197.27 to 2174.51
    assert bank["week_pct"] is None                                     # one file holds only four earlier days
    assert t["asi"]["day_pct"] == pytest.approx(-0.25, abs=0.01)       # 226518.38 to 225958.05


def test_table_marks_old_lists_stale():
    t = n.table(n.merge([n.parse_coverpage(TEXT)]), date(2026, 12, 25))
    assert t["stale"] is True


def test_fetch_walks_back_over_missing_days_and_joins_two_files():
    older = TEXT.replace("14/12/2026", "07/12/2026").replace("11/12/2026", "04/12/2026").replace("10/12/2026", "03/12/2026") \
        .replace("09/12/2026", "02/12/2026").replace("08/12/2026", "01/12/2026")
    asked = []

    def get(url):
        asked.append(url)
        if "15-12-2026" in url:
            return None                                                  # not published yet
        return b"new" if "14-12-2026" in url else b"old" if "07-12-2026" in url else None

    s = n.fetch(get, lambda b: TEXT if b == b"new" else older, date(2026, 12, 15))
    assert len(s["asi"]) == 10
    assert sorted(s["asi"])[0] == "2026-12-01" and sorted(s["asi"])[-1] == "2026-12-14"
    t = n.table(s, date(2026, 12, 15))
    assert t["sectors"][0]["week_pct"] is not None


def test_fetch_survives_unreadable_files():
    def bad(_):
        raise RuntimeError("boom")
    assert n.table(n.fetch(lambda u: b"x", bad, date(2026, 12, 15)))["available"] is False
