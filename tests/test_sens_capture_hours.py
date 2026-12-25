from datetime import datetime, timezone

import pytest

from src.engines import sens_log as sl


class _Client:
    def __init__(self, text):
        self.text = text

    def get(self, url):
        text = self.text

        class R:
            def raise_for_status(self):
                pass

        r = R()
        r.text = text
        return r

    def close(self):
        pass


EMPTY = "<html><body>SENS Headlines</body></html>"


def test_empty_page_overnight_is_not_a_failure(tmp_path):
    night = datetime(2026, 12, 16, 23, 23, tzinfo=timezone.utc)      # 01:23 SAST on Thursday
    assert sl.capture(tmp_path / "log.jsonl", _Client(EMPTY), night)["added"] == 0


def test_empty_page_at_weekend_is_not_a_failure(tmp_path):
    sat = datetime(2026, 12, 19, 12, 0, tzinfo=timezone.utc)
    assert sl.capture(tmp_path / "log.jsonl", _Client(EMPTY), sat)["added"] == 0


def test_empty_page_in_trading_day_still_fails(tmp_path):
    day = datetime(2026, 12, 16, 15, 0, tzinfo=timezone.utc)         # 17:00 SAST on Wednesday
    with pytest.raises(RuntimeError):
        sl.capture(tmp_path / "log.jsonl", _Client(EMPTY), day)


def _row(time, code, company, path, title):
    return (f'<tr class=""><td class="mk-center snt__time">{time}</td><td rowspan="1"><a href="/jse/{code}" '
            f'class="snt__code">{code}</a></td><td rowspan="1" class="snt__company snt__wide">{company}</td>'
            f'<th scope="row" class="snt__title"><a href="{path}" class="snt__link">{title}</a></th>'
            f'<td class="mk-num"><strong>1,682</strong></td><td class="mk-center snt__pdfs"><a href="{path}">pdf</a></td></tr>')


CURRENT_PAGE = (
    "<table>"
    + _row("12:43", "MTA", "Metair Investments Limited", "/sens/202612240038A", "Changes to the board and board committees")
    + _row("12:18", "SDO", "Stadio Holdings Limited", "/sens/202612240037A",
           "Dealings in securities by a prescribed officer &amp; a director")
    + _row("12:47", "APF23", "Accelerate Property Fund Limited", "/sens/202612240040A", "Interest payment notifications")
    + "</table>"
)


def test_current_sharenet_layout_is_parsed(tmp_path):
    entries = sl.parse_feed(CURRENT_PAGE)
    assert [e["id"] for e in entries] == ["20261224-37", "20261224-38", "20261224-40"]
    sdo = entries[0]
    assert sdo["date"] == "2026-12-24" and sdo["time"] == "12:18" and sdo["code"] == "SDO"
    assert sdo["issuer"] == "Stadio Holdings Limited"
    assert sdo["headline"] == "Dealings in securities by a prescribed officer & a director"
    assert sdo["url"] == "https://www.sharenet.co.za/sens/202612240037A"
    day = datetime(2026, 12, 24, 15, 0, tzinfo=timezone.utc)
    log = tmp_path / "log.jsonl"
    assert sl.capture(log, _Client(CURRENT_PAGE), day) == {"added": 3, "total": 3}
    assert sl.capture(log, _Client(CURRENT_PAGE), day) == {"added": 0, "total": 3}


def _nuxt(page_key, date, days, items, stated=None):
    """A page whose data sits in a Nuxt payload: one flat array, every value linked by index."""
    arr = []

    def add(v):
        i = len(arr)
        arr.append(None)
        if isinstance(v, dict):
            arr[i] = {k: add(x) for k, x in v.items()}
        elif isinstance(v, list):
            arr[i] = [add(x) for x in v]
        else:
            arr[i] = v
        return i

    top = add({page_key: {"date": date, "days": days, "items": items,
                          "stats": {"announcements": stated if stated is not None else len(items)}}})
    assert top == 0
    import json
    return f'<html><script type="application/json" id="__NUXT_DATA__">{json.dumps(arr)}</script></html>'


def _item(day, seq, hhmm, code, headline):
    return {"sensId": f"{day.replace('-', '')}{seq:04d}A", "datetime": f"{day} {hhmm}:00", "code": code,
            "company": f"{code} Limited", "headline": headline}


class _Pages:
    def __init__(self, pages):
        self.pages, self.asked = pages, []

    def get(self, url):
        self.asked.append(url)
        page = self.pages[url]
        if isinstance(page, int):
            import httpx
            req = httpx.Request("GET", url)
            err = httpx.HTTPStatusError("no SENS", request=req, response=httpx.Response(page, request=req))

            class R:
                text = ""

                def raise_for_status(self):
                    raise err
            return R()

        class R:
            text = page

            def raise_for_status(self):
                pass
        return R()

    def close(self):
        pass


