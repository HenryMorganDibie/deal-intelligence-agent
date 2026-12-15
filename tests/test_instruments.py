"""ETFs, Treasury bill auctions, listed property and policy rates for the Markets investments page."""
from datetime import datetime, timezone

from src.engines import instruments, markets

CBN_ROWS = [
    {"auctionDate": "October-28-2026", "tenor": "91DAY", "rateDescription": "Issue", "rate": "15.4000",
     "maturityDate": "January-28-2027", "amtOffered": "100000.0000", "totalSubscription": "51556.3940",
     "totalSuccessful": "22331.6640", "rangeBid": "14.9000 - 19.0000"},
    {"auctionDate": "October-28-2026", "tenor": "364DAY", "rateDescription": "Issue", "rate": "15.8000",
     "maturityDate": "October-28-2027"},
    {"auctionDate": "October-14-2026", "tenor": "365Day", "rateDescription": "Issue", "rate": "15.9000",
     "maturityDate": "October-14-2027"},
    {"auctionDate": "October-28-2026", "tenor": "91DAY", "rateDescription": "Maginal", "rate": "19.0000"},
    {"auctionDate": "June-30-2021", "tenor": "182DAY", "rateDescription": "Issue", "rate": "3.5000"},
]

CBK_PAGE = """<h3>91-DAY</h3><p>Issue Number: 2706/91</p><p>Auction Date: 5th November 2026</p>
<p>Previous Average Interest Rate: 8.7498%</p><h3>182-DAY</h3><p>Auction Date: 5th November 2026</p>
<p>Previous Average Interest Rate: 8.8508 %</p><h3>364-DAY</h3><p>Auction Date: 5th November 2026</p>
<p>Previous Average Interest Rate: 9.0288</p>"""


def test_cbn_latest_auction_per_tenor_with_true_yield():
    ng = instruments.parse_cbn_ntb(CBN_ROWS)
    rows = {r["tenor_days"]: r for r in ng["rows"]}
    assert sorted(rows) == [91, 364]                       # 364 and 365-day bills are one tenor; 2021 is history
    assert rows[364]["rate"] == 15.8 and rows[364]["auction_date"] == "2026-10-28"
    assert rows[91]["rate"] == 15.4                         # the marginal rate is not the stop rate
    assert rows[91]["true_yield"] == 16.0149               # 15.4 / (1 - 0.154 * 91 / 365)
    assert rows[91]["allotted_mn"] == 22331.664 and rows[91]["bid_range"] == "14.9000 - 19.0000"


def test_true_yield_matches_cbn_published_figure():
    # CBN published 5.1517% for a 364-day bill at a 4.90% stop rate (29 Dec 2021).
    assert round(instruments.true_yield(4.9, 364), 3) == 5.152


def test_cbk_previous_average_rates():
    ke = instruments.parse_cbk_tbills(CBK_PAGE)
    assert [(r["tenor_days"], r["rate"]) for r in ke["rows"]] == [(91, 8.7498), (182, 8.8508), (364, 9.0288)]
    assert ke["rows"][0]["next_auction_date"] == "2026-11-05" and ke["rows"][0]["rate_type"] == "yield"


def test_etfs_by_exposure_and_unit_change_guard(monkeypatch):
    quotes = {"STX40.JO": {"price": 102.73, "chg_1d": 0.004, "ytd": -0.059, "date": "2026-10-29", "name": "Satrix 40 ETF"},
              "STXCAP.JO": {"price": 55.82, "ytd": 94.68, "date": "2026-10-29", "name": "Satrix Capped All Share ETF"},
              "GLD.JO": {"price": 616.85, "ytd": -0.072, "date": "2026-10-29", "name": "NewGold Issuer Limited"}}
    monkeypatch.setattr(markets, "_spark_all_range", lambda client, symbols, rng: quotes)
    etfs = instruments.build_etfs(None, now=datetime(2026, 10, 29, 12, tzinfo=timezone.utc))
    rows = {r["symbol"]: r for r in etfs["rows"]}
    assert set(rows) == {"STX40", "STXCAP", "GLD"}          # tickers with no quote drop out
    assert rows["STX40"]["exposure"] == "South African equity" and rows["GLD"]["exposure"] == "Precious metals"
    assert rows["STXCAP"]["ytd"] is None and rows["STXCAP"]["ytd_suspect"]


def test_listed_property_and_policy_rates():
    snap = {"quotes": {"jse": [{"symbol": "GRT", "name": "Growthpoint Properties", "sector": "Real Estate", "price": 15.0, "mcap_usd": 2e9},
                               {"symbol": "NRP", "name": "NEPI Rockcastle", "sector": "Real Estate", "price": 140.0, "mcap_usd": 5e9},
                               {"symbol": "MTN", "name": "MTN Group", "sector": "Telecom", "price": 150.0, "mcap_usd": 9e9}],
                       "ngx": [{"symbol": "NREIT", "name": "Nigeria Real Estate Investment Trust", "sector": "Financials", "price": 9.0}]}}
    assert [p["symbol"] for p in instruments.listed_property(snap)] == ["NRP", "GRT", "NREIT"]
    signals = {"countries": {"KE": {"country_name": "Kenya", "observations": [
        {"metric_key": "policy_rate_pct", "value": 9.25, "as_of_period": "2026-10-07", "source": "cbk"},
        {"metric_key": "fx_usd_daily", "value": 129.2}]}}}
    row = instruments.policy_rates(signals)[0]
    assert (row["country"], row["rate"], row["date"], row["date_kind"], row["confirmed_by"]) == (
        "KE", 9.25, "2026-10-07", "observation", None)


