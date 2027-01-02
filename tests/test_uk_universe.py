"""The UK part of the backtest universe: London tickers, FTSE tables and the idempotent append."""
import csv

import httpx
import pytest

from src.engines import backtest_universe as bu

TABLE = """<table><tr><th>Company</th><th>Ticker</th><th>ISIN[35]</th><th>FTSE industry classification benchmark sector[36]</th></tr>
<tr><td>Vodafone Group</td><td>VOD</td><td>x</td><td>Telecommunications</td></tr>
<tr><td>BT Group</td><td>BT.A</td><td>x</td><td>Telecommunications</td></tr>
<tr><td>BP p.l.c.</td><td>BP.</td><td>x</td><td>Energy</td></tr>
<tr><td>Odd Co</td><td>N/A</td><td>x</td><td>Other</td></tr></table>"""


@pytest.mark.parametrize("epic,expected", [("VOD", "VOD.L"), ("BT.A", "BT-A.L"), ("BP.", "BP.L"), ("3IN", "3IN.L"),
                                           ("ABC[12]", "ABC.L"), ("N/A", None), ("", None)])
def test_london_tickers_become_yahoo_symbols(epic, expected):
    assert bu.yahoo_uk_symbol(epic) == expected


def _client(html):
    def handler(request):
        return httpx.Response(200, json={"parse": {"text": {"*": html}}})
    return httpx.Client(transport=httpx.MockTransport(handler))


def test_constituents_are_read_from_the_tables(monkeypatch):
    monkeypatch.setattr("time.sleep", lambda s: None)
    rows = bu.uk_companies(_client(TABLE))
    by = {r["ticker"]: r for r in rows}
    assert set(by) == {"VOD.L", "BT-A.L", "BP.L"}                 # the row with no usable ticker is dropped
    assert by["VOD.L"]["market"] == "uk" and by["VOD.L"]["exchange"] == "LSE"
    assert by["BP.L"]["company"] == "BP"                          # legal suffix removed, as for other markets
    assert by["VOD.L"]["sector"] == "Telecommunications"


def test_a_throttle_is_waited_out_then_an_error_is_raised(monkeypatch):
    waits = []
    monkeypatch.setattr("time.sleep", lambda s: waits.append(s))
    client = httpx.Client(transport=httpx.MockTransport(lambda r: httpx.Response(429, headers={"retry-after": "7"})))
    with pytest.raises(httpx.HTTPStatusError):
        bu._wiki_page(client, "FTSE_100_Index")
    assert waits == [7.0, 7.0]


def test_add_uk_keeps_existing_rows_and_is_idempotent(tmp_path):
    path = tmp_path / "u.csv"
    existing = [{"company": "Apple", "ticker": "AAPL", "cik": "0000320193", "market": "us", "exchange": "US",
                 "source": "s", "public_float_usd": "1", "sector": ""},
                {"company": "Vodafone Group", "ticker": "VOD.L", "cik": "", "market": "uk", "exchange": "LSE",
                 "source": "s", "public_float_usd": "", "sector": ""}]
    with path.open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=bu.COLUMNS)
        w.writeheader()
        w.writerows(existing)
    rows = [{"company": "BT Group", "ticker": "BT-A.L", "cik": "", "market": "uk", "exchange": "LSE", "source": "s",
             "public_float_usd": "", "sector": ""},
            {"company": "Vodafone Group", "ticker": "VOD.L", "cik": "", "market": "uk", "exchange": "LSE", "source": "s",
             "public_float_usd": "", "sector": ""}]
    assert bu.add_uk(path, rows) == (1, 3)
    assert bu.add_uk(path, rows) == (0, 3)
    with path.open(newline="") as f:
        out = list(csv.DictReader(f))
    assert out[:2] == existing and out[2]["ticker"] == "BT-A.L"
    assert bu.load(path)[2] == ("BT Group", "BT-A.L", None)


@pytest.mark.parametrize("listed,yahoo,ok", [
    ("Vodafone Group", "Vodafone Group Public Limited Company", True),
    ("WHSmith", "WH Smith PLC", True),
    ("Wetherspoons", "J D Wetherspoon plc", True),
    ("BP", "BP p.l.c.", True),
    ("Airtel Mobile Commerce", "Airtel Mobile Commerce N.V.", True),
    ("Barclays", "Lloyds Banking Group plc", False),
    ("Aberdeen Group", "Aviva plc", False),
])
def test_a_ticker_named_as_a_different_company_is_caught(listed, yahoo, ok):
    assert bu.names_agree(listed, yahoo, None) is ok


def test_unverified_rows_are_flagged_and_left_out_of_the_file(tmp_path, monkeypatch):
    rows = [{"company": "Barclays", "ticker": "BARC.L", "cik": "", "market": "uk", "exchange": "LSE", "source": "s",
             "public_float_usd": "", "sector": ""},
            {"company": "BT Group", "ticker": "BT-A.L", "cik": "", "market": "uk", "exchange": "LSE", "source": "s",
             "public_float_usd": "", "sector": ""},
            {"company": "Unknown Co", "ticker": "UNK.L", "cik": "", "market": "uk", "exchange": "LSE", "source": "s",
             "public_float_usd": "", "sector": ""}]
    quotes = {"BARC.L": {"longName": "Lloyds Banking Group plc"}, "BT-A.L": {"longName": "BT Group plc"}}
    monkeypatch.setattr("src.engines.yahoo.quotes", lambda syms: quotes)
    assert [r["ticker"] for r in bu.unverified_uk(rows)] == ["BARC.L"]      # no Yahoo name: not flagged
    path = tmp_path / "u.csv"
    with path.open("w", newline="") as f:
        csv.DictWriter(f, fieldnames=bu.COLUMNS).writeheader()
    assert bu.add_uk(path, rows) == (2, 2)
    with path.open(newline="") as f:
        assert [r["ticker"] for r in csv.DictReader(f)] == ["BT-A.L", "UNK.L"]
