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
