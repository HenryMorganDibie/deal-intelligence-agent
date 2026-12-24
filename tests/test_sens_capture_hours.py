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
