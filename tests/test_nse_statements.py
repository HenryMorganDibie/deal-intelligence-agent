"""Full statements from Nairobi results announcements (real filings, as extracted text), several years of history
from several filings, the last twelve months, and the debt and lease schedules they feed."""
import json
from datetime import date
from pathlib import Path

import pytest

from src.engines import debt_schedule as ds
from src.engines import financial_model as fm
from src.engines import financials as fin

FIX = Path(__file__).parent / "fixtures" / "nse_results"
DOCS = json.loads((FIX / "index.json").read_text())["documents"]


def parsed(name: str) -> dict:
    """The filing read as statement_from_bytes reads it: layout rows first, then the plain text."""
    rows = fin.layout_rows((FIX / f"{name}.layout.txt").read_text())
    return fin.parse_statement_text(rows + "\n" + (FIX / f"{name}.plain.txt").read_text())


def history_for(company: str) -> dict:
    """statement_history over the company's fixture filings, newest first, each read from its extracted text."""
    names = sorted((k for k in DOCS if k.startswith(company)), key=lambda k: DOCS[k]["filed"], reverse=True)
    docs = [{"title": DOCS[k]["title"], "url": DOCS[k]["url"], "filed": DOCS[k]["filed"],
             "audited": not any(w in DOCS[k]["title"].lower() for w in ("six months", "half-year", "half year"))}
            for k in names]
    by_url = {DOCS[k]["url"]: k for k in names}

    def fake(url, fetch=None, **_):
        st = parsed(by_url[url])
        st["checks"] = fin.verify(st["items"])
        return st
    orig = fin.statement_from_pdf
    fin.statement_from_pdf = fake
    try:
        return fin.statement_history(docs, default_mult=1e6)
    finally:
        fin.statement_from_pdf = orig


# ── The parser on real filings ────────────────────────────────────────────────

def test_eabl_full_year_statements_with_working_capital_and_debt_split():
    r = parsed("East_African_Breweries_0")
    it = r["items"]
    assert r["multiplier"] == 1e6 and r["period"]["end"] == "2024-06-30"
    assert (it["revenue"]["current"], it["revenue"]["prior"]) == (124131.0, 109649.0)
    assert it["profit_after_tax"]["current"] == 10870.0
    assert it["inventory"]["current"] == 12630.0 and it["receivables"]["current"] == 12650.0
    assert it["payables"]["current"] == 28354.0 and it["ppe"]["current"] == 75935.0
    # Borrowings in both sections: the split is kept, and the parts add up to the total.
    assert it["debt_current"]["current"] == 5636.0 and it["debt_noncurrent"]["current"] == 43290.0
    assert it["total_debt"]["current"] == 48926.0
    assert all(c["passed"] for c in fin.verify(it))


def test_safaricom_units_leases_and_letter_spaced_figures():
    r = parsed("Safaricom_0")
    it = r["items"]
    assert r["multiplier"] == 1e6 and fin.currency_from_unit(r["unit"]) == "KES"   # "(KShs Mn)", not rand
    assert it["revenue"]["current"] == 427559.1 and it["lease_liabilities"]["current"] == 8824.8
    prior_year = parsed("Safaricom_1")["items"]
    assert prior_year["revenue"]["prior"] == 349447.2                    # printed "349,4 47.2"
    assert prior_year["depreciation"]["current"] == -68100.8             # printed "(68, 100.8)"
    assert prior_year["operating_profit"]["current"] == 104050.1         # printed "10 4,050.1", not a note reference


def test_bat_kerned_figures_pass_the_tax_identity():
    it = parsed("BAT_Kenya_0")["items"]
    assert it["profit_before_tax"]["current"] == 7671.0 and it["operating_profit"]["current"] == 7475.0
    assert all(c["passed"] for c in fin.verify(it))


@pytest.mark.parametrize("line,expected", [
    ("Total revenue 388,688.9 349,4 47.2", "Total revenue 388,688.9 349,447.2"),
    ("Profit 7, 6 7 1 6,484", "Profit 7,671 6,484"),
    ("Net cash 6 ,6 4 2 7,828", "Net cash 6,642 7,828"),
    ("Kshs 'M Kshs 'M Borrowings 5,636 8,880", "Borrowings 5,636 8,880"),
    ("Revenue 1,234.5 2,345.6", "Revenue 1,234.5 2,345.6"),
])
def test_unspacing(line, expected):
    assert fin._unspace(line) == expected


