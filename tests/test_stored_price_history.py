"""The backtest reads the daily NGX and NSE closes kept in the database, so older predictions get price outcomes."""
import pytest

from src.engines import historical_backtest as hb
from src.tools import african_prices as ap

STORED = {"ngx": {"DANGCEM": {"2025-10-01": 100.0, "2025-10-06": 102.0, "2025-10-11": 105.0, "2025-10-31": 120.0}}}


@pytest.fixture(autouse=True)
def _reset():
    ap.set_snapshot(None)
    hb._HISTORY_LOADED = False
    yield
    ap.set_snapshot(None)
    hb._HISTORY_LOADED = False


def test_merge_history_keeps_both_and_stored_wins():
    base = {"ngx": {"A": {"2025-01-01": 1.0, "2025-01-02": 2.0}}}
    stored = {"ngx": {"A": {"2025-01-02": 9.0}, "B": {"2025-01-03": 3.0}}, "nse": {"C": {"2026-10-13": 5.0}}}
    out = ap.merge_history(base, stored)
    assert out["ngx"]["A"] == {"2025-01-01": 1.0, "2025-01-02": 9.0}
    assert out["ngx"]["B"] == {"2025-01-03": 3.0}
    assert out["nse"]["C"] == {"2026-10-13": 5.0}
    assert base["ngx"]["A"]["2025-01-02"] == 2.0  # the input is not changed


def test_stored_history_gives_an_old_prediction_its_price_moves():
    counts = ap.use_stored_history(lambda: STORED)
    assert counts == {"ngx": 1}
    moves = ap.african_price_moves("DANGCEM.LG", "2025-10-01", recent=lambda s: {})
    assert moves["5d"] == 2.0       # 102 on the first close on or after 6 October
    assert moves["10d"] == 5.0      # 105 on 11 October
    assert moves["30d"] == 20.0     # 120 on 31 October


def test_without_stored_history_an_old_prediction_has_no_moves():
    moves = ap.african_price_moves("DANGCEM.LG", "2025-10-01", snapshot={}, recent=lambda s: {})
    assert moves == {"5d": None, "10d": None, "30d": None}


def test_a_failed_or_empty_read_changes_nothing():
    def boom():
        raise RuntimeError("database unreachable")
    assert ap.use_stored_history(boom) is None
    assert ap.use_stored_history(lambda: {}) is None
    assert ap.use_stored_history(lambda: None) is None
    assert ap._SNAPSHOT_OVERRIDE is None


def test_backtest_skips_the_read_where_the_database_is_not_configured(monkeypatch):
    from src import hosted_market as hm
    monkeypatch.setattr(hm, "_configured", lambda: False)
    called = []
    monkeypatch.setattr(hm, "_rpc_sync", lambda *a, **k: called.append(a))
    hb._stored_history()
    assert called == [] and ap._SNAPSHOT_OVERRIDE is None


def test_backtest_reads_the_history_once_when_configured(monkeypatch):
    from src import hosted_market as hm

    class Resp:
        def raise_for_status(self):
            pass

        def json(self):
            return STORED
    calls = []
    monkeypatch.setattr(hm, "_configured", lambda: True)
    monkeypatch.setattr(hm, "_rpc_sync", lambda fn, args, timeout=30: calls.append(fn) or Resp())
    hb._stored_history()
    hb._stored_history()
    assert calls == ["get_prices"]
    assert ap.load_snapshot()["ngx"]["DANGCEM"]["2025-10-31"] == 120.0


def test_price_outcomes_are_looked_up_again_for_finished_companies():
    assert hb.PRICES_VERSION >= 3
