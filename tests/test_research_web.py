"""Open-web evidence for research and the Gemini provider."""
import httpx

from src.agents import signal_agent as sa
from src.engines import research


def _client(handler):
    return httpx.Client(transport=httpx.MockTransport(handler))


def test_web_search_returns_pages_with_their_own_urls(monkeypatch):
    monkeypatch.setenv("TAVILY_API_KEY", "test")
    seen = {}

    def handler(request):
        seen["body"] = request.read().decode()
        return httpx.Response(200, json={"results": [
            {"url": "https://moniepoint.com/news/series-c", "title": "Moniepoint raises", "content": "x" * 60,
             "published_date": "2026-10-02T00:00:00Z"},
            {"url": "http://insecure.example/a", "title": "t", "content": "y" * 60},
            {"url": "https://short.example/a", "title": "t", "content": "too short"}]})

    out = research.web_search("Moniepoint funding", {"countries": ["NG"], "since": "2026-01-01"}, _client(handler))
    assert [o["url"] for o in out] == ["https://moniepoint.com/news/series-c"]
    assert out[0]["source"] == "moniepoint.com" and out[0]["date"] == "2026-10-02"
    assert "Nigeria" in seen["body"] and "2026-01-01" in seen["body"]


def test_web_search_is_skipped_without_a_key_and_survives_failures(monkeypatch):
    monkeypatch.delenv("TAVILY_API_KEY", raising=False)
    assert research.web_search("q", {}) == []
    monkeypatch.setenv("TAVILY_API_KEY", "test")
    assert research.web_search("q", {}, _client(lambda r: httpx.Response(432, json={}))) == []


def test_gemini_falls_through_busy_models(monkeypatch):
    monkeypatch.setattr(sa, "GEMINI_MODELS", ["busy", "good"])
    calls = []

    def handler(request):
        model = __import__("json").loads(request.read())["model"]
        calls.append(model)
        if model == "busy":
            return httpx.Response(503, json={"error": {"message": "high demand"}})
        return httpx.Response(200, json={"choices": [{"message": {"content": "answer [1]"}}]})

    client = httpx.Client(transport=httpx.MockTransport(handler), base_url="https://example.test")
    assert sa._call_llm_uncached(client, "gemini", "s", "u", 100) == "answer [1]"
    assert calls == ["busy", "good"] and sa._last_model["gemini"] == "good"



def test_company_web_search_is_company_first_and_filters_unrelated_results(monkeypatch):
    monkeypatch.setenv("TAVILY_API_KEY", "test")
    seen = {}

    def handler(request):
        import json
        body = json.loads(request.read())
        seen["query"] = body["query"]
        return httpx.Response(200, json={"results": [
            {"url": "https://disruptafrica.com/niteon-growth", "title": "Niteon expands trade platform",
             "content": "Niteon reported growth in its African trade platform " * 4},
            {"url": "https://example.com/opec", "title": "OPEC outlook",
             "content": "Oil producers discussed market outlook and supply " * 5},
            {"url": "https://example.com/another", "title": "Niteon competitor raises funding",
             "content": "A different company in the same sector raised funding " * 4},
        ]})

    out = research.web_search("Niteon company profile", {"companies": ["Niteon"]}, _client(handler))
    assert len(out) == 1
    assert "niteon" in out[0]["title"].casefold()
    assert '"Niteon"' in seen["query"]
    assert "funding" in seen["query"]


def test_company_evidence_match_requires_complete_entity_name():
    match = research._company_evidence_match
    assert match({"title": "Niteon announces new logistics hub"}, ["Niteon"])
    assert match({"title": "Niteon Capital wins accelerator award"}, ["Niteon"])
    assert not match({"title": "OPEC outlook for African markets"}, ["Niteon"])
    assert not match({"title": "Niteon competitor raises funding",
                      "text": "A different company in the same sector raised funding"}, ["Niteon"])
    assert match({"title": "Niteon raises funding",
                  "text": "Niteon announced a new funding round"}, ["Niteon"])

def test_funding_audit_parser_does_not_include_instruction_or_series_in_company_name():
    parsed = research.parse_question(
        "Audit Flutterwave Series E: separate amount raised from valuation."
    )
    assert parsed["companies"] == ["Flutterwave"]
