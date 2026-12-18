from datetime import date

from src.engines import ngx_week

TODAY = date(2026, 12, 15)

DAYS = ["2026-12-04", "2026-12-07", "2026-12-08", "2026-12-09", "2026-12-10", "2026-12-11", "2026-12-14"]


def _closes():
    series = {
        "JAIZBANK": [6.75, 6.9, 6.6, 6.4, 6.5, 7.15, 7.85],
        "FCMB": [12.65, 13, 12.7, 12.7, 12.95, 12.65, 12.5],
        "DANGCEM": [1323, 1323, 1323, 1323, 1190.7, 1190.7, 1190.7],
        "RECON": [10, 10, 10, 10, 10, 10, 100],                # a ten-for-one reconstruction print
    }
    pad = {f"PAD{i}": [1.0] * 7 for i in range(30)}          # enough symbols for a day to count as a full capture
    rows = []
    for sym, vals in {**series, **pad}.items():
        rows += [{"symbol": sym, "day": d, "close": v} for d, v in zip(DAYS, vals)]
    rows.append({"symbol": "JAIZBANK", "day": "2026-12-03", "close": 6.0})      # a one-symbol partial day
    return rows


def _quotes():
    q = lambda s, n, sec, cap: {"symbol": s, "name": n, "sector": sec, "mcap": cap, "mcap_usd": cap / 1500,    # noqa: E731
                                "stale": False, "security": "ordinary"}
    return [q("JAIZBANK", "Jaiz Bank", "Financials", 2.3e11), q("FCMB", "FCMB Group", "Financials", 2.5e11),
            q("DANGCEM", "Dangote Cement", "Industrials", 2.0e13), q("DANGSUGAR", "Dangote Sugar Refinery", "Consumer Goods", 5e11),
            q("RECON", "Reconstructed Co", "Financials", 1e11)] + [q(f"PAD{i}", f"Pad {i}", "Industrials", 1e10) for i in range(30)]


def _data():
    return {"closes": _closes(),
            "indices": [{"date": d, "level": 230000 - i * 1000} for i, d in enumerate(DAYS)],
            "deals": [
                {"id": "a", "announced": "2026-12-11", "deal_type": "acquisition", "headline": "Dangote raises stake in Jaiz Bank",
                 "target": "Jaiz Bank", "buyer": "Dangote", "seller": None, "sources": [{"url": "https://example.com/a", "publisher": "Nairametrics"}]},
                {"id": "b", "announced": "2026-12-09", "deal_type": "debt_financing", "headline": "FCMB lands a $40M IFC facility",
                 "target": "FCMB", "buyer": None, "seller": None, "sources": []},
                {"id": "c", "announced": "2026-12-10", "deal_type": "acquisition", "headline": "Dangote buys something",
                 "target": "Dangote", "buyer": None, "seller": None, "sources": []},
                {"id": "d", "announced": "2026-12-02", "deal_type": "acquisition", "headline": "Old deal before the window",
                 "target": "Jaiz Bank", "buyer": None, "seller": None, "sources": []}]}


def test_normalise_drops_generic_words_only():
    assert ngx_week.normalise("FCMB Group Plc") == "fcmb" and ngx_week.normalise("Jaiz Bank") == "jaiz bank"
    assert ngx_week.normalise("Sterling Financial Holdings Co.") != ngx_week.normalise("Sterling Oil")


def test_week_uses_the_last_five_full_trading_days_and_ignores_a_partial_day():
    w = ngx_week.build(_data(), _quotes(), TODAY)
    assert w["available"] and w["from"] == "2026-12-07" and w["to"] == "2026-12-14" and w["days"] == 5
    g = {x["symbol"]: x["weekly"] for x in w["gainers"] + w["losers"]}
    assert g["JAIZBANK"] == round(7.85 / 6.9 - 1, 6) and g["DANGCEM"] == round(1190.7 / 1323 - 1, 6)


def test_a_move_beyond_the_daily_limit_is_flagged_not_ranked():
    w = ngx_week.build(_data(), _quotes(), TODAY)
    assert [f["symbol"] for f in w["flagged"]] == ["RECON"]
    assert "RECON" not in {x["symbol"] for x in w["gainers"]}


