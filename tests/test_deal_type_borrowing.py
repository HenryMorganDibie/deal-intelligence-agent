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
