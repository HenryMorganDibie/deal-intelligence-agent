"""Tests for deterministic research planning, evidence conflicts, and evaluation metrics."""
from src.engines.research_quality import (
    benchmark_metrics, build_query_plan, detect_evidence_conflicts, research_limitations,
)


def test_query_plan_uses_distinct_company_and_primary_source_queries():
    plan = build_query_plan(
        "What funding did Acme raise in Kenya?",
        {"companies": ["Acme"], "countries": ["Kenya"], "deal_types": ["equity_funding"]},
        "Kenya Acme funding",
    )
    assert len(plan) >= 3
    assert len({q.lower() for q in plan}) == len(plan)
    assert any("investor relations" in q for q in plan)
    assert any(q.startswith("Kenya (") for q in plan)


def test_amount_conflicts_are_flagged_for_named_company_only():
    items = [
        {"n": 1, "title": "Acme raises $20 million", "text": "Acme funding round", "url": "https://a.test"},
        {"n": 2, "title": "Acme funding round at $25 million", "text": "Acme raised funds", "url": "https://b.test"},
        {"n": 3, "title": "OtherCo raises $99 million", "text": "OtherCo round", "url": "https://c.test"},
    ]
    conflicts = detect_evidence_conflicts(items, ["Acme"])
    assert len(conflicts) == 1
    assert conflicts[0]["currency"] == "USD"
    assert len(conflicts[0]["values"]) == 2
    assert detect_evidence_conflicts(items, []) == []


def test_same_reported_amount_is_not_a_conflict():
    items = [
        {"n": 1, "title": "Acme raises $20 million", "text": "Acme funding"},
        {"n": 2, "title": "Acme raised $20 million", "text": "Acme financing"},
    ]
    assert detect_evidence_conflicts(items, ["Acme"]) == []


def test_research_limitations_disclose_unknown_dates_and_bounded_coverage():
    notes = research_limitations({"since": "2026-01-01"}, [{"url": "https://x.test", "date": None}], [])
    assert any("unknown date" in note for note in notes)
    assert any("bounded sample" in note for note in notes)


def test_benchmark_metrics_are_reproducible():
    metrics = benchmark_metrics(["a", "b"], ["a", "c"], [True, False])
    assert metrics["retrieval_precision"] == 0.5
    assert metrics["retrieval_recall"] == 0.5
    assert metrics["claim_support_rate"] == 0.5



def test_research_result_exposes_limits_and_query_plan_without_live_news():
    from src.engines.research import research

    result = research("What happened to Acme?", live_news=True, news=lambda query, country: [])
    assert result["query_plan"]
    assert result["limitations"]
    assert "bounded sample" in " ".join(result["limitations"])
    assert result["conflicts"] == []



def test_single_article_with_raise_and_valuation_is_not_treated_as_source_conflict():
    items = [
        {"n": 1, "title": "Acme raises $20 million at a $100 million valuation", "text": "Acme financing"},
        {"n": 2, "title": "Acme raises $20 million", "text": "Acme funding"},
    ]
    assert detect_evidence_conflicts(items, ["Acme"]) == []



def test_query_plan_expands_iso_country_codes_to_names():
    plan = build_query_plan(
        "Funding activity in Kenya",
        {"companies": [], "countries": ["KE"], "deal_types": ["equity_funding"]},
        "Kenya funding",
    )
    assert any("Kenya" in query for query in plan)



def test_company_research_uses_structured_transaction_and_valuation_context():
    from src.engines.research import retrieve

    deals = [{
        "id": "acme-raise-1",
        "deal_type": "equity_funding",
        "stage": "announced",
        "round": "Series A",
        "target": "Acme",
        "buyer": "Example Capital",
        "seller": None,
        "investors": ["Example Capital"],
        "amount_usd": 20_000_000,
        "reported_valuation_usd": 100_000_000,
        "implied_valuation_usd": None,
        "stake_pct": None,
        "sector": "fintech",
        "country": "KE",
        "countries": ["KE"],
        "announced": "2025-03-01",
        "headline": "Acme raises $20 million in Series A",
        "sources": [{"url": "https://example.com/acme", "publisher": "Example News"}],
        "verification": "single source",
        "independent_stories": 1,
    }]
    _, items = retrieve("Acme funding history", deals=deals, live_news=False)
    kinds = {item["kind"] for item in items}
    assert "company_activity" in kinds
    assert "valuation_context" in kinds



def test_company_research_gap_detection_and_single_follow_up_query():
    from src.engines.research_quality import identify_research_gaps, build_follow_up_query

    parsed = {"companies": ["Acme"], "deal_types": []}
    gaps = identify_research_gaps(parsed, [])
    assert gaps[0] == "equity funding and investors"
    assert build_follow_up_query(parsed, gaps) == (
        '"Acme" equity funding and investors official announcement investor relations'
    )
    assert identify_research_gaps({"companies": []}, []) == []
    assert build_follow_up_query({"companies": []}, gaps) is None