def test_index_week_breadth_and_contribution():
    w = ngx_week.build(_data(), _quotes(), TODAY)
    assert w["asi"]["level"] == 224000 and round(w["asi"]["weekly"], 6) == round(224000 / 229000 - 1, 6)
    assert w["breadth"]["up"] >= 1 and w["breadth"]["down"] >= 1
    assert w["pulled_index_down"][0]["symbol"] == "DANGCEM"            # the biggest company's 10% fall dominates


def test_deals_attach_only_to_an_exact_single_listed_match_inside_the_window():
    w = ngx_week.build(_data(), _quotes(), TODAY)
    ids = {d["id"] for d in w["deals"]["listed"]}
    assert ids == {"a", "b"}                    # "Dangote" fits two listings and the old deal predates the window
    first = w["deals"]["listed"][0]
    assert first["id"] == "a" and first["listed"][0]["symbol"] == "JAIZBANK" and first["listed"][0]["role"] == "target"
    assert w["deals"]["this_week"] == 3


def test_summary_text_is_plain_has_sources_and_no_dashes():
    t = ngx_week.summary_text(ngx_week.build(_data(), _quotes(), TODAY))
    assert "Jaiz Bank" in t and "https://example.com/a" in t and "RECON" not in t.split("Check before quoting")[0]
    assert "—" not in t and "–" not in t


def test_too_little_history_gives_an_unavailable_result():
    assert ngx_week.build({"closes": [{"symbol": "X", "day": "2026-12-14", "close": 1}]}, [], TODAY)["available"] is False


def test_newest_close_too_old_withholds_the_review():
    w = ngx_week.build(_data(), _quotes(), date(2026, 12, 30))
    assert w["available"] is False and "too old" in w["reason"]


NSE_DAYS = ["2026-12-04", "2026-12-09", "2026-12-11", "2026-12-14"]            # the stored December history has gaps


def _nse(days):
    rows = []
    for i in range(40):
        rows += [{"symbol": f"K{i}", "day": d, "close": 10.0 + j} for j, d in enumerate(days)]
    quotes = [{"symbol": f"K{i}", "name": f"Kenya Co {i}", "sector": "Banking", "mcap": 1e10, "mcap_usd": 7.7e7,
               "stale": False, "security": "ordinary"} for i in range(40)]
    return {"closes": rows, "indices": [{"date": d, "level": 230 + j} for j, d in enumerate(days)], "deals": []}, quotes


def test_nairobi_week_uses_a_calendar_base_when_days_are_missing():
    data, quotes = _nse(NSE_DAYS)
    w = ngx_week.build(data, quotes, TODAY, market="nse")
    assert w["available"] and w["market"] == "nse" and w["from"] == "2026-12-04" and w["to"] == "2026-12-14" and w["days"] == 3
    assert w["asi"]["best_day"] is None             # a gap would make a "day" span several, so none is named
    t = ngx_week.summary_text(w)
    assert t.startswith("NSE week in review") and "NSE All Share Index" in t and "—" not in t


def test_nairobi_week_is_withheld_when_no_close_is_near_a_week_back():
    data, quotes = _nse(["2026-12-11", "2026-12-14"])
    w = ngx_week.build(data, quotes, TODAY, market="nse")
    assert w["available"] is False and "about a week" in w["reason"]


def test_nairobi_base_is_a_day_with_nearly_every_listing_not_a_partly_filled_one():
    data, quotes = _nse(["2026-12-04", "2026-12-11", "2026-12-14"])
    # 7 Dec was filled from another source and carries 30 of the 40 listings (75%).
    data["closes"] += [{"symbol": f"K{i}", "day": "2026-12-07", "close": 9.0} for i in range(30)]
    w = ngx_week.build(data, quotes, TODAY, market="nse")
    assert w["available"] and w["from"] == "2026-12-04"
    data["closes"] += [{"symbol": f"K{i}", "day": "2026-12-07", "close": 9.0} for i in range(30, 40)]
    assert ngx_week.build(data, quotes, TODAY, market="nse")["from"] == "2026-12-07"