def test_layout_rows_split_side_by_side_statements():
    text = "   Revenue      124,131    109,649        Borrowings      43,290     51,017\n" \
           "   Condensed statement of changes in equity      Trade and other receivables     12,650    12,250"
    rows = fin.layout_rows(text).splitlines()
    assert rows == ["Revenue 124,131 109,649", "Borrowings 43,290 51,017",
                    "Condensed statement of changes in equity", "Trade and other receivables 12,650 12,250"]


def test_note_references_still_drop_and_split_groups_join_only_in_proportion():
    assert fin._line_numbers(" 5 4,306,704 4,000,000") == [4306704.0, 4000000.0]
    assert fin._line_numbers(" 10 4,050.1 80,344.8 157,347.5") == [104050.1, 80344.8, 157347.5]


# ── History, interim and the last twelve months ──────────────────────────────

def test_safaricom_history_three_years_newest_filing_first():
    h = history_for("Safaricom")
    a = h["annual"]
    assert list(a) == ["2026-03-31", "2025-03-31", "2024-03-31"]
    assert a["2026-03-31"]["revenue"] == pytest.approx(427559.1e6)
    assert a["2025-03-31"]["revenue"] == pytest.approx(388688.9e6)      # from the FY26 filing's comparative
    assert a["2024-03-31"]["revenue"] == pytest.approx(349447.2e6)
    assert a["2024-03-31"]["operating_profit"] == pytest.approx(80344.8e6)
    assert h["interim"]["period"] == {"months": 6, "end": "2026-09-30", "label": "SIX MONTHS ENDED 30 SEPTEMBER 2026"}


def test_ltm_adds_the_interim_and_removes_last_years_interim():
    h = history_for("Safaricom")
    L = ds.ltm(h["annual"], h["interim"])
    fy, cur, pri = h["annual"]["2026-03-31"]["revenue"], h["interim"]["current"]["revenue"], h["interim"]["prior"]["revenue"]
    assert L["period_end"] == "2026-09-30" and L["items"]["revenue"] == pytest.approx(fy + cur - pri)
    assert ds.ltm(h["annual"], {**h["interim"], "period": {"months": 6, "end": "2026-03-31"}}) is None   # not after the year


def test_a_prior_year_figure_twenty_times_off_is_left_out():
    cur, pri = {"revenue": 400.0, "depreciation": -70.0}, {"revenue": 350.0, "depreciation": -0.1}
    kept = {k: v for k, v in pri.items() if not (k in fin._STABLE_LINES and cur.get(k) and v and not 1 / 20 <= abs(v / cur[k]) <= 20)}
    assert kept == {"revenue": 350.0}


def test_seeded_nairobi_model_uses_history_ltm_debt_split_and_leases():
    h = history_for("East_African_Breweries")
    profile = {"name": "EABL", "country": "KE", "identity": {"sector": "Beverages"},
               "market": {"price": 150.0, "shares_outstanding": 790_774_356},
               "financials": {"source": "NSE Kenya filings", "currency": "KES", "annual": h["annual"], "interim": h["interim"],
                              "period": {"end": max(h["annual"]), "months": 12}}}
    coe = {"country": "KE", "risk_free_usd": 0.042, "mature_equity_premium": 0.046, "country_premium": 0.06,
           "local_inflation": 0.05, "us_inflation": 0.025}
    s = fm.seed_from_profile(profile, coe, [], today=date(2026, 12, 1))
    raw = s["inputs"]
    assert [x["year"] for x in raw["historicals"]] == [2022, 2023, 2024]
    tr = raw["debt_schedule"]["tranches"]
    assert tr[0]["amount"] == pytest.approx(5636e6) and tr[0]["maturity_years"] == 1
    assert tr[1]["amount"] == pytest.approx(43290e6) and "Placeholder" in tr[1]["basis"]
    assert raw["ltm"]["period_end"] == "2024-12-31"
    out = fm.build(raw)
    assert out["debt_schedule"]["repayment"][0] == pytest.approx(5636e6 + 43290e6 / 4)
    assert out["relative"]["metric_basis"] == "last twelve months to 2024-12-31"
    assert next(c for c in out["checks"] if c["name"] == "Debt tranches add up to base-year debt")["passed"]
    assert out["bridge"]["per_share"] and not [c for c in out["checks"] if not c["passed"] and c["severity"] == "error"]


