from datetime import date

from scripts.corporate_of_week import build, company_universe, matched_events, score_deal, select_company


def test_matching_event_requires_company_name_in_headline():
    events = [
        {"headline": "Acme raises a new round", "rule_score": 0.9},
        {"headline": "A new round raises hopes for the sector", "rule_score": 1.0},
    ]
    assert len(matched_events("Acme", events)) == 1


def test_single_source_is_not_described_as_corroborated():
    deal = {
        "target": "Acme",
        "headline": "Acme raises $10m",
        "deal_type": "equity_funding",
        "announced": "2026-10-15",
        "amount_usd": 10_000_000,
        "independent_stories": 1,
        "sources": [{"title": "Acme raises $10m", "url": "https://example.com/story"}],
    }
    score, reasons = score_deal(deal, [], date(2026, 10, 18))
    assert score > 0
    assert any("Only one source link directly matches" in reason for reason in reasons)
    assert not any("Corroborated by" in reason for reason in reasons)


def test_selects_company_using_recent_source_linked_transaction_and_rationale():
    deals = [
        {
            "target": "Acme Holdings",
            "deal_type": "equity_funding",
            "announced": "2026-10-15",
            "amount_usd": 20_000_000,
            "country": "NG",
            "sector": "fintech",
            "headline": "Acme Holdings raises $20m",
            "independent_stories": 2,
            "sources": [
                {"publisher": "News A", "title": "Acme Holdings raises $20m", "url": "https://example.com/a", "date": "2026-10-15"},
                {"publisher": "News B", "title": "Acme Holdings raises $20m funding", "url": "https://example.com/b", "date": "2026-10-15"},
            ],
        },
        {
            "target": "Generic",
            "deal_type": "acquisition",
            "announced": "2026-10-16",
            "sources": [{"url": "https://example.com/generic"}],
        },
    ]
    events = [
        {"headline": "Acme Holdings faces new regulatory action", "day": "2026-10-16", "rule_score": 0.9,
         "url": "https://example.com/event", "publisher": "Regulator"},
    ]
    result = select_company(deals, events, date(2026, 10, 12), date(2026, 10, 18))
    assert result["company"] == "Acme Holdings"
    assert result["score"] > 0
    assert result["related_events"] == 1
    assert len(result["sources"]) == 1
    assert result["sources"][0]["kind"] == "corporate_event"
    assert result["headline"] == "Acme Holdings faces new regulatory action"
    assert not any("Corroborated by" in reason for reason in result["reasons"])


def test_broader_company_coverage_is_not_counted_as_deal_corroboration():
    deal = {
        "target": "Kenya Airways",
        "headline": "Kenya Airways secures $350m state loan to shore up finances",
        "deal_type": "debt_financing",
        "announced": "2026-10-12",
        "independent_stories": 5,
        "sources": [
            {"title": "Kenya Airways secures $350m state loan to shore up finances", "url": "https://example.com/direct"},
            {"title": "Kenya Airways Secures $1.3 Billion State Rescue Through New Funding and Debt Conversion", "url": "https://example.com/related"},
        ],
    }
    _, reasons = score_deal(deal, [], date(2026, 10, 18))
    assert any("Only one source link directly matches" in reason for reason in reasons)
    assert not any("Corroborated by 5 independent stories" in reason for reason in reasons)



def test_shortlist_uses_distinct_non_transaction_events_and_newest_first():
    deals = []
    events = []
    for index in range(6):
        company = f"Company {index}"
        announced = f"2026-10-{12 + index:02d}"
        deals.append({
            "target": company,
            "deal_type": "equity_funding",
            "announced": announced,
            "headline": f"{company} raises new funding",
            "sources": [{"url": f"https://example.com/deal/{index}"}],
        })
        events.append({
            "headline": f"{company} appoints new chief executive",
            "day": announced,
            "signal_type": "leadership_change",
            "rule_score": 0.9,
            "credibility": 0.8,
            "publisher": "Business News",
            "url": f"https://example.com/event/{index}",
            "country": "NG",
            "sector": "fintech",
        })
    events.append({
        "headline": "Company 5 raises new funding",
        "day": "2026-10-18",
        "signal_type": "m_and_a_activity",
        "rule_score": 1.0,
        "url": "https://example.com/deal/5",
    })
    result = select_company(deals, events, date(2026, 10, 12), date(2026, 10, 18))
    companies = result["companies"]
    assert len(companies) == 5
    dates = [row["announced"] for row in companies]
    assert dates == sorted(dates, reverse=True)
    assert companies[0]["company"] == "Company 5"
    assert companies[0]["headline"] == "Company 5 appoints new chief executive"
    assert companies[0]["sources"][0]["kind"] == "corporate_event"
    assert result["company"] == companies[0]["company"]