def test_instruments_endpoint_serves_stored_blocks(monkeypatch):
    from fastapi.testclient import TestClient

    import api.index as api
    import src.hosted_market as hm

    monkeypatch.setattr(hm, "_configured", lambda: False)
    hm._markets_cache.clear()
    etfs = {"rows": [{"symbol": "STX40", "price": 102.73, "exposure": "South African equity"}], "delay": instruments.ETF_DELAY}
    ng = {**instruments.parse_cbn_ntb(CBN_ROWS), "captured_at": "2026-10-29T08:00:00+00:00"}
    instruments.save_local(instruments.instrument_rows(etfs, {"ng": ng}))
    body = TestClient(api.app).get("/api/markets/instruments").json()
    assert body["etfs"]["rows"][0]["symbol"] == "STX40"
    assert body["tbills"][0]["country"] == "NG" and len(body["tbills"][0]["rows"]) == 2
    assert isinstance(body["policy_rates"], list) and "carries its date" in body["method"]


SARB_ITEMS = [
    {"Name": "Treasury bills - 91 day (tender rates)", "Date": "2026-10-28", "Value": 7.16},
    {"Name": "Treasury bills - 364 day (tender rates)", "Date": "2026-10-28", "Value": 7.46},
    {"Name": "8.00% 2030 (R2030) (closing yields)", "Date": "2026-10-28", "Value": 8.035},
    {"Name": "SARB Policy Rate", "Date": "2026-10-29", "Value": 7.25},
]

BOG_PAGE = """<table><tr><th>Issue Date</th><th>Tender</th><th>Security Type</th><th>Discount Rate</th><th>Interest Rate</th></tr>
<tr><td>26 Oct 2026</td><td>2030</td><td>91 DAY BILL</td><td>4.5609</td><td>4.6135</td></tr>
<tr><td>19 Oct 2026</td><td>2029</td><td>91 DAY BILL</td><td>4.5707</td><td>4.6235</td></tr>
<tr><td>26 Oct 2026</td><td>2030</td><td>364 DAY BILL</td><td>8.8206</td><td>9.6739</td></tr></table>"""

BAM_PAGE = """<input name='date' type="text" value="02/11/2026"><table>
<tr><th>Maturités</th><th>Caractéristiques</th><th>Montant proposé</th><th>Min</th><th>Max</th><th>Montant adjugé</th><th>Limite</th><th>Moyen</th></tr>
<tr><td>26 semaines</td><td>03/05/2027,</td><td>1 830,00</td><td>2,23 %</td><td>2,30 %</td><td>1 700,00</td><td>2,28 %</td><td>2,26 %</td></tr>
<tr><td>2 ans</td><td>19/03/2029,2.55%</td><td>2 720,00</td><td>99,28 %</td><td>99,73 %</td><td>800,00</td><td>99,70 %</td><td>99,71 %</td></tr></table>"""

CBG_PAGE = """<p>to be issued on Wednesday October 28th, 2026, by the Central Bank</p><table>
<tr><th>Maturity Profiles</th><th>Floated</th><th>Applied</th><th>Accepted</th><th>Under</th><th>W.A Price</th><th>Yield P.A %</th><th>Low</th><th>High</th></tr>
<tr><td>91-Day T/Bills</td><td>15,000,000</td><td>11,240,000</td><td>11,240,000</td><td>-3,760,000</td><td>99.1000</td><td>3.6400</td><td>99.09</td><td>99.10</td></tr>
<tr><td>91-Day (SS)</td><td>5,000,000</td><td>20,445,000</td><td>5,000,000</td><td>15,445,000</td><td>99.2500</td><td>3.0300</td><td>99.25</td><td>99.25</td></tr></table>"""

BOT_DETAIL = {"TbillData": [["", "35 Days", "91 Days"], ["Weighted Average Price for Successful Bids", "99.6619", "99.1017"],
                            ["Weighted Average Yield", "3.5379", "3.6357"], ["Amount Offered TZS(000,000)", 49900, 69900]]}

BOZ_PAYLOAD = {"data": [{"attributes": {"title": "22/2026", "field_tbills_auction_date": "2026-10-29"}}],
               "included": [{"attributes": {"field_91_days_tenor": "91_days", "field_91_days_yield_rate": "8.5000",
                                            "field_91_discounted_rate": "8.3236"}}]}

UMOA_LIST = """<tr class='emission-sim'><td class="tb-emetteur-contenu"><img src="ci.png"/> Côte d’Ivoire<br><i>ES (Titre 1)</i></td><td>BAT</td><td class="tb-precisions"></td><td>27/10/2026</td><td>28/10/2026</td><td>26/10/2027</td><td>12</td><td>--</td><td class='all'><a href='https://umoa.example/ci-27' target='_blank'>Plus</a></td></tr>
<tr class='emission-sim'><td class="tb-emetteur-contenu"><img src="ci.png"/> Côte d’Ivoire<br><i>ES (Titre 2)</i></td><td>OAT</td><td class="tb-precisions"></td><td>27/10/2026</td><td>28/10/2026</td><td>26/10/2029</td><td>36</td><td>--</td><td class='all'><a href='https://umoa.example/ci-27' target='_blank'>Plus</a></td></tr>
<tr class='emission-sim'><td class="tb-emetteur-contenu"><img src="ci.png"/> Côte d’Ivoire<br><i>ES (Titre 1)</i></td><td>BAT</td><td class="tb-precisions"></td><td>20/10/2026</td><td>21/10/2026</td><td>19/10/2027</td><td>12</td><td>--</td><td class='all'><a href='https://umoa.example/ci-20' target='_blank'>Plus</a></td></tr>
<tr class='emission-sim'><td class="tb-emetteur-contenu"><img src="gw.png"/> Guinée Bissau<br><i>ES (Titre 1)</i></td><td>BAT</td><td class="tb-precisions"></td><td>19/10/2026</td><td>20/10/2026</td><td>11/10/2027</td><td>12</td><td>--</td><td class='all'><a href='https://umoa.example/gw-19' target='_blank'>Plus</a></td></tr>"""