def test_no_cost_of_sales_line_means_a_full_gross_margin_and_days_on_revenue():
    h = history_for("Safaricom")
    profile = {"name": "Safaricom", "country": "KE", "identity": {"sector": "Telecom"},
               "market": {"price": 30.0, "shares_outstanding": 40_065_428_000},
               "financials": {"source": "NSE Kenya filings", "currency": "KES", "annual": h["annual"], "interim": h["interim"],
                              "period": {"end": max(h["annual"]), "months": 12}}}
    s = fm.seed_from_profile(profile, None, [], today=date(2026, 12, 1))
    raw = s["inputs"]
    assert raw["drivers"]["gross_margin"][0] == 1.0 and "gross_margin" not in s["placeholders"]
    assert raw["leases"]["balance"] == pytest.approx(8824.8e6)
    out = fm.build(raw)
    y1 = out["projection"]["years"][0]
    assert 0.4 < y1["ebitda_margin"] < 0.6                               # Safaricom reports EBITDA near half of revenue
    assert y1["payables"] > 0.5 * raw["historicals"][-1]["payables"]     # payables measured on revenue, not lost
    assert out["bridge"]["leases"] == pytest.approx(8824.8e6)


# ── Debt and lease schedules ──────────────────────────────────────────────────

def test_tranches_set_repayments_and_a_balance_weighted_rate():
    sched = ds.debt_schedule(ds.tranches([
        {"name": "Bond", "amount": 200, "rate": 0.14, "maturity_years": 3, "amortisation": "bullet"},
        {"name": "Loan", "amount": 100, "rate": 0.18, "maturity_years": 4, "amortisation": "straight"}]), 5)
    assert sched["repayment"] == pytest.approx([25, 25, 225, 25, 0])
    assert sched["rate"][0] == pytest.approx((200 * 0.14 + 100 * 0.18) / 300)
    assert sched["rate"][3] == pytest.approx(0.18)
    assert sched["beyond_horizon"] == pytest.approx(0)


def test_engine_interest_matches_the_tranches_exactly():
    raw = {"years": 5, "historicals": [{"year": 2025, "revenue": 1000, "cogs": 600, "opex": 200, "da": 30, "cash": 100,
                                        "ppe": 400, "debt": 300, "equity": 200}],
           "drivers": {"revenue_growth": 0.1, "gross_margin": 0.4, "opex_pct": 0.2, "da_pct": 0.03, "capex_pct": 0.03,
                       "tax_rate": 0.3, "interest_rate_debt": 0.5},
           "capital": {"risk_free": 0.04, "erp": 0.05, "marginal_tax": 0.3}, "terminal": {"growth": 0.03},
           "bridge": {"shares_basic": 100},
           "debt_schedule": {"tranches": [{"name": "Bond", "amount": 200, "rate": 0.14, "maturity_years": 3},
                                          {"name": "Loan", "amount": 100, "rate": 0.18, "maturity_years": 4, "amortisation": "straight"}]},
           "leases": {"balance": 50, "rate": 0.1, "years": 5}}
    out = fm.build(raw)
    years = out["projection"]["years"]
    assert years[0]["interest_expense"] == pytest.approx(200 * 0.14 + 100 * 0.18)       # not the 50% driver
    assert years[1]["interest_expense"] == pytest.approx(200 * 0.14 + 75 * 0.18)
    assert years[2]["debt"] == pytest.approx(25)
    assert out["bridge"]["leases"] == 50 and out["leases"]["rows"][0]["interest"] == pytest.approx(5)


def test_bad_tranches_are_ignored():
    assert ds.tranches([{"amount": -5, "rate": 0.1, "maturity_years": 2}, {"amount": 5, "rate": 2, "maturity_years": 2},
                        {"amount": 5, "rate": 0.1, "maturity_years": 0}, "x"]) == []


def test_working_capital_movements_in_a_cash_flow_statement_are_not_read_as_balances():
    from src.engines import financials as f
    text = "\n".join([
        "Revenue 1,000,000 900,000",
        "Basic and diluted earnings per share (EPS) 2.39 1.74",
        "Changes in:",
        "Inventories 32.2.1 (88,406) (275,135)",
        "Trade and other receivables 32.2.2 (109,043) (46,762)",
        "Trade and other payables 32.2.3 (57,585) 372,322",
        "Income tax paid (159,584) (174,458)",
        "Net cash generated from operating activities 1,710,762 821,184",
    ])
    items = f.parse_statement_text(text)["items"]
    assert "receivables" not in items and "inventory" not in items and "payables" not in items
    assert items["eps"]["current"] == 2.39


