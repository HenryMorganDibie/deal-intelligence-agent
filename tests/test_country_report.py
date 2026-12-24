"""The full country report: screening, sections, honesty about gaps, and the PDF and CSV outputs."""
import datetime
import json
import re
from pathlib import Path

import pytest

from src.data import africa_countries as ac
from src.engines import country_dashboard as cdb
from src.engines import country_intelligence as ci
from src.engines import country_report as rep
from src.engines import country_risk as cr
from src.engines import report_pdf

FIXTURE = Path(__file__).parent / "fixtures" / "ng_deals_sample.json"
TODAY = datetime.date(2026, 12, 23)


@pytest.fixture(scope="module")
def deals():
    return json.loads(FIXTURE.read_text())


@pytest.fixture(scope="module")
def built(deals):
    c = ac.get("NG")
    risk = cr.assess(c, fx=lambda _: None)
    sig = cr.current_macro_signals(c)
    intel = ci.build(c.iso2, c.iso3, deals, [], risk, sig, {"outlook": cdb.imf_outlook(c.iso3, TODAY)})
    return c, risk, intel, sig, rep.build(c, intel, risk, deals, sig, TODAY)


def _text(report) -> str:
    return json.dumps(report["blocks"], ensure_ascii=False)


def test_screening_excludes_non_transactions_with_a_reason(deals):
    s = rep.screen_deals(deals)
    reasons = {e["deal"]["target"]: e["reason"] for e in s["excluded"]}
    assert "Archives" in reasons and "archive" in reasons["Archives"]
    assert "Police Retirees" in reasons and "pension" in reasons["Police Retirees"]
    assert "Paramus" in reasons
    assert "court judgement" in reasons["Keystone Bank"] and "advice to borrowers" in reasons["Lagos SMEs Urged"]
    assert all(r for r in reasons.values())


def test_counted_records_need_no_flag_and_two_sources(deals):
    s = rep.screen_deals(deals)
    assert [k["deal"]["target"] for k in s["counted"]] == ["Jaiz Bank"]
    flagged = {k["deal"]["target"]: k["checks"] for k in s["flagged"]}
    assert "Keystone Bank" not in flagged and "Lagos SMEs Urged" not in flagged      # the ingest rules now exclude both outright
    assert any("single source" in c for c in flagged["First Floating LNG Project"])
    assert "Palm" not in flagged and all(k["deal"]["target"] != "Palm" for k in s["counted"])   # one source, so not counted


def test_report_has_the_sections_and_the_risk_disclaimer(built):
    _, _, _, _, r = built
    heads = [b["x"] for b in r["blocks"] if b["t"] == "h" and b["l"] == 1]
    assert heads == ["Summary", "Sources and coverage", "Country data", "Limitations"]
    text = _text(r)
    for part in ("Macroeconomic conditions", "External debt and government debt", "Goods trade as declared", "Risk score and sensitivities",
                 "Private capital", "Records excluded by rule", "Latest readings"):
        assert part in text
    assert "not a sector risk indicator" in text and "not a credit rating" in text
    assert "not read one by one by a person" in text            # the screening is labelled as mechanical


def test_summary_figures_come_from_the_sources(built):
    _, risk, intel, _, r = built
    summary = " ".join(r["blocks"][1]["items"])
    assert f"{risk['score']} out of 100" in summary
    dsv = next(a for a in intel["sovereign_debt"]["annual"] if a["code"] == "DT.TDS.DPPG.CD")
    assert f"${dsv['latest']['value'] / 1e9:.1f}bn in {dsv['latest']['period']}" in summary
    base = next(h for h in dsv["history"] if int(h["period"]) == int(dsv["latest"]["period"]) - 5)
    assert f"${base['value'] / 1e9:.1f}bn in {base['period']}" in summary           # compared with exactly five years earlier


def test_missing_data_is_stated_not_estimated():
    c = ac.get("SS")                                           # South Sudan: sparse sources
    risk = cr.assess(c, fx=lambda _: None)
    intel = {"macro": {}, "trade": {"status": "not_available", "reason": "Trade data for this country has not been loaded yet."},
             "sovereign_debt": {"status": "not_available"}, "scenarios": {}, "coverage": {"missing_macro_indicators": ["inflation"]}, "sources": []}
    r = rep.build(c, intel, risk, [], {}, TODAY)
    text = _text(r)
    assert "has not been loaded yet" in text and "not available for this country" in text
    assert "No recent figure from the sources for: Inflation" in text
    assert "Trade data is not loaded" in text and "No quarterly creditor" in text


def test_no_dashes_in_generated_text(built):
    _, _, _, _, r = built
    own = [b for b in r["blocks"] if b["t"] in ("h", "ul")] + [b for b in r["blocks"] if b["t"] == "p"]
    assert not re.search("[\u2013\u2014]", json.dumps(own, ensure_ascii=False))


def test_csv_tables_carry_the_numbers(built):
    _, _, _, _, r = built
    assert {"macro", "debt_service", "trade_partners", "deals_screened", "deals_excluded"} <= set(r["tables"])
    data = report_pdf.csv_bytes(r["tables"]["deals_excluded"]).decode()
    assert data.splitlines()[0] == "id,announced,headline,reason" and "Vote buying Archives" in data


def test_markup_escapes_everything_except_bold():
    assert report_pdf.markup("<b>x</b> <script>&") == "<b>x</b> &lt;script&gt;&amp;"
    assert "N7bn" in report_pdf.markup("\u20a67bn")                          # the naira sign has no glyph in the built-in fonts


def test_pdf_renders(built):
    pytest.importorskip("reportlab")
    _, _, _, _, r = built
    data = report_pdf.render(r)
    assert data.startswith(b"%PDF") and len(data) > 5000


def test_hosted_builder_assembles_and_caches(monkeypatch, deals):
    import asyncio

    from src import hosted_market as hm

    async def parts(codes):
        return ({}, [], [], [], [])

    async def dashboard(c, ds, p):
        return {"outlook": cdb.imf_outlook(c.iso3, TODAY)}

    monkeypatch.setattr(hm, "deals", lambda: deals)
    monkeypatch.setattr(hm, "events", lambda: [])
    monkeypatch.setattr(hm, "_country_parts", parts)
    monkeypatch.setattr(hm, "_country_dashboard", dashboard)
    hm._FULL_REPORTS.clear()
    c = ac.get("NG")
    first = asyncio.run(hm._full_country_report(c))
    assert first["screening"]["excluded"] >= 3 and first["title"].startswith("Nigeria")
    monkeypatch.setattr(hm, "deals", lambda: (_ for _ in ()).throw(AssertionError("not cached")))
    assert asyncio.run(hm._full_country_report(c)) is first            # the second request, within ten minutes, reuses it
    hm._FULL_REPORTS.clear()