def test_research_runs_one_bounded_adaptive_web_follow_up_for_company_gaps(monkeypatch):
    import src.engines.research as research_mod

    rss_calls = []
    web_calls = []

    def news(query, country):
        rss_calls.append(query)
        return []

    def web_search(query, parsed, client=None, max_results=10):
        web_calls.append((query, max_results))
        return [{
            "title": "Acme announces Series A funding and new investors",
            "text": "Acme announced a Series A funding round with two new investors.",
            "snippet": "Acme announced a Series A funding round with two new investors.",
            "url": "https://publisher.example/acme-series-a",
            "source": "publisher.example",
            "date": "2026-11-20",
        }]

    monkeypatch.setattr(research_mod, "web_search", web_search)
    monkeypatch.setattr(
        research_mod, "_fetch_article_content",
        lambda item: {
            **item,
            "content_status": "article_text_retrieved",
            "content_text": "Acme announced a Series A funding round with two new investors.",
            "content_url": item["url"],
        },
    )

    result = research_mod.research("Acme company profile", live_news=True, news=news)
    parsed = result["parsed"]
    assert 1 <= len(rss_calls) <= 4
    assert len(web_calls) == 1
    assert web_calls[0][1] == 6
    assert "Acme" in web_calls[0][0]
    assert "equity funding and investors" in web_calls[0][0]
    assert parsed["follow_up_attempted"] is True
    assert parsed["follow_up_succeeded"] is True
    assert parsed["follow_up_results"] == 1
    assert parsed["query_execution"]["follow_up_queries"] == 1
    assert parsed["query_execution"]["web_searches"] == 1
    assert parsed["query_execution"]["rss_planned_queries"] == len(rss_calls)
    assert "equity funding and investors" not in parsed["research_gaps"]
    follow_up_items = [item for item in result["evidence"] if item.get("search_phase") == "adaptive_follow_up"]
    assert len(follow_up_items) == 1
    assert follow_up_items[0]["content_status"] == "article_text_retrieved"
    assert "two new investors" in follow_up_items[0]["text"]


def test_company_aliases_are_resolved_read_only(monkeypatch):
    from src.engines import entity_resolver
    from src.engines.research import _resolve_company_aliases

    monkeypatch.setattr(entity_resolver, "resolve_entity", lambda name: {
        "canonical_name": "Acme Holdings",
        "aliases": ["Acme", "Acme Group"],
    })
    aliases = _resolve_company_aliases({"companies": ["Acme"]})
    assert aliases == {"Acme": ["Acme Holdings", "Acme Group"]}


def test_non_company_research_never_spends_follow_up_search_budget():
    from src.engines.research import research

    calls = []
    result = research(
        "What is the outlook for Kenya?",
        live_news=True,
        news=lambda query, country: calls.append(query) or [],
    )
    assert result["parsed"]["follow_up_attempted"] is False
    assert len(calls) <= 4


def test_bare_lowercase_company_name_is_parsed_for_company_research():
    from src.engines.research import parse_question

    parsed = parse_question("niteon")
    assert parsed["companies"] == ["niteon"]
    assert parse_question("funding")["companies"] == []


def test_bare_lowercase_company_query_triggers_adaptive_follow_up(monkeypatch):
    import src.engines.research as research_mod

    rss_calls = []
    web_calls = []

    def news(query, country):
        rss_calls.append(query)
        return []

    def web_search(query, parsed, client=None, max_results=10):
        web_calls.append((query, max_results))
        return [{
            "title": "Niteon secures new investment",
            "text": "Niteon announced a new investment round.",
            "snippet": "Niteon announced a new investment round.",
            "url": "https://publisher.example/niteon-investment",
            "source": "publisher.example",
            "date": "2026-11-20",
        }]

    monkeypatch.setattr(research_mod, "web_search", web_search)
    monkeypatch.setattr(
        research_mod, "_fetch_article_content",
        lambda item: {
            **item,
            "content_status": "snippet_only",
            "content_text": None,
        },
    )

    result = research_mod.research("niteon", live_news=True, news=news)
    parsed = result["parsed"]
    assert parsed["companies"] == ["niteon"]
    assert len(rss_calls) >= 1
    assert len(web_calls) == 1
    assert web_calls[0][1] == 6
    assert parsed["follow_up_attempted"] is True
    assert parsed["follow_up_succeeded"] is True
    assert parsed["follow_up_results"] == 1
    assert any("Adaptive follow-up search ran" in note for note in result["limitations"])