def test_balance_lines_that_break_the_accounting_identity_are_dropped():
    from src.engines import financials as f
    items = {"total_assets": {"current": 5000.0, "prior": 3200.0}, "total_liabilities": {"current": 2400.0, "prior": 4200.0},
             "total_equity": {"current": -89.0, "prior": -137.0}, "ppe": {"current": -320.0, "prior": -65.0},
             "revenue": {"current": 100.0, "prior": 90.0}}
    removed = f.drop_inconsistent_balance(items)
    assert set(removed) >= {"ppe", "total_assets", "total_liabilities", "total_equity"} and "revenue" in items
    good = {"total_assets": {"current": 500.0, "prior": 450.0}, "total_liabilities": {"current": 300.0, "prior": 280.0},
            "total_equity": {"current": 200.0, "prior": 170.0}}
    assert f.drop_inconsistent_balance(good) == [] and len(good) == 3


def test_a_year_left_unscaled_is_rescaled_to_its_neighbours():
    from src.engines import financials as f
    annual = {"2025-12-31": {"revenue": 4_306_704e6, "eps": 59.86}, "2024-12-31": {"revenue": 3_580_550e6},
              "2022-12-31": {"revenue": 1_618_323.0, "total_assets": 301_373.0, "eps": 10.0}}
    f._reconcile_scale(annual)
    assert annual["2022-12-31"]["revenue"] == pytest.approx(1_618_323e6) and annual["2022-12-31"]["eps"] == 10.0
    assert annual["2022-12-31"]["total_assets"] == pytest.approx(301_373e6) and "_rescaled" not in annual["2024-12-31"]
    odd = {"2025": {"revenue": 100.0}, "2024": {"revenue": 3.0}}
    f._reconcile_scale(odd)
    assert odd["2024"]["revenue"] == 3.0                                    # no power of a thousand fits: untouched


def test_the_exchange_comes_from_the_profile_or_the_filing_host():
    from src import hosted_market as hm
    assert hm.statement_exchange({"exchange": "Nairobi Securities Exchange (NSE)"}) == "nse"
    assert hm.statement_exchange({"exchange": "Nigerian Exchange (NGX)"}) == "ngx"
    assert hm.statement_exchange({"filings": [{"url": "https://doclib.ngxgroup.com/x.pdf"}]}) == "ngx"
    assert hm.statement_exchange({"exchange": "Johannesburg Stock Exchange"}) is None


def test_ocr_boxes_become_rows_left_to_right():
    from src.engines import financials as f
    def box(x, y, text):
        return [[[x, y], [x + 80, y], [x + 80, y + 14], [x, y + 14]], text, 0.99]
    boxes = [box(480, 101, "3,917,363"), box(80, 100, "Property, plant and equipment"), box(390, 102, "15"),
             box(80, 140, "Total assets"), box(480, 141, "6,040,727")]
    rows = f.ocr_rows(boxes)
    assert len(rows) == 2 and rows[0].startswith("Property, plant and equipment") and rows[0].endswith("3,917,363")


def test_a_scanned_balance_sheet_is_used_only_when_it_ties(monkeypatch):
    from src.engines import financials as f
    good = ["CONSOLIDATED STATEMENTS OF FINANCIAL POSITION", "Total assets   6,000   5,000", "Total liabilities   4,000   3,500",
            "Total equity   2,000   1,500"]
    bad = [good[0], "Total assets   6,000   5,000", "Total liabilities   1,000   3,500", "Total equity   2,000   1,500"]

    class Engine:
        def __init__(self, lines):
            self.lines = lines
        def __call__(self, image):
            return [[[[0, i * 20], [90, i * 20], [90, i * 20 + 12], [0, i * 20 + 12]], t, 0.9] for i, t in enumerate(self.lines)], None

    class Img:
        size = (100, 100)
        def crop(self, box): return self
        def convert(self, mode): return self
        def __array__(self, dtype=None, copy=None):
            import numpy
            return numpy.zeros((10, 10, 3))

    class Bitmap:
        def to_pil(self): return Img()

    class Page:
        def render(self, scale): return Bitmap()

    class Doc:
        def __init__(self, data): pass
        def __getitem__(self, i): return Page()

    import pypdfium2
    monkeypatch.setattr(pypdfium2, "PdfDocument", Doc)
    monkeypatch.setattr(f, "_scanned_pages", lambda data, **k: [0])
    for lines, expect in ((good, True), (bad, False)):
        monkeypatch.setattr(f, "_ocr_engine", lambda lines=lines: Engine(lines))
        out = f.balance_from_scans(b"%PDF")
        assert bool(out) is expect


def test_report_links_must_be_public_https():
    import pytest as _pytest
    from fastapi import HTTPException
    from src import hosted_market as hm
    for url in ("http://example.com/a.pdf", "https://127.0.0.1/a.pdf", "https://localhost/a.pdf"):
        with _pytest.raises(HTTPException):
            hm._fetch_public_pdf(url)
