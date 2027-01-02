"""The evaluation report gains a UK view only once UK companies have been replayed."""
from src.engines import evaluation_report as er


def _pred(market, confirmed, st="m_and_a_activity", alpha=0.5):
    return {"company": f"{market}-co", "ticker": "X", "market": market, "signal_type": st, "severity": "high",
            "as_of": "2026-02-15", "direction": "positive", "alpha": alpha, "event_confirmed": confirmed,
            "confirmed_by_official_filing": confirmed, "abnormal_return_10d_pct": 1.0, "price_change_10d_pct": 1.0,
            "direction_correct": True}


def _result(with_uk):
    preds = [_pred("us", True), _pred("us", False), _pred("africa", True)] + ([_pred("uk", True), _pred("uk", False)] if with_uk else [])
    mk = ("all", "us", "africa") + (("uk",) if with_uk else ())
    empty = {"predictions": 0, "labelled": 0, "precision": None, "events": 0, "recall": None, "base_rate": None,
             "lift": None, "hit_rate": None, "directional_n": 0}
    by = {"us": {"us": 2, "africa": 1}, "uk": {"us": 2, "africa": 1, "uk": 2}}["uk" if with_uk else "us"]
    return {"start": "2025-01-15", "end": "2026-06-15", "as_of_dates": 18, "predictions": preds,
            "metrics": {"m_and_a_activity": {m: dict(empty) for m in mk}},
            "companies_by_market": by, "company_months": {k: 18 * v for k, v in by.items()}, "universe_size": 10,
            "alpha_validation": {}}


def test_without_uk_the_report_has_no_uk_view():
    rep = er.build(_result(False))
    assert "uk" not in rep["design"]["companies"]
    assert set(rep["by_type"]["m_and_a_activity"]) == {"price_only", "all", "us", "africa"}
    assert set(rep["pooled_confirmable"]) == {"all", "us", "africa"}


def test_with_uk_the_report_adds_a_uk_view_and_counts_its_companies():
    rep = er.build(_result(True))
    assert rep["design"]["companies"] == {"us": 2, "africa": 1, "uk": 2}
    assert rep["design"]["company_months"]["uk"] == 36
    assert "uk" in rep["by_type"]["m_and_a_activity"] and "uk" in rep["pooled_confirmable"]
    assert rep["pooled_confirmable"]["uk"]["predictions"] == 2
    assert rep["pooled_confirmable"]["all"]["predictions"] == 5        # all markets include the UK
