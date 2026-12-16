from src.engines import showcase


def _run(company, created, signals, alpha):
    return {"company": company, "created_at": created, "signal_count": signals, "top_alpha": alpha,
            "severity": "critical" if (alpha or 0) > 85 else "low", "signals": []}


def test_old_strong_run_does_not_outrank_the_latest_day():
    runs = [
        _run("Intel", "2026-11-09T16:55:00+00:00", 3, 70.0),
        _run("Equity Group", "2026-11-09T16:56:00+00:00", 0, None),
        _run("Boeing", "2026-11-06T13:00:00+00:00", 5, 90.0),
    ]
    fresh = showcase.freshest(runs)
    assert [r["company"] for r in fresh] == ["Intel", "Equity Group"]
    assert showcase.pick(fresh)["company"] == "Intel"


def test_falls_back_to_all_runs_when_the_latest_day_has_no_findings():
    runs = [
        _run("Equity Group", "2026-11-09T16:56:00+00:00", 0, None),
        _run("Boeing", "2026-11-07T13:00:00+00:00", 5, 90.0),
    ]
    assert showcase.pick(showcase.freshest(runs))["company"] == "Boeing"


def test_unparseable_dates_leave_the_list_unchanged():
    runs = [{"company": "X", "created_at": None, "signal_count": 1}]
    assert showcase.freshest(runs) == runs


def test_companies_taken_off_the_list_stop_appearing():
    runs = [{"company": "Intel"}, {"company": "MTN Nigeria"}, {"company": "Jumia"}]
    assert [r["company"] for r in showcase.current_only(runs)] == ["MTN Nigeria", "Jumia"]


def test_a_brief_whose_signal_is_doubted_is_not_showcased_over_a_clean_one():
    from src.engines import showcase
    doubted = {"company": "Equity Group", "signal_count": 1, "severity": "high", "top_alpha": 77.4,
               "created_at": "2026-12-15T02:57:00+00:00",
               "review_reasons": ["M And A Activity: attribution doubt: the evidence is about HRTG and EIG"]}
    clean = {"company": "Naspers", "signal_count": 1, "severity": "low", "top_alpha": 74.2,
             "created_at": "2026-12-15T02:56:00+00:00", "review_reasons": []}
    assert showcase.pick([doubted, clean])["company"] == "Naspers"
    # With nothing clean to show, the doubted brief is still better than none.
    assert showcase.pick([doubted])["company"] == "Equity Group"
