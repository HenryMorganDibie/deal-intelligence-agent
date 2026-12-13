"""Market snapshot responses are kept between reads, so the database is not asked again for data that changes once a
day (or once an hour), and a snapshot write makes the next read see the new rows."""
import httpx
import pytest

from src import hosted_market as hm
from src import visible_cdn


def _response(rows, status=200):
    return httpx.Response(status, json=rows, request=httpx.Request("POST", "https://supabase.test"))


@pytest.fixture
def db(monkeypatch):
    calls = []
    answers = {"rows": [{"scope": "ng", "snapshot_date": "2026-12-11"}], "status": 200}

    def fake_rpc(fn, args, timeout=30):
        calls.append((fn, args["p_kind"]))
        return _response(answers["rows"], answers["status"])
    monkeypatch.setattr(hm, "_rpc_sync", fake_rpc)
    monkeypatch.setattr(visible_cdn, "available", lambda: False)
    monkeypatch.setattr(hm, "_SNAPSHOT_DIR", "")
    hm._snapshot_raw.clear()
    return calls, answers


def test_a_second_read_within_the_time_to_live_does_not_touch_the_database(db):
    calls, _ = db
    first = hm._snapshot_rows("quotes")
    second = hm._snapshot_rows("quotes")
    assert first.json() == second.json() == [{"scope": "ng", "snapshot_date": "2026-12-11"}]
    assert calls == [("list_market_snapshots", "quotes")]


def test_each_kind_is_kept_separately(db):
    calls, _ = db
    hm._snapshot_rows("quotes")
    hm._snapshot_rows("fx")
    hm._snapshot_rows("quotes")
    assert calls == [("list_market_snapshots", "quotes"), ("list_market_snapshots", "fx")]


def test_a_copy_older_than_its_time_to_live_is_read_again(db, monkeypatch):
    calls, _ = db
    clock = {"now": 1_000_000.0}
    monkeypatch.setattr(hm.time, "time", lambda: clock["now"])
    hm._snapshot_rows("intraday")
    clock["now"] += hm._SNAPSHOT_TTL["intraday"] - 1
    hm._snapshot_rows("intraday")
    assert len(calls) == 1
    clock["now"] += 2
    hm._snapshot_rows("intraday")
    assert len(calls) == 2


def test_daily_kinds_are_kept_longer_than_intraday():
    assert hm._SNAPSHOT_TTL["quotes"] > hm._SNAPSHOT_TTL["intraday"]


def test_a_failed_read_is_not_kept(db):
    calls, answers = db
    answers["status"], answers["rows"] = 500, {"message": "down"}
    assert hm._snapshot_rows("quotes").status_code == 500
    answers["status"], answers["rows"] = 200, [{"scope": "ng"}]
    assert hm._snapshot_rows("quotes").json() == [{"scope": "ng"}]
    assert len(calls) == 2


def test_forgetting_makes_the_next_read_see_new_rows(db):
    calls, answers = db
    hm._snapshot_rows("quotes")
    answers["rows"] = [{"scope": "ng", "snapshot_date": "2026-12-14"}]
    assert hm._snapshot_rows("quotes").json()[0]["snapshot_date"] == "2026-12-11"
    hm._snapshot_forget()
    assert hm._snapshot_rows("quotes").json()[0]["snapshot_date"] == "2026-12-14"
    assert len(calls) == 2


def test_a_copy_on_disk_survives_a_restart(db, tmp_path, monkeypatch):
    calls, _ = db
    monkeypatch.setattr(hm, "_SNAPSHOT_DIR", str(tmp_path))
    hm._snapshot_rows("instruments")
    assert (tmp_path / "snapshot_instruments.json").exists()
    hm._snapshot_raw.clear()                                  # a new process: nothing in memory
    assert hm._snapshot_rows("instruments").json() == [{"scope": "ng", "snapshot_date": "2026-12-11"}]
    assert len(calls) == 1
    hm._snapshot_forget()
    assert not list(tmp_path.glob("snapshot_*.json"))


def test_without_a_cache_directory_nothing_is_written_to_disk(db, tmp_path):
    hm._snapshot_rows("quotes")
    assert not list(tmp_path.rglob("snapshot_*.json"))
