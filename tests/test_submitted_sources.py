from datetime import date

from src.engines import submitted_sources as ss

GOOD = {"url": "https://example.org/a", "title": "Acme Ltd secures a loan from Bank X", "date": "2026-03-19",
        "publisher": "Example", "snippet": "", "country_hint": "NG"}


def test_valid_entry_has_no_problems():
    assert ss.problems(GOOD, today=date(2026, 12, 31)) == []


def test_rejects_http_future_date_and_dashes():
    assert ss.problems({**GOOD, "url": "http://example.org/a"})
    assert ss.problems({**GOOD, "date": "2999-01-01"})
    assert ss.problems({**GOOD, "date": "19 March"})
    assert ss.problems({**GOOD, "title": "A \u2013 B"})
    assert ss.problems({**GOOD, "publisher": ""})


def test_items_match_feed_shape_and_skip_invalid():
    items = ss.to_items([GOOD, {**GOOD, "url": "http://x"}])
    assert len(items) == 1 and items[0]["feed"] == "submitted source" and items[0]["africa_source"] is False
    assert {"title", "snippet", "date", "publisher", "url", "country_hint"} <= set(items[0])


def test_add_is_idempotent_and_stores_only_known_fields(tmp_path):
    path = tmp_path / "s.json"
    ss.add({**GOOD, "deal_type": "ipo", "amount_usd": 5}, path)
    ss.add(GOOD, path)
    rows = ss.load(path)
    assert len(rows) == 1 and "deal_type" not in rows[0] and "amount_usd" not in rows[0]


def test_add_refuses_invalid(tmp_path):
    try:
        ss.add({**GOOD, "url": "ftp://x"}, tmp_path / "s.json")
    except ValueError:
        return
    raise AssertionError("expected ValueError")


def test_preview_reports_extraction_rejection():
    r = ss.preview({**GOOD, "title": "Nigeria marks groundbreaking of landmark modernisation of ports"})
    assert r["accepted"] is False and r["stage"] == "extraction"


def test_collect_includes_submitted_items(monkeypatch):
    import asyncio

    from src.engines import market_feed
    monkeypatch.setattr(ss, "load", lambda path=ss.PATH: [GOOD])
    out = asyncio.run(market_feed.collect(include_feeds=False, include_countries=False))
    assert any(i.get("feed") == "submitted source" for i in out)