def _with_index(data, days, skip=()):
    for j, d in enumerate(days):
        if d not in skip:
            data["closes"].append({"symbol": "^NASI", "day": d, "close": 230.0 + [0, 1, -2, 3][j % 4]})
    return data


def test_nairobi_best_and_worst_day_use_the_official_index_close_when_every_day_has_one():
    days = ["2026-12-07", "2026-12-08", "2026-12-09", "2026-12-10", "2026-12-11", "2026-12-14"]
    data, quotes = _nse(days)
    w = ngx_week.build(_with_index(data, days), quotes, TODAY, market="nse")
    assert w["available"] and w["from"] == "2026-12-07"
    a = w["asi"]
    assert a["best_day"] and a["worst_day"] and a["best_day"][1] > 0 > a["worst_day"][1]


def test_nairobi_best_and_worst_day_stay_blank_when_an_index_close_is_missing():
    days = ["2026-12-04", "2026-12-08", "2026-12-09", "2026-12-10", "2026-12-11", "2026-12-14"]
    data, quotes = _nse(days)
    w = ngx_week.build(_with_index(data, days, skip={"2026-12-10"}), quotes, TODAY, market="nse")
    assert w["available"] and w["asi"]["best_day"] is None and w["asi"]["worst_day"] is None


def test_percent_text_never_shows_a_negative_zero_and_deal_sources_prefer_the_publisher():
    assert ngx_week._p(-0.0003) == "0.0%" and ngx_week._p(0.000004, 2) == "0.00%" and ngx_week._p(0.0004, 2) == "+0.04%" and ngx_week._p(-0.0123) == "-1.2%"
    data = _data()
    data["deals"][1]["sources"] = [{"url": "https://news.google.com/rss/articles/abc", "publisher": "Google News"},
                                   {"url": "https://example.com/fcmb", "publisher": "Example"}]
    w = ngx_week.build(data, _quotes(), TODAY)
    fcmb = next(d for d in w["deals"]["listed"] if d["id"] == "b")
    assert fcmb["sources"][0]["url"] == "https://example.com/fcmb"


def test_official_index_closes_beat_snapshot_levels_filed_under_the_capture_day():
    days = ["2026-12-07", "2026-12-08", "2026-12-09", "2026-12-10", "2026-12-11", "2026-12-14"]
    data, quotes = _nse(days)
    data["indices"] = [{"date": "2026-12-04", "level": 100.0}, {"date": "2026-12-14", "level": 232.96}]      # a stale start level
    closes = {"2026-12-07": 233.37, "2026-12-08": 234.3, "2026-12-09": 234.05, "2026-12-10": 233.77, "2026-12-11": 234.52, "2026-12-14": 232.96}
    data["closes"] += [{"symbol": "^NASI", "day": d, "close": v} for d, v in closes.items()]
    w = ngx_week.build(data, quotes, TODAY, market="nse")
    assert round(w["asi"]["weekly"], 6) == round(232.96 / 233.37 - 1, 6)
    assert w["asi"]["best_day"][0] == "2026-12-08" and w["asi"]["worst_day"][0] == "2026-12-14"


def test_ngx_uses_its_official_index_closes_when_stored():
    data = _data()
    data["closes"] += [{"symbol": "^ASI", "day": d, "close": 200000.0 - 1000 * i} for i, d in enumerate(DAYS)]
    w = ngx_week.build(data, _quotes(), TODAY)
    assert round(w["asi"]["weekly"], 6) == round(194000 / 199000 - 1, 6)


def test_every_exchange_has_the_fields_the_builder_and_route_need():
    for key, cfg in ngx_week.MARKETS.items():
        assert {"label", "name", "country", "adjective", "index", "calendar"} <= set(cfg), key
    assert {"ngx", "nse", "jse", "egx", "bvc", "brvm", "bvmt", "sem", "gse"} == set(ngx_week.MARKETS)


