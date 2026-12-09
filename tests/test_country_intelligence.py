from datetime import date

from src.engines import country_intelligence as ci


def test_macro_profile_preserves_observation_years_and_direction():
    snapshot = {"retrieved": "2026-12-01", "labels": {},
                "series": {
                    "FP.CPI.TOTL.ZG": {"NGA": {"2023": 24.7, "2024": 30.0, "2025": 20.0}},
                    "NY.GDP.MKTP.KD.ZG": {"NGA": {"2024": 3.2, "2025": 3.8}},
                    "PA.NUS.FCRF": {"NGA": {"2023": 500, "2024": 1000}},
                }}
    out = ci.macro_profile("NGA", snapshot)
    inflation = next(r for r in out["rows"] if r["indicator"] == "FP.CPI.TOTL.ZG")
    growth = next(r for r in out["rows"] if r["indicator"] == "NY.GDP.MKTP.KD.ZG")
    fx = next(r for r in out["rows"] if r["indicator"] == "PA.NUS.FCRF")
    assert inflation["trend"] == "improving"
    assert growth["trend"] == "improving"
    assert fx["trend"] == "deteriorating"
    assert inflation["latest"] == {"year": 2025, "value": 20.0}
    assert out["coverage"] == {"available": 3, "expected": 7, "share": 0.429}


def test_macro_missing_values_are_not_zero():
    out = ci.macro_profile("XXX", {"series": {}, "labels": {}})
    assert out["coverage"]["available"] == 0
    assert all(row["latest"] is None and row["trend"] == "insufficient_history" for row in out["rows"])


def test_stress_scenarios_are_clamped_and_labelled_as_sensitivity():
    out = ci.stress_scenarios({"score": 98})
    assert out["scenarios"][1]["illustrative_score"] == 100
    assert "not modelled" in out["methodology"]
    assert ci.stress_scenarios({})["available"] is False


def test_data_coverage_exposes_missing_indicators():
    macro = ci.macro_profile("NGA", {"series": {"NY.GDP.MKTP.KD.ZG": {"NGA": {"2025": 3.1}}}})
    out = ci.data_coverage("NGA", macro, {"partial": True, "missing_components": ["external"]})
    assert out["macro_indicators_available"] == 1
    assert "Consumer price inflation" in out["missing_macro_indicators"]
    assert out["risk_missing_components"] == ["external"]


def test_capital_flow_summary_does_not_treat_missing_amount_as_zero():
    # Investor origin lookup is intentionally monkeypatched: this test exercises aggregation semantics.
    from src.engines import investor_origin
    original = investor_origin.deal_investor_countries
    investor_origin.deal_investor_countries = lambda deal: {"NG"} if deal["id"] == "a" else set()
    try:
        deals = [
            {"id": "a", "country": "NG", "countries": ["NG"], "announced": "2026-10-01",
             "amount_usd": 100, "sector": "fintech", "deal_type": "equity_funding"},
            {"id": "b", "country": "NG", "countries": ["NG"], "announced": "2025-09-01",
             "amount_usd": None, "sector": "energy", "deal_type": "debt"},
            {"id": "c", "country": "KE", "countries": ["KE"], "announced": "2026-10-01",
             "amount_usd": 500},
        ]
        out = ci.capital_flows("NG", deals, date(2026, 12, 1))
    finally:
        investor_origin.deal_investor_countries = original
    assert out["current_period"]["deal_records"] == 1
    assert out["current_period"]["disclosed_amount_usd"] == 100
    assert out["investor_origin"]["deals_with_unknown_origin"] == 0


def test_fx_trend_does_not_compare_across_currency_redenomination():
    snapshot = {"series": {"PA.NUS.FCRF": {"ZWE": {"2022": 3500, "2023": 30}}}}
    out = ci.macro_profile("ZWE", snapshot)
    fx = next(row for row in out["rows"] if row["indicator"] == "PA.NUS.FCRF")
    assert fx["redenominated_in"] == 2023
    assert fx["previous"] is None
    assert fx["trend"] == "insufficient_history"