def test_refuses_to_fill_corporate_week_with_only_transaction_posts():
    deals = [{
        "target": "Acme",
        "headline": "Acme raises $10m",
        "announced": "2026-10-15",
        "sources": [{"url": "https://example.com/deal"}],
    }]
    events = [{
        "headline": "Acme raises $10m",
        "day": "2026-10-15",
        "signal_type": "ma_activity",
        "rule_score": 1.0,
        "url": "https://example.com/deal",
    }]
    try:
        select_company(deals, events, date(2026, 10, 12), date(2026, 10, 18))
    except RuntimeError as exc:
        assert "non-transaction corporate event" in str(exc)
    else:
        raise AssertionError("Corporate of the Week should not reuse a transaction post")



def test_build_searches_historical_company_universe_not_only_recent_deals(monkeypatch, tmp_path):
    calls = []

    def fake_request_json(url):
        calls.append(url)
        if "/api/deals?" in url:
            assert "since=" not in url
            return {
                "total_matching": 1,
                "deals": [{
                    "target": "Historical Company",
                    "headline": "Historical Company raised funding last year",
                    "announced": "2025-06-01",
                    "deal_type": "equity_funding",
                    "sources": [{"url": "https://example.com/old-deal"}],
                }],
            }
        if "/api/events?" in url:
            return {
                "events": [{
                    "headline": "Historical Company appoints a new chief executive",
                    "day": "2026-10-17",
                    "signal_type": "leadership_change",
                    "rule_score": 0.9,
                    "credibility": 0.8,
                    "publisher": "Business News",
                    "url": "https://example.com/new-ceo",
                    "country": "NG",
                }]
            }
        raise AssertionError(f"Unexpected API URL: {url}")

    monkeypatch.setattr("scripts.corporate_of_week.request_json", fake_request_json)
    selected = build("https://example.test", tmp_path / "corporate.json", today=date(2026, 10, 19))

    assert selected["company"] == "Historical Company"
    assert selected["headline"] == "Historical Company appoints a new chief executive"
    assert any("/api/deals?limit=100&offset=0" in url for url in calls)


def test_non_corporate_transaction_and_sports_headlines_are_excluded():
    from scripts.corporate_of_week import NON_CORPORATE_HEADLINE, GENERIC_TARGETS

    assert "une" in GENERIC_TARGETS
    assert NON_CORPORATE_HEADLINE.search("Botswana nears agreement to increase stake in De Beers as Anglo American advances exit plans")
    assert NON_CORPORATE_HEADLINE.search("Real Madrid réclame la démission du président de la Liga")
    assert not NON_CORPORATE_HEADLINE.search("Company appoints a new chief executive")


def test_headline_words_places_institutions_and_foreign_buyers_are_not_companies():
    deals = [{"target": name, "headline": f"{name} deal", "deal_type": "acquisition", "announced": "2026-01-01"}
             for name in ("Team", "Team", "Woman", "Woman", "Kenya", "Kenya", "NGX", "IFC", "Birr", "Birr", "U.S", "U.S",
                          "Stock Exchange", "Geregu Power")]
    deals.append({"target": "Startup", "buyer": "Meta", "headline": "Meta buys Startup", "deal_type": "acquisition",
                  "announced": "2026-01-01"})
    events = [
        {"headline": "Kano ACF chair resigns, three-member interim leadership team appointed", "day": "2026-10-25"},
        {"headline": "Nigeria's Richest Woman Releases Statement", "day": "2026-10-22"},
        {"headline": "NGX fines 15 companies N123.17 million for late filings", "day": "2026-10-21"},
        {"headline": "Meta Hit With Record $25bn Fine Over Facebook Data Privacy Violations", "day": "2026-10-22"},
        {"headline": "Fitch outlines impact of Indonesia downgrade by MSCI", "day": "2026-10-23"},
        {"headline": "Geregu Power signs Siemens transformer deal after sharp revenue decline", "day": "2026-10-24"},
    ]
    events = [{**e, "signal_type": "regulatory_action", "rule_score": 0.9, "url": f"https://example.com/{i}",
               "publisher": "News", "country": "NG"} for i, e in enumerate(events)]
    result = select_company(deals, events, date(2026, 10, 19), date(2026, 10, 25))
    assert [row["company"] for row in result["companies"]] == ["Geregu Power"]