def test_quote_based_exchange_measures_a_calendar_week_and_says_where_its_prices_come_from():
    days = ["2026-12-07", "2026-12-08", "2026-12-09", "2026-12-10", "2026-12-11", "2026-12-14", "2026-12-15"]
    rows = []
    for i in range(30):
        rows += [{"symbol": f"E{i}", "day": d, "close": 10.0 + i * 0.1 + j * (0.1 if i % 2 else -0.1)} for j, d in enumerate(days)]
    quotes = [{"symbol": f"E{i}", "name": f"Egypt Co {i}", "sector": "Financials", "mcap": 1e9, "mcap_usd": 2e7,
               "stale": False, "security": "ordinary"} for i in range(30)]
    data = {"closes": rows, "indices": [{"date": d, "level": 50000 + j * 10} for j, d in enumerate(days)], "deals": []}
    w = ngx_week.build(data, quotes, date(2026, 12, 16), market="egx")
    assert w["available"] and w["market"] == "egx" and w["from"] == "2026-12-08" and w["to"] == "2026-12-15"
    assert "last traded price" in w["note"] and w["breadth"]["up"] == 15 and w["breadth"]["down"] == 15
    assert ngx_week.summary_text(w).startswith("EGX week in review") and "EGX 30" in ngx_week.summary_text(w)


def test_quote_based_exchange_leaves_out_a_symbol_with_no_close_on_the_newest_day():
    days = ["2026-12-08", "2026-12-15"]
    rows = [{"symbol": f"E{i}", "day": d, "close": 10.0 + j} for i in range(30) for j, d in enumerate(days)]
    rows.append({"symbol": "STALE", "day": "2026-12-08", "close": 5.0})
    quotes = [{"symbol": f"E{i}", "name": f"Co {i}", "sector": "Financials", "mcap": 1e9, "mcap_usd": 2e7, "stale": False,
               "security": "ordinary"} for i in range(30)]
    quotes.append({"symbol": "STALE", "name": "Stale Co", "sector": "Financials", "mcap": 1e9, "mcap_usd": 2e7, "stale": False,
                   "security": "ordinary"})
    w = ngx_week.build({"closes": rows, "indices": [], "deals": []}, quotes, date(2026, 12, 16), market="gse")
    assert w["available"] and w["breadth"]["up"] + w["breadth"]["down"] + w["breadth"]["flat"] == 30


def _egx_data(index_days, estimated=False):
    days = ["2026-12-08", "2026-12-09", "2026-12-10", "2026-12-11", "2026-12-14", "2026-12-15"]
    rows = [{"symbol": f"E{i}", "day": d, "close": 10.0 + j} for i in range(30) for j, d in enumerate(days)]
    quotes = [{"symbol": f"E{i}", "name": f"Co {i}", "sector": "Financials", "mcap": 1e9, "mcap_usd": 2e7, "stale": False,
               "security": "ordinary"} for i in range(30)]
    quotes += [{"symbol": f"X{i}", "name": f"Untraded {i}", "sector": "Financials", "mcap": 1e9, "mcap_usd": 2e7, "stale": False,
                "security": "ordinary"} for i in range(5)]
    idx = [{"date": d, "level": 100.0 + j, "source": "Estimated from constituent prices" if estimated else "Yahoo Finance",
            "estimated": estimated} for j, d in enumerate(index_days)]
    return {"closes": rows, "indices": idx, "deals": []}, quotes


def test_quote_based_exchange_names_best_and_worst_day_only_with_a_level_for_every_day():
    days = ["2026-12-08", "2026-12-09", "2026-12-10", "2026-12-11", "2026-12-14", "2026-12-15"]
    data, quotes = _egx_data(days)
    a = ngx_week.build(data, quotes, date(2026, 12, 16), market="egx")["asi"]
    assert a["best_day"] and a["worst_day"] and a["source"] == "Yahoo Finance" and a["estimated"] is False
    data, quotes = _egx_data([d for d in days if d != "2026-12-10"])
    assert ngx_week.build(data, quotes, date(2026, 12, 16), market="egx")["asi"]["best_day"] is None