UMOA_UNALLOTTED = """<h2>Résultats</h2><p>BAT | Montant sollicité: | 85 000 | Taux moyen pondéré: | -- % | Rendement moyen pondéré | -- %</p>
<p>OAT | Montant sollicité: | 85 000 | Prix moyen pondéré: | 9 688,44 F CFA | Rendement moyen pondéré | 6,3700 %</p>"""

UMOA_ALLOTTED = """<h2>Résultats</h2><p>BAT | Montant sollicité: | 40 000 | Taux moyen pondéré: | 3,7403 % | Taux marginal | 3,80 % |
Rendement moyen pondéré | 3,8900 %</p>"""


def test_south_africa_rates_kept_as_published_with_bond_yields():
    za = instruments.parse_sarb_rates(SARB_ITEMS)
    assert [(r["tenor_days"], r["rate"], r["rate_type"], r["basis"]) for r in za["rows"]] == [
        (91, 7.16, "tender", None), (364, 7.46, "tender", None)]     # convention not stated: never converted
    assert za["bonds"] == [{"name": "8.00% 2030 (R2030)", "yield": 8.035, "date": "2026-10-28", "kind": "closing"}]


def test_ghana_latest_tender_per_tenor_reconciles_on_364_days():
    gh = instruments.parse_bog_tbills(BOG_PAGE)
    r91 = gh["rows"][0]
    assert (r91["tenor_days"], r91["rate"], r91["discount_rate"], r91["auction_date"]) == (91, 4.6135, 4.5609, "2026-10-26")
    assert round(instruments.true_yield(r91["discount_rate"], 91, 364), 4) == 4.6135


def test_morocco_bills_only_with_settlement_date():
    ma = instruments.parse_bam_tbills(BAM_PAGE)
    assert [(r["tenor_label"], r["rate"], r["settlement_date"]) for r in ma["rows"]] == [("26 weeks", 2.26, "2026-11-02")]


def test_morocco_price_quoted_line_is_not_read_as_a_yield():
    page = BAM_PAGE.replace("</table>", "<tr><td>52 semaines</td><td>22/11/2027,2.30%</td><td>1 930,00</td><td>99,80 %</td>"
                            "<td>99,94 %</td><td>1 100,00</td><td>99,93 %</td><td>99,93 %</td></tr></table>", 1)
    ma = instruments.parse_bam_tbills(page)
    assert all(r["rate"] < 50 for r in ma["rows"])
    assert "52 weeks" not in [r["tenor_label"] for r in ma["rows"]]


def test_gambia_treasury_bills_not_sukuk():
    gm = instruments.parse_cbg_tbills(CBG_PAGE)
    assert [(r["tenor_days"], r["rate"], r["price"], r["auction_date"]) for r in gm["rows"]] == [(91, 3.64, 99.1, "2026-10-28")]


def test_seychelles_tanzania_and_zambia():
    sc = instruments.parse_cbs_tbills({"tbill": [{"date": "23 October, 2026", "rate1": "2.30", "rate2": "2.48", "rate3": "2.50"}]})
    assert [(r["tenor_days"], r["rate"], r["rate_type"]) for r in sc["rows"]][0] == (91, 2.3, "average")
    assert sc["rows"][0]["auction_date"] == "2026-10-23"
    tz = instruments.parse_bot_detail(BOT_DETAIL, "2026-10-21")
    assert [(r["tenor_days"], r["rate"], r["price"]) for r in tz["rows"]] == [(35, 3.5379, 99.6619), (91, 3.6357, 99.1017)]
    assert instruments.parse_bot_list("Treasury Bills Auction No. 1209  Held on 21-OCT-2026") == ("1209", "2026-10-21")
    zm = instruments.parse_boz_tbills(BOZ_PAYLOAD)
    assert [(r["tenor_days"], r["rate"], r["discount_rate"], r["auction_date"]) for r in zm["rows"]] == [(91, 8.5, 8.3236, "2026-10-29")]


def test_umoa_falls_back_to_the_last_auction_that_allotted_bills():
    listing = instruments.parse_umoa_list(UMOA_LIST)
    assert [a["date"] for a in listing["CI"]] == ["2026-10-27", "2026-10-20"] and "GW" in listing
    assert [i["kind"] for i in listing["CI"][0]["instruments"]] == ["BAT", "OAT"]
    assert instruments.parse_umoa_auction(UMOA_UNALLOTTED, listing["CI"][0])["rows"] == []   # '--' is no rate
    ci = instruments.parse_umoa_auction(UMOA_ALLOTTED, listing["CI"][1])
    assert ci["country_name"] == "Côte d'Ivoire" and ci["currency"] == "XOF"
    assert [(r["tenor_label"], r["rate"], r["true_yield"], r["basis"], r["auction_date"]) for r in ci["rows"]] == [
        ("12 months", 3.7403, 3.89, 360, "2026-10-20")]


def test_one_failing_source_does_not_stop_the_others(monkeypatch):
    class Resp:
        def __init__(self, text="", data=None, status=200):
            self.text, self._data, self.status_code = text, data, status

        def json(self):
            if self._data is None:
                raise ValueError("not json")
            return self._data

    pages = {instruments.BOG_TBILLS: Resp(BOG_PAGE), instruments.SARB_RATES: Resp(data=SARB_ITEMS)}
    monkeypatch.setattr(markets, "_get", lambda client, url, **kw: pages.get(url))   # every other source is down

    class Client:
        def post(self, *a, **k):
            raise RuntimeError("down")

    out = instruments.build_tbills(Client())
    assert sorted(out) == ["gh", "za"] and out["gh"]["country_name"] == "Ghana"


KE_PDF_TEXT = """A. RESULTS OF 91, 182 & 364 DAYS TREASURY  BILLS ISSUES 2706/091, 2680/182 & 2635/364  DATED 02/11/2026
Tenor 91 DAYS 182 DAYS 364 DAYS TOTAL
ISIN KE9910007542 KE9910007658 KE9910007765
Amount Offered (Kshs. M) 8,000.00                       10,000.00                     10,000.00                           28,000.00
Total Amount Accepted (Kshs. M) 40,556.88                     5,221.41                       5,907.03                             51,685.33
Weighted Average Interest Rate of 
accepted bids 8.7498% 8.8508% 9.0288%
Price per Kshs 100 at average interest 
rate 97.8651 95.7733 91.7397
Director, Financial Markets
October 29, 2026
Bids must be submitted"""

