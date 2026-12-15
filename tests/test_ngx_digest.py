
from src.engines import ngx_digest, ngx_week
from tests.test_ngx_week import TODAY, _data, _quotes

OFFICIAL = {"available": True, "as_of": "2026-12-14", "stale": False,
            "asi": {"level": 225958.05, "day_pct": -0.25, "week_pct": -4.42},
            "sectors": [{"name": "Banking", "level": 2174.51, "day_pct": 0.1, "week_pct": -3.0}]}


def _week():
    w = ngx_week.build(_data(), _quotes(), TODAY)
    w["text"] = ngx_week.summary_text(w)
    return w


def test_digest_carries_the_recap_official_sectors_and_link_without_dashes():
    subject, page, text = ngx_digest.render(_week(), OFFICIAL)
    assert subject.startswith("NGX week in review, 2026-12-07 to 2026-12-14, All Share Index ")
    assert "Banking 2,174.51, +0.10% on the day, -3.00% over five days" in text
    assert "https://deal-intelligence.app/markets/week?market=ngx" in text and "Jaiz Bank" in text
    assert "—" not in text and "–" not in text and "—" not in page and "–" not in page


def test_digest_says_so_when_the_official_list_could_not_be_read():
    _, _, text = ngx_digest.render(_week(), {"available": False})
    assert "not read this morning" in text
