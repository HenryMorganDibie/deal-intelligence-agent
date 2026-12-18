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
    assert out["coverage"] == {"available": 3, "expected": 11, "share": 0.273}


def test_macro_missing_values_are_not_zero():
    out = ci.macro_profile("XXX", {"series": {}, "labels": {}})
    assert out["coverage"]["available"] == 0
    assert all(row["latest"] is None and row["trend"] == "insufficient_history" for row in out["rows"])


def test_stress_scenarios_are_clamped_and_labelled_as_sensitivity():
    out = ci.stress_scenarios({"score": 98})
    assert out["scenarios"][1]["illustrative_score"] == 100
    assert "not modelled" in out["methodology"]
    assert out["scenarios"][0]["name"].startswith("Illustrative score increase")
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


def test_capital_flow_windows_are_equal_365_day_periods():
    out = ci.capital_flows("NG", [], date(2026, 12, 1))
    current = out["current_period"]
    previous = out["previous_period"]
    assert current["period_start"] == "2025-12-02"
    assert current["period_end"] == "2026-12-01"
    assert previous["period_start"] == "2024-12-02"
    assert previous["period_end"] == "2025-12-01"
    assert (date.fromisoformat(current["period_end"]) - date.fromisoformat(current["period_start"])).days == 364
    assert (date.fromisoformat(previous["period_end"]) - date.fromisoformat(previous["period_start"])).days == 364


def test_origin_metric_counts_country_once_per_deal_not_individual_investors():
    from src.engines import investor_origin
    original = investor_origin.deal_investor_countries
    # The origin helper returns distinct home countries for each deal record.
    investor_origin.deal_investor_countries = lambda deal: {"US", "GB"} if deal["id"] == "a" else set()
    try:
        out = ci.capital_flows("NG", [
            {"id": "a", "country": "NG", "countries": ["NG"], "announced": "2026-10-01"},
        ], date(2026, 12, 1))
    finally:
        investor_origin.deal_investor_countries = original
    origin = out["investor_origin"]
    assert origin["known_deal_origin_country_appearances"] == 2
    assert {row["country"]: row["deal_origin_country_appearances"] for row in origin["origins"]} == {"US": 1, "GB": 1}
    assert "one appearance per home country per deal record" in origin["counting_note"]


def test_most_specialised_sector_uses_highest_ratio_not_most_deals():
    sectors = [
        {"sector": "financial_services", "country_deals": 20, "relative_specialisation": 1.2},
        {"sector": "climate_tech", "country_deals": 3, "relative_specialisation": 2.8},
        {"sector": "healthcare", "country_deals": 5, "relative_specialisation": None},
    ]
    assert ci.most_specialised_sector(sectors)["sector"] == "climate_tech"
    assert ci.most_specialised_sector([{"sector": "unknown", "relative_specialisation": None}]) is None


def test_current_signals_sit_beside_annual_indicators_when_newer_and_unflagged():
    snapshot = {"series": {"FP.CPI.TOTL.ZG": {"NGA": {"2023": 24.5, "2024": 33.2}},
                           "PA.NUS.FCRF": {"NGA": {"2023": 700.0, "2024": 1500.0}}}, "labels": {}}
    current = {"observations": [
        {"metric_key": "inflation_cpi_latest_yoy_pct", "value": 18.0, "as_of_period": "2026-08", "frequency": "monthly", "source": "world_bank_gem_signals", "unit": "%"},
        {"metric_key": "official_exchange_rate_latest_lcu_per_usd", "value": 9999.0, "as_of_period": "2026-09", "inconsistent": True},
        {"metric_key": "policy_rate_pct", "value": 27.5, "as_of_period": "2026-07-22", "frequency": "irregular", "source": "cbn", "label": "Policy rate"},
        {"metric_key": "fx_usd_daily", "value": 1480.0, "as_of_period": "2026-11-23", "out_of_date": True}]}
    rows = {r["indicator"]: r for r in ci.macro_profile("NGA", snapshot, current_signals=current)["rows"]}
    assert rows["FP.CPI.TOTL.ZG"]["more_recent"]["value"] == 18.0 and rows["FP.CPI.TOTL.ZG"]["latest"]["year"] == 2024
    assert rows["PA.NUS.FCRF"]["more_recent"] is None                      # flagged inconsistent: never shown
    older = {"observations": [{"metric_key": "inflation_cpi_latest_yoy_pct", "value": 5.0, "as_of_period": "2024-06"}]}
    assert {r["indicator"]: r for r in ci.macro_profile("NGA", snapshot, current_signals=older)["rows"]}["FP.CPI.TOTL.ZG"]["more_recent"] is None


def test_out_of_date_figure_still_later_than_the_annual_one_is_shown_and_marked():
    snapshot = {"series": {"FP.CPI.TOTL.ZG": {"GHA": {"2024": 22.0, "2025": 10.0}}}, "labels": {}}
    current = {"observations": [{"metric_key": "inflation_cpi_latest_yoy_pct", "value": 6.0, "as_of_period": "2026-08",
                                 "frequency": "monthly", "out_of_date": True}]}
    row = {r["indicator"]: r for r in ci.macro_profile("GHA", snapshot, current_signals=current)["rows"]}["FP.CPI.TOTL.ZG"]
    assert row["more_recent"]["value"] == 6.0 and row["more_recent"]["out_of_date"] is True
    stale = {"observations": [{"metric_key": "inflation_cpi_latest_yoy_pct", "value": 6.0, "as_of_period": "2025-03", "out_of_date": True}]}
    assert {r["indicator"]: r for r in ci.macro_profile("GHA", snapshot, current_signals=stale)["rows"]}["FP.CPI.TOTL.ZG"]["more_recent"] is None