KE_LINKS = """<a href="/uploads/91_day_historical_treasury_bill_results/1_RESULTS 2705-091 2679-182 2634-364 DATED 26-10-2026.xlsx.pdf">2705</a>
<a href="/uploads/91_day_historical_treasury_bill_results/2_RESULTS 2706-091 2680-182 2635-364 DATED 02-11-2026.pdf">2706</a>"""


def test_kenya_results_release_is_dated_and_reconciled():
    links = instruments.parse_cbk_result_links(KE_LINKS)
    assert [(link["issue"], link["value_date"]) for link in links] == [("2706", "2026-11-02"), ("2705", "2026-10-26")]
    assert "%20" in links[0]["url"] and links[0]["url"].startswith("https://www.centralbank.go.ke/")
    ke = instruments.parse_cbk_result_pdf(KE_PDF_TEXT, links[0])
    assert [(r["tenor_days"], r["rate"], r["price"]) for r in ke["rows"]] == [
        (91, 8.7498, 97.8651), (182, 8.8508, 95.7733), (364, 9.0288, 91.7397)]
    assert {r["auction_date"] for r in ke["rows"]} == {"2026-10-29"} and ke["rows"][0]["value_date"] == "2026-11-02"
    assert ke["rows"][0]["basis"] == 365 and ke["rows"][0]["allotted_mn"] == 40556.88


def test_kenya_row_that_does_not_reconcile_is_dropped():
    misread = KE_PDF_TEXT.replace("97.8651", "97.1000")           # a price that no longer matches its rate
    ke = instruments.parse_cbk_result_pdf(misread, {"issue": "2706", "value_date": "2026-11-02", "url": "u"})
    assert [r["tenor_days"] for r in ke["rows"]] == [182, 364]


def test_policy_rates_prefer_the_central_bank_and_say_what_the_date_means():
    ke_page = "<table><tr><th>Date</th><th>Rate</th></tr><tr><td>11/08/2026</td><td>8.75</td></tr><tr><td>07/10/2026</td><td>8.75</td></tr></table>"
    assert instruments.parse_cbk_cbr(ke_page)["date"] == "2026-10-07"
    na = instruments.parse_bon_repo("Repo Rate Increased by 25 Basis Points to 7.00 Percent On 26 and 27 October 2026, the MPC")
    assert (na["rate"], na["date"], na["date_kind"]) == (7.0, "2026-10-27", "decision")
    bw = instruments.parse_bob_mopr("Date: 29 Oct 2026 BoBC Rate 7 Day: 5.50 % Monetary Policy Rate: 5.50 1 month")
    assert (bw["rate"], bw["date"], bw["date_kind"]) == (5.5, "2026-10-29", "published")
    assert instruments.parse_rbm_policy("Bank Rates Effective Month Policy Rate 24.00 Mar 2026 Reference")["date"] == "2026-03"
    assert instruments.parse_cbn_mpr([{"id": 1, "mpr": "23.0000"}], "2026-11-02")["date_kind"] == "confirmed"
    assert instruments.parse_bog_mpr("system. 14.00 Current Monetary Policy Rate (%)", "2026-11-02")["rate"] == 14.0
    signals = {"countries": {
        "NA": {"country_name": "Namibia", "observations": [{"metric_key": "policy_rate_pct", "value": 6.75, "as_of_period": "2026-08-12"}]},
        "TZ": {"country_name": "Tanzania", "observations": [{"metric_key": "policy_rate_pct", "value": 6.25, "as_of_period": "2026-Q4"}]}}}
    rows = {r["country"]: r for r in instruments.policy_rates(signals, {"rows": [na]})}
    assert rows["NA"]["rate"] == 7.0 and rows["NA"]["feed_disagreed"] == {"rate": 6.75, "date": "2026-08-12"}
    assert rows["TZ"]["confirmed_by"] is None and rows["TZ"]["date_kind"] == "observation"


UG_TEXT = """PRESS RELEASE
RESULTS OF TREASURY BILLS AUCTION
AUCTION NO:1236
AUCTION DATE: WEDNESDAY 21-OCT-2026
SETTLEMENT DATE: THURSDAY 22 -OCT-2026
MATURITIES  91 182 364
MATURITY DATE 21-Jan-27 22-Apr-27 21-Oct-27
CUT OFF PRICE 97.272 93.737 87.367
ANN. DISC RATE 10.942 12.560 12.668
MONEY MKT YIELD 11.249 13.400 14.499
"""

MW_TEXT = """Tenor
91 66.12 64.20 66.12 64.20 12.0000 12.0000 12.0000 12.0000
182 0.00 0.00 0.00 0.00 0.00 0.00 0.00 14.5000
364 17,393.00 14,999.63 17,393.00 14,999.63 16.0000 16.0000 16.0000 16.0000
TOTAL 17,459.12 15,063.83 17,459.12 15,063.83
RESULTS OF MALAWI GOVT TREASURY BILLS AUCTION HELD ON 27 OCTOBER 2026
"""

BW_TEXT = """GOVERNMENT BOND AUCTION  RESULTS
BOTSTB1226 (3-MONTH T-BILL) BOTSGB0929
AUCTION DATE 24-Sep-26 24-Sep-26
SETTLEMENT DATE 29-Sep-26 29-Sep-26
COUPON 0 4.80 percent
MATURITY DATE 30-Dec-26 5-Sep-29
STOP OUT PRICE 98.510 -
SIMPLE YIELD 6.000% 7.750%
WEIGHTED AVERAGE YIELD OF WINNING BIDS 5.881% 7.750%
"""