def test_universe_takes_the_company_not_the_headline_and_skips_misspelt_institutions():
    events = [
        {"headline": "Yewande Olagbende Joins Solad Power Group Board of Directors"},
        {"headline": "Word Bank backs infrastructure fund to help Kenya ease debt pressure"},
    ]
    universe = company_universe([], [e["headline"] for e in events], events)
    names = set(universe.values())
    assert "Solad Power Group" in names
    assert not any("Olagbende" in n for n in names)
    assert "Word Bank" not in names


def _card(company, titles, *, country="KE", sector="banking", signal="distressed_asset", day="2026-12-14",
          stories=1, score=50.0):
    return {"company": company, "country": country, "sector": sector, "deal_type": signal, "announced": day,
            "independent_stories": stories, "related_events": stories, "score": score,
            "sources": [{"title": t, "url": f"https://example.com/{company}/{i}"} for i, t in enumerate(titles)]}


def test_company_named_only_as_a_comparison_is_not_the_subject():
    from scripts.corporate_of_week import matched_events
    events = [{"headline": "Ten years after Chase Bank, another bank placed under receivership"}]
    assert matched_events("Chase Bank", events) == []
    assert len(matched_events("Chase Bank", [{"headline": "Chase Bank creditors approve payout plan"}])) == 1


def test_headline_fragments_and_bare_descriptors_are_not_companies():
    from scripts.corporate_of_week import is_fragment_name
    assert is_fragment_name("CBK Places Kenyan Bank")
    assert is_fragment_name("Kenyan Bank")
    assert not is_fragment_name("ABC Bank")
    assert not is_fragment_name("Kenya Power")


def test_one_event_reported_under_several_names_becomes_one_card():
    from scripts.corporate_of_week import merge_same_story
    rows = [
        _card("ABC Bank", ["CBK Places ABC Bank Under Receivership", "Kenya's ABC Bank placed in receivership"], stories=7),
        _card("Kenya's ABC First Bank", ["Kenya's ABC First Bank to Be Put Into Receivership in a Decade"]),
        _card("Kenya Power", ["Advocate asks CAK to probe Kenya Power's electricity credit plan"],
              sector="energy", signal="regulatory_action", stories=1, score=58.0),
    ]
    out = merge_same_story(rows)
    assert [r["company"] for r in out] == ["Kenya Power", "ABC Bank"] or [r["company"] for r in out] == ["ABC Bank", "Kenya Power"]
    abc = next(r for r in out if r["company"] == "ABC Bank")
    assert len(abc["sources"]) == 3               # the absorbed card's source link is kept


def test_different_events_in_one_sector_stay_separate():
    from scripts.corporate_of_week import merge_same_story
    rows = [
        _card("Alpha Bank", ["Alpha Bank fined over anti-money laundering failures"], signal="regulatory_action"),
        _card("Beta Bank", ["Beta Bank names new chief executive"], signal="regulatory_action"),
    ]
    assert len(merge_same_story(rows)) == 2


def test_long_source_titles_are_cut_at_a_word():
    from scripts.corporate_of_week import tidy_title
    long = "Inside ABC Bank's Collapse: " + "word " * 60
    out = tidy_title(long)
    assert out.endswith("...") and len(out) <= 154 and not out[:-3].endswith("wor")
    assert tidy_title("Short title") == "Short title"


def test_a_news_publisher_is_preferred_over_a_social_post_as_the_featured_story():
    events = [
        {"headline": "Acme Holdings: long social post about the receivership", "day": "2026-10-16", "rule_score": 0.95,
         "credibility": 0.9, "url": "https://linkedin.example/p", "publisher": "LinkedIn", "signal_type": "regulatory_action"},
        {"headline": "Acme Holdings fined by regulator", "day": "2026-10-15", "rule_score": 0.8,
         "credibility": 0.7, "url": "https://news.example/a", "publisher": "News A", "signal_type": "regulatory_action"},
    ]
    deals = [{"target": "Acme Holdings", "deal_type": "equity_funding", "announced": "2026-01-01", "headline": "x",
              "sources": []}]
    out = select_company(deals, events, date(2026, 10, 12), date(2026, 10, 18))
    assert out["headline"] == "Acme Holdings fined by regulator"
