import asyncio
from datetime import date

import pytest

from src.engines import market_feed


def _items():
    return [
        {"title": "Remedial Health raises $12M Series A", "date": "2023-08-10"},
        {"title": "Remedial Health raises $12M Series A", "date": "2023-08-10"},        # repeat of the same headline
        {"title": "Some other startup raises $5M", "date": "2023-08-11"},               # does not name the company
        {"title": "Remedial Health opens a clinic", "date": "2024-05-01"},              # outside the window
        {"title": "Remedial Health appoints a CEO", "date": None},                      # undated
        {"title": "Remedial Healthcare group raises $2M", "date": "2023-08-12"},        # a longer name
    ]


def test_company_history_keeps_only_that_companys_dated_headlines(monkeypatch):
    async def fake_fetch(*args, **kwargs):
        return _items()
    monkeypatch.setattr(market_feed, "_fetch", fake_fetch)
    out = asyncio.run(market_feed.collect_company_history("Remedial Health", date(2023, 8, 1), date(2023, 8, 31), "NG"))
    assert [i["title"] for i in out] == ["Remedial Health raises $12M Series A"]
    assert out[0]["africa_source"] is True and out[0]["country_hint"] == "NG"


def test_company_history_window_is_bounded():
    with pytest.raises(ValueError):
        asyncio.run(market_feed.collect_company_history("Jem", date(2020, 1, 1), date(2022, 1, 1)))
    with pytest.raises(ValueError):
        asyncio.run(market_feed.collect_company_history("Jem", date(2023, 2, 1), date(2023, 1, 1)))


def test_company_history_also_searches_for_acquisitions(monkeypatch):
    seen = []

    async def fake_fetch(client, sem, url, *args, **kwargs):
        seen.append(url)
        return []
    monkeypatch.setattr(market_feed, "_fetch", fake_fetch)
    asyncio.run(market_feed.collect_company_history("Nairabox", date(2025, 10, 1), date(2025, 10, 31), "NG"))
    assert any("acquires" in u for u in seen) and any("raises" in u for u in seen)