BEAC_TEXT = """Courbe des rendements des titres publics camerounais (juillet 2026)
Maturités Rendements
3 mois 6,28
6 mois 7,09
1 an 8,18
1,5 ans 8,82
10 ans 9,62
"""


def test_uganda_discount_rates_reconcile_with_cut_off_prices():
    ug = instruments.parse_bou_pdf(UG_TEXT, {"url": "u", "date": "2026-10-21"})
    assert [(r["tenor_days"], r["rate"], r["true_yield"], r["price"]) for r in ug["rows"]] == [
        (91, 10.942, 11.249, 97.272), (182, 12.56, 13.4, 93.737), (364, 12.668, 14.499, 87.367)]
    assert {r["auction_date"] for r in ug["rows"]} == {"2026-10-21"} and ug["rows"][0]["basis"] == 365
    bad = instruments.parse_bou_pdf(UG_TEXT.replace("97.272", "96.000"), {"url": "u"})
    assert [r["tenor_days"] for r in bad["rows"]] == [182, 364]


def test_malawi_skips_a_tenor_with_nothing_allotted():
    mw = instruments.parse_rbm_pdf(MW_TEXT, {"url": "u"})
    assert [(r["tenor_days"], r["rate"], r["basis"], r["auction_date"]) for r in mw["rows"]] == [
        (91, 12.0, None, "2026-10-27"), (364, 16.0, None, "2026-10-27")]
    page = 'x<div id="TreasuryBillsAuctionResults"> Oct 27, 2026 <a href="/Home/GetContentFile/?ContentID=63839">Download</a></div><div id="TreasuryBillsAuctionNotice"> Oct 30, 2026 <a href="/Home/GetContentFile/?ContentID=1">Download</a>'
    assert instruments.parse_rbm_results_links(page) == [
        {"date": "2026-10-27", "url": "https://www.rbm.mw/Home/GetContentFile/?ContentID=63839"}]


def test_botswana_bills_reconcile_and_bonds_are_listed():
    bw = instruments.parse_bob_pdf(BW_TEXT, "u")
    assert [(r["tenor_days"], r["rate"], r["price"], r["auction_date"]) for r in bw["rows"]] == [(92, 6.0, 98.51, "2026-09-24")]
    assert bw["bonds"] == [{"name": "BOTSGB0929", "coupon": 4.8, "maturity": "2029-09-05", "yield": 7.75,
                            "date": "2026-09-24", "kind": "auction"}]


def test_beac_curve_short_end_as_bills_long_end_as_bonds():
    links = instruments.parse_beac_curve_links(
        '<a href="https://beac.example/Courbe-des-taux-de-rendement-des-titres-publics-Camerounais-juin-26.pdf">'
        '<a href="https://beac.example/Courbe-des-taux-de-rendement-des-titres-publics-Camerounais-juillet-26-1.pdf">')
    assert links["CM"]["month"] == "2026-07"
    cm = instruments.parse_beac_curve(BEAC_TEXT, "CM", {"url": "u", "month": "2026-07"})
    assert [(r["tenor_label"], r["rate"], r["rate_type"], r["curve_month"]) for r in cm["rows"]] == [
        ("3 months", 6.28, "curve", "2026-07"), ("6 months", 7.09, "curve", "2026-07"), ("1 year", 8.18, "curve", "2026-07")]
    assert [(b["name"], b["yield"]) for b in cm["bonds"]] == [("1.5-year curve point", 8.82), ("10-year curve point", 9.62)]
    assert cm["currency"] == "XAF" and cm["country_name"] == "Cameroon"


def test_lagos_etfs_named_and_dated_by_capture():
    feed = [{"Symbol": "VETGRIF30", "ClosePrice": 92.0, "PrevClosingPrice": 90.0, "Volume": 1000.0},
            {"Symbol": "NEWGOLD", "ClosePrice": 84000.0, "PrevClosingPrice": 84000.0},
            {"Symbol": "DEAD", "ClosePrice": 0}]
    rows = instruments.parse_ngx_etfs(feed, "2026-11-02")
    assert [(r["symbol"], r["name"], r["exposure"], r["currency"]) for r in rows] == [
        ("VETGRIF30", "Vetiva Griffin 30 ETF", "Nigerian equity", "NGN"), ("NEWGOLD", "NewGold ETF", "Precious metals", "NGN")]
    assert rows[0]["chg_1d"] == round(92 / 90 - 1, 6) and rows[0]["date"] == "2026-11-02" and rows[0]["date_kind"] == "captured"


def test_nairobi_etfs_come_from_the_equity_snapshot():
    snap = {"quotes": {"nse": [
        {"symbol": "GLD", "name": "ABSA NewGold ETF", "price": 4825.0, "sector": "Exchange Traded Funds", "date": "2026-11-02"},
        {"symbol": "SMWF", "name": "Satrix MSCI World Feeder ETF", "price": 985.0, "sector": "Exchange Traded Funds"},
        {"symbol": "SCOM", "name": "Safaricom", "price": 30.0, "sector": "Telecom"}]}}
    rows = instruments.nse_etfs(snap)
    assert [(r["symbol"], r["exposure"], r["currency"], r["exchange"]) for r in rows] == [
        ("GLD", "Precious metals", "KES", "nse"), ("SMWF", "Global equity", "KES", "nse")]


KE_BOND_TEXT = """ISSUE NUMBER SDB1/2011/030 FXD1/2026/030
TENOR Thirty  (14.4 years to maturity) Thirty (29.6 years to maturity)
ISIN KE2000002135 KE8000006760
Due Dates 21-Jan-41 13-Mar-56
Weighted Average Rate of Accepted Bids (%) 13.6507                                     14.1830
Price per Kshs 100 at average yield 91.9966                                     88.3420
Coupon Rate (%) 12.0000                                     12.5000
For: Director, Financial Markets
14 October 2026
"""