def test_estimated_index_and_partial_coverage_are_stated_in_the_week_and_its_recap():
    days = ["2026-12-08", "2026-12-09", "2026-12-10", "2026-12-11", "2026-12-14", "2026-12-15"]
    data, quotes = _egx_data(days, estimated=True)
    w = ngx_week.build(data, quotes, date(2026, 12, 16), market="gse")
    assert w["asi"]["estimated"] is True and w["coverage"] == {"measured": 30, "listed": 35}
    t = ngx_week.summary_text(w)
    assert "estimated from constituent prices" in t and "30 of 35 listed companies measured" in t


def test_regional_exchange_reads_deals_from_every_member_country():
    assert set(ngx_week.MARKETS["brvm"]["country"].split(",")) == {"CI", "SN", "ML", "BF", "BJ", "NE", "TG", "GW"}


def test_abbreviations_and_former_names_match_the_listed_company():
    full = ngx_week.normalise("Critical Minerals Financing")
    for name in ("CMFC", "CMFC Plc", "Critical Minerals Financing Corporation Plc", "Deap Capital", "Deap Capital Management & Trust Plc"):
        assert ngx_week.normalise(name) == full
    assert ngx_week.normalise("Critical Minerals Fund") != full


def test_deal_naming_cmfc_links_to_the_listed_company():
    listed = [{"symbol": "DEAPCAP", "name": "Critical Minerals Financing"}, {"symbol": "FCMB", "name": "FCMB Group"}]
    deals = [{"id": "a", "buyer": "Banklink Africa", "target": "CMFC"}, {"id": "b", "target": "Other Co"}]
    linked = ngx_week.link_deals(deals, listed)
    assert [d["id"] for d in linked] == ["a"]
    assert linked[0]["listed"] == [{"role": "target", "symbol": "DEAPCAP", "name": "Critical Minerals Financing"}]


def test_a_listed_companys_deal_abroad_is_linked_and_counted_apart():
    deals = [
        {"id": "home", "announced": "2026-12-10", "country": "NG", "target": "Jaiz Bank", "sources": []},
        {"id": "abroad", "announced": "2026-12-11", "country": "TZ", "buyer": "CMFC", "target": "Gold Mine Ltd", "sources": []},
        {"id": "other", "announced": "2026-12-11", "country": "TZ", "target": "Nobody Plc", "sources": []},
        {"id": "nocountry", "announced": "2026-12-12", "country": None, "target": "Jaiz Bank", "sources": []},
    ]
    quotes = _quotes() + [{"symbol": "DEAPCAP", "name": "Critical Minerals Financing", "sector": "Financials", "mcap": 1e11,
                           "mcap_usd": 1e11 / 1500, "stale": False, "security": "ordinary"}]
    closes = _closes() + [{"symbol": "DEAPCAP", "day": d, "close": 1.0 + i / 10} for i, d in enumerate(DAYS)]
    week = ngx_week.build({"closes": closes, "indices": [], "deals": deals}, quotes, today=TODAY)
    d = week["deals"]
    assert d["this_week"] == 1 and d["linked_count"] == 1 and d["linked_elsewhere"] == 2
    assert {x["id"] for x in d["listed"]} == {"home", "abroad", "nocountry"}


def test_deals_without_a_country_field_count_as_home():
    deals = [{"id": "old", "announced": "2026-12-10", "target": "Jaiz Bank", "sources": []}]
    week = ngx_week.build({"closes": _closes(), "indices": [], "deals": deals}, _quotes(), today=TODAY)
    assert week["deals"]["this_week"] == 1 and week["deals"]["linked_elsewhere"] == 0


def test_a_mandate_links_to_the_listed_company_that_is_its_arranger():
    listed = [{"symbol": "DEAPCAP", "name": "Critical Minerals Financing"}]
    deals = [{"id": "m", "arranger": "CMFC", "target": "Tanzanian gold project", "country": "TZ"}]
    linked = ngx_week.link_deals(deals, listed)
    assert linked and linked[0]["listed"][0]["role"] == "arranger" and linked[0]["listed"][0]["symbol"] == "DEAPCAP"