def test_imf_estimate_fills_inflation_only_where_the_africa_api_has_none():
    snapshot = {"series": {"FP.CPI.TOTL.ZG": {"SDN": {"2021": 359.1, "2022": 138.8}}}, "labels": {}}
    outlook = {"projected_from": "2026", "rows": [{"indicator": "PCPIPCH", "values": {"2025": 99.9, "2026": 41.3, "2027": 20.0}}]}
    row = {r["indicator"]: r for r in ci.macro_profile("SDN", snapshot, outlook=outlook)["rows"]}["FP.CPI.TOTL.ZG"]
    assert row["more_recent"]["value"] == 41.3 and row["more_recent"]["estimate_kind"] == "projection"   # 2027 is beyond this year
    current = {"observations": [{"metric_key": "inflation_cpi_latest_yoy_pct", "value": 30.0, "as_of_period": "2026-08"}]}
    kept = {r["indicator"]: r for r in ci.macro_profile("SDN", snapshot, current_signals=current, outlook=outlook)["rows"]}["FP.CPI.TOTL.ZG"]
    assert kept["more_recent"]["value"] == 30.0 and "estimate_kind" not in kept["more_recent"]
    past = {"projected_from": "2026", "rows": [{"indicator": "PCPIPCH", "values": {"2022": 138.8}}]}
    assert {r["indicator"]: r for r in ci.macro_profile("SDN", snapshot, outlook=past)["rows"]}["FP.CPI.TOTL.ZG"]["more_recent"] is None


def test_signals_without_an_annual_series_become_table_rows():
    current = {"observations": [
        {"metric_key": "overnight_interbank_rate_pct", "label": "Overnight interbank rate", "value": 9.2, "unit": "percent", "as_of_period": "2026-11-30", "frequency": "ad_hoc"},
        {"metric_key": "policy_rate_pct", "value": 11.0, "as_of_period": "2026-03-16"},
        {"metric_key": "fx_usd_daily", "value": 130.0, "as_of_period": "2026-11-23"},
        {"metric_key": "inflation_cpi_latest_yoy_pct", "value": 4.0, "as_of_period": "2026-08"}]}
    rows = ci.current_signal_rows(current, {"rate": 10.5, "date": "2026-10-01", "date_kind": "decision", "source": "Central bank"})
    assert [r["label"] for r in rows] == ["Policy rate", "Overnight interbank rate"]
    assert rows[0]["value"] == 10.5 and rows[0]["source"] == "Central bank" and rows[1]["unit"] == "%"


def test_unused_provider_fields_are_reported_for_audit():
    from src.data.africa_countries import BY_ISO2
    from src.engines import country_risk
    c = BY_ISO2["NG"]
    payload = {"data": {"generated_at": "x", "extra": 1, "observations": [
        {"metric_key": "policy_rate_pct", "value": 27.5, "frequency": "ad_hoc"},
        {"metric_key": "inflation_cpi_latest_yoy_pct", "value": 20.0, "frequency": "annual", "as_of_period": "2025"},
        {"metric_key": "brent_usd", "name": "Brent", "value": 80.0, "frequency": "daily"}],
        "fx_rates": [{"quote_currency": "NGN", "rate": 1500.0}, {"quote_currency": "GHS", "rate": 15.0}]}}
    out = country_risk.unused_payload_fields(c, payload)
    assert [o["metric_key"] for o in out["skipped_observations"]] == ["inflation_cpi_latest_yoy_pct", "brent_usd"]
    assert out["skipped_observations"][0]["why"] == "annual observation"
    assert out["other_fx_quote_currencies"] == ["GHS"] and out["other_fields"] == ["extra"]
    assert country_risk.unused_payload_fields(c, {"data": {"observations": [{"metric_key": "policy_rate_pct", "value": 1}]}}) == \
        {"skipped_observations": [], "other_fx_quote_currencies": [], "other_fields": []}


def test_aid_indicators_read_rising_or_falling_and_missing_stays_missing():
    snapshot = {"series": {"DT.ODA.ODAT.GN.ZS": {"GHA": {"2021": 2.0, "2022": 2.6}},
                           "DT.TDS.DECT.EX.ZS": {"GHA": {"2021": 12.0, "2022": 9.0}}}, "labels": {}}
    rows = {r["indicator"]: r for r in ci.macro_profile("GHA", snapshot)["rows"]}
    assert rows["DT.ODA.ODAT.GN.ZS"]["trend"] == "rising"  # neither good nor bad on its own
    assert rows["DT.TDS.DECT.EX.ZS"]["trend"] == "improving"  # lower debt service is better
    revenue = rows["GC.REV.XGRT.GD.ZS"]
    assert revenue["latest"] is None and revenue["trend"] == "insufficient_history"  # missing is not zero