def test_kenya_bonds_listed_with_isin_coupon_and_yield():
    links = instruments.parse_cbk_bond_links(
        '<a href="https://www.centralbank.go.ke//uploads/historical_treasury_bond_results/1_SWITCH RESULTS FXD1-2018-015 DATED 07-10-2026.pdf">'
        '<a href="https://www.centralbank.go.ke//uploads/historical_treasury_bond_results/2_RESULTS SDB1-2011-030 AND FXD1-2026-030 DATED 19-10-2026.pdf">')
    assert [link["value_date"] for link in links] == ["2026-10-19"] and "//uploads" not in links[0]["url"]
    bonds = instruments.parse_cbk_bond_pdf(KE_BOND_TEXT, links[0])
    assert [(b["name"], b["isin"], b["coupon"], b["yield"], b["maturity"], b["date"]) for b in bonds] == [
        ("SDB1/2011/030", "KE2000002135", 12.0, 13.6507, "2041-01-21", "2026-10-14"),
        ("FXD1/2026/030", "KE8000006760", 12.5, 14.183, "2056-03-13", "2026-10-14")]
    assert instruments.parse_cbk_bond_pdf(KE_BOND_TEXT.replace(" 14.1830", ""), links[0]) == []   # a missing value: nothing shown


def test_deposit_rates_kenya_and_morocco():
    ke = instruments.parse_cbk_deposits(
        "<table><tr><th>Year</th><th>Month</th><th>Deposit</th><th>Savings</th><th>Lending</th><th>Overdraft</th></tr>"
        "<tr><td>2026</td><td>September</td><td>6.94</td><td>3.53</td><td>14.4</td><td>13</td></tr>"
        "<tr><td>2026</td><td>August</td><td>6.91</td><td>3.54</td><td>14.34</td><td>12.5</td></tr></table>")
    assert [(r["measure"], r["rate"], r["period"]) for r in ke] == [
        ("Deposit rate", 6.94, "2026-09"), ("Savings rate", 3.53, "2026-09"), ("Lending rate", 14.4, "2026-09")]
    ma = instruments.parse_bam_deposits("<td>septembre</td> - <td>2026</td> <td>2,21</td> % <td>2,56</td> %")
    assert [(r["measure"], r["rate"], r["period"]) for r in ma] == [
        ("6-month term deposit", 2.21, "2026-09"), ("12-month term deposit", 2.56, "2026-09")]


def test_kenya_unit_trusts_from_the_cma_bulletin():
    text = ("Table 36: Market Share of Assets under Management (AUM) as at June 2026\n"
            "Unit Trust Jun-26 Mar-26 Market Share Change\n"
            "1. Standard Investment Trust Fund 188,622,006,732 153,153,595,139 19.88% 23%\n"
            "2. Sanlam Unit Trust Scheme 171,378,881,603 161,017,593,553 18.06% 6%\n"
            "38. Capital A Unit Trust Scheme 246,688,272 - 0.03% 0%\n")
    funds = instruments.parse_cma_unit_trusts(text, "u")
    assert (funds["period"], funds["prior_period"], funds["currency"]) == ("2026-06", "2026-03", "KES")
    assert [(r["name"], r["aum"], r["aum_prior"]) for r in funds["rows"]] == [
        ("Standard Investment Trust Fund", 188622006732.0, 153153595139.0),
        ("Sanlam Unit Trust Scheme", 171378881603.0, 161017593553.0),
        ("Capital A Unit Trust Scheme", 246688272.0, None)]
    assert instruments.parse_cma_bulletin_link(
        '<a href="https://cma.example/x-quarterly-statistical-bulletin-q2-2026.pdf"><a href="https://cma.example/y-quarterly-statistical-bulletin-q3-2026.pdf">'
    ).endswith("q3-2026.pdf")


def test_instruments_cron_requires_authorisation():
    from fastapi.testclient import TestClient

    import api.market_snapshot as paris
    assert TestClient(paris.app).get("/api/cron/market-instruments").status_code == 401


def test_union_and_north_african_policy_rates_from_their_central_banks():
    bceao = ("<p>Taux minimum de soumission : 3,00 %</p> <p>Taux du guichet de prêt marginal: 5,00 %</p> "
             "<p>Effectifs depuis le 16 mars 2026</p>")
    rows = instruments.parse_bceao_policy(bceao)
    assert sorted(r["country"] for r in rows) == sorted(instruments.WAEMU)
    assert {(r["rate"], r["date"], r["date_kind"], r["source"]) for r in rows} == {(3.0, "2026-03", "effective", "BCEAO")}

    beac = ("<li>Décision N°01/CPM/2026 du 29 juin 2026 portant fixation des taux directeurs de la BEAC</li>"
            "<li>Décision N°02/CPM/2025 du 15 décembre 2025 portant fixation des taux directeurs de la BEAC</li>"
            "<div>Taux d'intérêt des appels d'offres <b>4.50 %</b></div><div>Taux de facilité de prêt marginal 5.75 %</div>")
    rows = instruments.parse_beac_policy(beac)
    assert len(rows) == 6 and rows[0]["rate"] == 4.5
    assert rows[0]["date"] == "2026-06-29" and rows[0]["date_kind"] == "decision"   # the latest decision

    bam = "var policy_rate_json_data = eval('[{x:1794783600000,y:2.250},{x:1794870000000,y:2.250}]');"
    ma = instruments.parse_bam_policy(bam)
    assert (ma["country"], ma["rate"], ma["date"], ma["confirmed_by"]) == ("MA", 2.25, "2026-11-17", "central bank")

    bct = "<p>Taux d'intérêt directeur au 16/11/2026: 7,00000 %</p><p>Taux moyen du marché monétaire (TMM)</p>"
    tn = instruments.parse_bct_policy(bct)
    assert (tn["country"], tn["country_name"], tn["rate"], tn["date"]) == ("TN", "Tunisia", 7.0, "2026-11-16")

    assert instruments.parse_bceao_policy("<p>nothing here</p>") == []
    assert instruments.parse_bct_policy("") is None


