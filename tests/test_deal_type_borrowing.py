from src.engines import deals as dl


def _x(title):
    return dl.extract_deal(title, "", published="2026-01-01", publisher="x", url="", country_hint=None,
                           africa_source=True, rates=lambda c, y: None)


def test_bank_raising_money_is_borrowing():
    d = _x("Absa Bank secures $150 million to provide trade financing to Africa’s small businesses")
    assert d and d["deal_type"] == "debt_financing"


def test_project_raise_is_borrowing():
    d = _x("Côte d’Ivoire : la PETROCI lève 305 millions d'euros pour le projet pétro-gazier Baleine")
    assert d and d["deal_type"] == "debt_financing"


def test_equity_wording_keeps_equity():
    d = _x("Nigerian neobank Kuda raises $25 million Series B equity round")
    assert d and d["deal_type"] == "equity_funding"
    d = _x("Moniepoint raises $110 million from investors")
    assert d and d["deal_type"] == "equity_funding"


def test_company_loan_headlines_are_found_as_debt():
    for title, target in [
        ("Yoco secures R1.6bn credit facility from Victory Park Capital", "Yoco"),
        ("Horizon Egypt secures EGP 15.5bn financing from NBE, Ajman Bank for SA’ADA New Cairo", "Horizon Egypt"),
        ("EBRD Provides $265 Million Loan for Nefer Minya Solar", "Nefer Minya Solar"),
    ]:
        d = dl.extract_deal(title, "", published="2026-11-05", publisher="x", url="", country_hint="EG",
                            africa_source=False, rates=lambda c, y: None)
        assert d and d["deal_type"] == "debt_financing" and d["target"] == target, title


def test_seed_financing_is_not_debt():
    d = _x("Nigerian fintech Paylode secures $2m seed financing")
    assert not d or d["deal_type"] == "equity_funding"


def test_exploration_raise_stays_equity():
    for title in ["Vantage Metals raises $1.5m for Botswana exploration project",
                  "Vantage Metals Secures $1.5M Placement for Botswana Copper Project"]:
        d = dl.extract_deal(title, "", published="2026-12-14", publisher="x", url="", country_hint="BW",
                            africa_source=True, rates=lambda c, y: None)
        assert d and d["deal_type"] == "equity_funding", title