def test_payload_holds_every_announcement_not_just_the_first_html_page():
    items = [_item("2026-12-24", n, f"{9 + n // 10:02d}:{n % 10:02d}", "SDO", f"Notice {n}") for n in range(1, 37)]
    page = _nuxt("sensPage", "2026-12-24", ["2026-12-24"], items)
    got = sl.parse_feed(page)
    assert len(got) == 36 and got[0]["id"] == "20261224-1" and got[0]["url"].endswith("/sens/202612240001A")


def test_capture_recovers_missed_days_and_refetches_the_latest_one(tmp_path):
    today = [_item("2026-12-24", 1, "09:00", "MTN", "Trading statement")]
    days = ["2026-12-24", "2026-12-23", "2026-12-22", "2026-12-21"]
    pages = {
        sl.SENS_FEED: _nuxt("sensPage", "2026-12-24", days, today),
        f"{sl.SENS_FEED}?date=2026-12-23": _nuxt("sensPage:2026-12-23", "2026-12-23", days,
                                                 [_item("2026-12-23", 2, "10:00", "AGL", "Update")]),
        f"{sl.SENS_FEED}?date=2026-12-22": _nuxt("sensPage:2026-12-22", "2026-12-22", days,
                                                 [_item("2026-12-22", 3, "11:00", "SOL", "Notice")]),
        f"{sl.SENS_FEED}?date=2026-12-21": 404,                       # a day with no SENS is skipped, not an error
    }
    log = tmp_path / "log.jsonl"
    client = _Pages(pages)
    day = datetime(2026, 12, 24, 20, 0, tzinfo=timezone.utc)
    out = sl.capture(log, client, day)
    assert out["added"] == 3 and out["backfilled"] == ["2026-12-22", "2026-12-23"]
    assert {e["date"] for e in sl.load(log)} == {"2026-12-22", "2026-12-23", "2026-12-24"}
    again = sl.capture(log, _Pages(pages), day)                       # only the latest earlier day is asked again
    assert again["added"] == 0 and again.get("backfilled") == ["2026-12-23"]


def test_a_partial_day_is_never_recorded_as_whole(tmp_path):
    items = [_item("2026-12-24", n, "09:00", "SDO", f"Notice {n}") for n in range(1, 4)]
    page = _nuxt("sensPage", "2026-12-24", ["2026-12-24"], items, stated=36)
    day = datetime(2026, 12, 24, 20, 0, tzinfo=timezone.utc)
    with pytest.raises(RuntimeError):
        sl.capture(tmp_path / "log.jsonl", _Pages({sl.SENS_FEED: page}), day)
    assert not (tmp_path / "log.jsonl").exists()


def test_an_empty_current_day_still_recovers_the_day_before(tmp_path):
    """A scheduled run that GitHub starts hours late meets the page already showing tomorrow, empty. That is a
    quiet day, not a changed layout, and the day just ended must still be read from the day picker."""
    days = ["2026-12-23", "2026-12-22"]
    pages = {
        sl.SENS_FEED: _nuxt("sensPage", "2026-12-23", days, []),
        f"{sl.SENS_FEED}?date=2026-12-22": _nuxt("sensPage:2026-12-22", "2026-12-22", days,
                                                 [_item("2026-12-22", 3, "11:00", "SOL", "Notice")]),
    }
    late = datetime(2026, 12, 22, 21, 52, tzinfo=timezone.utc)           # 23:52 SAST on a Tuesday
    log = tmp_path / "log.jsonl"
    out = sl.capture(log, _Pages(pages), late)
    assert out["added"] == 1 and out["backfilled"] == ["2026-12-22"]
    assert {e["date"] for e in sl.load(log)} == {"2026-12-22"}


def test_an_unrecognisable_page_in_trading_hours_is_still_a_failure(tmp_path):
    day = datetime(2026, 12, 22, 15, 0, tzinfo=timezone.utc)
    with pytest.raises(RuntimeError):
        sl.capture(tmp_path / "log.jsonl", _Client("<html>maintenance</html>"), day)


def test_missing_days_skips_holidays_weekends_and_the_last_two_days():
    from datetime import date
    logged = ["2026-12-10", "2026-12-11", "2026-12-14", "2026-12-15", "2026-12-17", "2026-12-18", "2026-12-21"]
    # 16 Dec is a public holiday, 12 and 13 Dec a weekend; today and yesterday are inside the recovery window
    assert sl.missing_days(logged, date(2026, 12, 23)) == []
    assert sl.missing_days(logged, date(2026, 12, 29)) == ["2026-12-22", "2026-12-23", "2026-12-24"]
    assert sl.missing_days([], date(2026, 12, 29)) == []