def test_a_union_rate_counts_as_confirmed_for_every_member():
    confirmed = {"rows": instruments.parse_bceao_policy(
        "Taux minimum de soumission : 3,00 % ... Effectifs depuis le 16 mars 2026")}
    signals = {"countries": {"SN": {"country_name": "Senegal", "observations": [
        {"metric_key": "policy_rate_pct", "value": 3.0, "as_of_period": "2026-03-16"}]}}}
    sn = next(r for r in instruments.policy_rates(signals, confirmed) if r["country"] == "SN")
    assert sn["confirmed_by"] == "central bank" and sn["source"] == "BCEAO" and "feed_disagreed" not in sn


def test_africa_api_is_asked_about_each_country_at_most_weekly(tmp_path, monkeypatch):
    import json
    import sys
    from datetime import datetime, timedelta, timezone

    import httpx
    sys.path.insert(0, "scripts")
    import refresh_current_macro_signals as r

    now = datetime.now(timezone.utc)
    stamp = lambda days: (now - timedelta(days=days)).isoformat().replace("+00:00", "Z")   # noqa: E731
    countries = {c.iso2.upper(): {"observations": [{"metric_key": "x", "value": 1}], "fetched_at": stamp(2)}
                 for c in r.COUNTRIES}
    stale = r.COUNTRIES[0].iso2.upper()
    countries[stale]["fetched_at"] = stamp(9)
    out = tmp_path / "signals.json"
    out.write_text(json.dumps({"generated_at": stamp(2), "countries": countries}))
    monkeypatch.setattr(r, "OUTPUT", out)
    monkeypatch.setattr(r, "REQUEST_INTERVAL_SECONDS", 0)
    monkeypatch.setenv("AFRICA_API_KEY", "test")
    calls = []

    class Client:
        def __init__(self, *a, **k): pass
        def __enter__(self): return self
        def __exit__(self, *a): pass
        def get(self, url):
            calls.append(url)
            return httpx.Response(429, request=httpx.Request("GET", url))      # the month's quota is spent

    monkeypatch.setattr(r.httpx, "Client", Client)
    assert r.main() == 0
    assert len(calls) == 1                                  # only the country last asked nine days ago
    saved = json.loads(out.read_text())
    assert saved["countries_kept_from_this_week"] == len(r.COUNTRIES) - 1
    assert saved["countries"][stale]["observations"]       # quota refusal keeps its earlier figures


def test_zambia_tenor_comes_from_the_field_name_not_the_typed_value():
    payload = {"data": [{"attributes": {"field_tbills_auction_date": "2026-11-12"}}],
               "included": [{"attributes": {"field_182_days_tenor": "273_days", "field_182_days_yield_rate": "9.1000"}},
                            {"attributes": {"field_273_days_tenor": "273_days", "field_273_days_yield_rate": "9.5000"}}]}
    zm = instruments.parse_boz_tbills(payload)
    assert [(r["tenor_days"], r["rate"]) for r in zm["rows"]] == [(182, 9.1), (273, 9.5)]


def test_a_source_that_refuses_is_reported_with_its_status_not_a_parser_error():
    import httpx
    from src.engines import instruments as I, markets
    client = httpx.Client(transport=httpx.MockTransport(lambda request: httpx.Response(403, text="Forbidden")))
    I.take_errors()
    I.take_refusals()
    out = I._safe("umoa", lambda: I.parse_umoa_list(markets._get(client, "https://www.umoatitres.org/fr/emissions/").text))
    assert out is None
    # A refusal is reported on its own: it is the source's to lift, and must not bury a real breakage.
    assert I.take_errors() == []
    assert I.take_refusals() == ["umoa: no answer (www.umoatitres.org/fr/emissions/: HTTP 403)"]


def test_a_block_page_with_status_200_is_a_refusal_not_a_json_error():
    import httpx
    from src.engines import instruments as I, markets
    page = "<html><head><title>Request Rejected</title></head><body>The requested URL was rejected.</body></html>"
    client = httpx.Client(transport=httpx.MockTransport(lambda request: httpx.Response(200, text=page, headers={"content-type": "text/html"})))
    I.take_errors()
    I.take_refusals()
    assert I._safe("sarb", lambda: I.parse_sarb_rates(I.json_or_refused(markets._get(client, I.SARB_RATES)))) is None
    assert I.take_errors() == []
    assert I.take_refusals() == ["sarb: answered with a block page (Request Rejected) instead of data"]


def test_a_redirect_that_never_resolves_and_a_real_404_are_told_apart():
    import httpx
    from src.engines import instruments as I, markets
    def handler(request):
        return httpx.Response(307) if "cbk" in request.url.host else httpx.Response(404)
    client = httpx.Client(transport=httpx.MockTransport(handler))
    I.take_errors()
    I.take_refusals()
    I._safe("cbk-cbr", lambda: I.parse_cbk_cbr(markets._get(client, "https://cbk.example/rate").text))
    I._safe("bog", lambda: I.parse_bog_tbills(markets._get(client, "https://bog.example/bills").text))
    assert I.take_refusals() == ["cbk-cbr: no answer (cbk.example/rate: HTTP 307)"]
    assert I.take_errors() == ["bog: no answer (bog.example/bills: HTTP 404)"]


def test_a_real_parser_error_keeps_its_own_message():
    from src.engines import instruments as I
    I.take_errors()
    I._safe("x", lambda: (_ for _ in ()).throw(ValueError("bad row")))
    assert I.take_errors() == ["x: ValueError: bad row"]


_CBK_STRIP = ("<html><body><h2>Key Rates</h2><table><tr><td>CBR</td><td>8.75 %</td><td>07 Oct 2026</td></tr>"
              "<tr><td>Deposit Rate</td><td>6.94 %</td><td>Oct 2026</td></tr>"
              "<tr><td>Savings Rate</td><td>3.25 %</td><td>Oct 2026</td></tr>"
              "<tr><td>Lending Rate</td><td>14.37 %</td><td>Oct 2026</td></tr></table></body></html>")


