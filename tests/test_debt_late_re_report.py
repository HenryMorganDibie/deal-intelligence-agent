from src.engines import deals


def D(**k):
    return {"deal_type": "debt_financing", "investors": [], "buyer": None, "sector": None, "country": "NG", **k}


def test_a_loan_reported_again_months_later_is_one_report():
    a = D(announced="2026-02-11", target="Veenocks", amount_usd=81.9e6,
          headline="Veenocks Secures $81.9m Afreximbank Loan for Ogun Tiles Factory")
    b = D(announced="2026-11-02", target="Veenocks", amount_usd=81.9e6, investors=["Afreximbank"],
          headline="Veenocks Secures $81.9m Afreximbank Loan for Ogun Tiles Factory")
    assert deals.strong_same_report(a, b)


def test_the_same_small_facility_worded_differently_is_one_report():
    a = D(announced="2026-06-17", target="Tomato Jos", amount_usd=2e6, investors=["Sabou Capital"],
          headline="Tomato Jos Secures $2M Debt Facility From Sabou Capital to Grow Processing Capacity")
    b = D(announced="2026-10-05", target="Tomato Jos", amount_usd=2e6,
          headline="Nigerian Agritech Tomato Jos Secures USD 2 M Debt To Expand Tomato Processing")
    assert deals.strong_same_report(a, b)


def test_loans_from_different_lenders_to_one_borrower_stay_separate():
    a = D(announced="2026-03-01", target="Acme Power", amount_usd=50e6, investors=["Afreximbank"],
          headline="Acme Power secures $50m Afreximbank loan for new plant")
    b = D(announced="2026-09-01", target="Acme Power", amount_usd=50e6, investors=["IFC"],
          headline="Acme Power secures $50m IFC loan for new plant")
    assert not deals.strong_same_report(a, b)


def test_repeat_issues_and_sub_million_loans_are_not_merged():
    a = D(announced="2026-03-01", target="Acme Bank", amount_usd=20e6, headline="Acme Bank raises N20bn commercial paper series 2")
    b = D(announced="2026-09-01", target="Acme Bank", amount_usd=20e6, headline="Acme Bank raises N20bn commercial paper series 3")
    assert not deals.strong_same_report(a, b)
    c = D(announced="2026-03-01", target="Little Co", amount_usd=0.5e6, headline="Little Co secures $500k working capital loan")
    d = D(announced="2026-09-01", target="Little Co", amount_usd=0.5e6, headline="Little Co secures $500k working capital loan")
    assert not deals.strong_same_report(c, d)


def test_the_same_loan_a_year_later_is_a_renewal_not_a_repeat():
    a = D(announced="2025-09-21", target="Acme Power", amount_usd=50e6, investors=["Afreximbank"],
          headline="Acme Power secures $50m Afreximbank loan for new plant")
    b = D(announced="2026-09-14", target="Acme Power", amount_usd=50e6, investors=["Afreximbank"],
          headline="Acme Power secures $50m Afreximbank loan for new plant")
    assert not deals.strong_same_report(a, b)