def test_kenya_policy_rate_is_read_from_the_rebuilt_sites_key_rates_strip():
    from src.engines import instruments as I
    r = I.parse_cbk_cbr(_CBK_STRIP)
    assert r and r["rate"] == 8.75 and r["date"] == "2026-10-07" and r["date_kind"] == "decision"


def test_kenya_weighted_average_rates_are_read_from_the_key_rates_strip():
    from src.engines import instruments as I
    rows = I.parse_cbk_deposits(_CBK_STRIP)
    assert {x["measure"]: x["rate"] for x in rows} == {"Deposit rate": 6.94, "Savings rate": 3.25, "Lending rate": 14.37}
    assert {x["period"] for x in rows} == {"2026-10"}
    assert I.parse_cbk_deposits("<html><body>nothing here</body></html>") == []


def test_runner_rows_fill_countries_the_primary_lacks_and_primary_wins_ties():
    ke = {"country": "KE", "rate": 8.75, "date": "2026-10-07", "source": "Central Bank of Kenya"}
    ng_old = {"country": "NG", "rate": 20.0, "date": "2026-01-01"}
    blocks = {"policy_rates": {"rows": [{"country": "NG", "rate": 23.0, "date": "2026-12-08"}]},
              instruments.RUNNER_POLICY: {"rows": [ke, ng_old]},
              "funds_deposits": {"deposits": [{"country": "NG", "rate": 1}]},
              instruments.RUNNER_DEPOSITS: {"deposits": [{"country": "MA", "rate": 2.7}, {"country": "NG", "rate": 9}]}}
    out = instruments.merge_runner_blocks(blocks)
    rates = {r["country"]: r for r in out["policy_rates"]["rows"]}
    assert rates["KE"]["rate"] == 8.75 and rates["KE"]["via"] == "runner"
    assert rates["NG"]["rate"] == 23.0 and "via" not in rates["NG"]
    assert sorted((d["country"], d["rate"]) for d in out["funds_deposits"]["deposits"]) == [("MA", 2.7), ("NG", 1)]
    assert instruments.merge_runner_blocks({"policy_rates": {"rows": []}}) == {"policy_rates": {"rows": []}}


def test_a_newer_runner_row_replaces_a_stale_primary_row():
    blocks = {"policy_rates": {"rows": [{"country": "MA", "rate": 2.5, "date": "2026-06-01"}]},
              instruments.RUNNER_POLICY: {"rows": [{"country": "MA", "rate": 2.25, "date": "2026-12-08"}]}}
    assert instruments.merge_runner_blocks(blocks)["policy_rates"]["rows"][0]["rate"] == 2.25


def test_namibia_reads_both_announcement_wordings():
    a = instruments.parse_bon_repo("Repo Rate Maintained at 7.00 Percent On the 7th and 8th of December 2026, the Monetary Policy Committee (MPC)")
    assert (a["rate"], a["date"], a["date_kind"]) == (7.0, "2026-12-08", "decision")
    b = instruments.parse_bon_repo("Repo Rate Reduced by 25 Basis Points to 6.75 Percent On the 8th of August 2026 the MPC")
    assert (b["rate"], b["date"]) == (6.75, "2026-08-08")


def test_south_africa_reads_the_statement_page_and_dates_it_from_the_previous_one():
    page = "<p>Current SARB Policy Rate (SPR) 7.25% Next due: 28 January 2027 Current Inflation Rate 5.2%</p>"
    prev = "<p>Current SARB Policy Rate (SPR) 7.25% Next due: 19 November 2026 Current Inflation Rate 4.4%</p>"
    za = instruments.parse_sarb_statement(page, prev)
    assert (za["country"], za["rate"], za["date"], za["date_kind"]) == ("ZA", 7.25, "2026-11-19", "decision")
    assert instruments.parse_sarb_statement(page)["date"] is None          # no previous page: the date is left out, not guessed
    assert instruments.parse_sarb_statement("<p>Page not found</p>") is None


def test_tanzania_reads_the_decision_from_the_monetary_policy_report():
    text = ("MPC Decision The Monetary Policy Committee (MPC) met on 7th October 2026 and decided to maintain Central\\nBank Rate (CBR) at 6.25 percent. "
            "The decision reflects").replace("\\n", "\n")
    tz = instruments.parse_bot_cbr(text)
    assert (tz["country"], tz["rate"], tz["date"], tz["date_kind"]) == ("TZ", 6.25, "2026-10-07", "decision")
    up = instruments.parse_bot_cbr("The MPC met on 9th July 2026 and decided to raise the Central Bank Rate (CBR) from 5.75 percent to 6.25 percent.")
    assert (up["rate"], up["date"]) == (6.25, "2026-07-09")
    assert instruments.parse_bot_cbr("no decision here") is None
    page = ('<a href="/Publications/Regular/Monetary policy report/sw/2026070908295110.pdf">a</a>'
            '<a href="/Publications/Regular/Monetary policy report/sw/2026101312511942.pdf">b</a>')
    assert instruments.newest_bot_report(page).endswith("2026101312511942.pdf")
    assert instruments.newest_bot_report("<p></p>") is None


def test_uganda_pdf_with_tenors_written_as_days():
    text = ("AUCTION DATE: WEDNESDAY 02-DEC-2026\nMATURITIES  91-DAYS 182-DAYS 364-DAYS\nMATURITY DATE 04-Mar-27 03-Jun-27 02-Dec-27\n"
            "CUT OFF PRICE 97.364 93.912 86.995\nANN. DISC RATE 10.573 12.209 13.041\nMONEY MKT YIELD 10.859 13.001 14.990\n")
    ug = instruments.parse_bou_pdf(text, {"url": "u", "date": "2026-12-02"})
    assert [(r["tenor_days"], r["rate"]) for r in ug["rows"]] == [(91, 10.573), (182, 12.209), (364, 13.041)]
