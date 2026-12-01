from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import AsyncMock

from fastapi import FastAPI
from fastapi.testclient import TestClient

from src import hosted_market as hm, plans


app = FastAPI()
app.include_router(hm.router)
client = TestClient(app)


def test_research_run_is_persisted_for_public_sharing(monkeypatch):
    monkeypatch.setattr(plans, "use_ai", AsyncMock())
    monkeypatch.setattr(hm, "_reserve", AsyncMock(return_value=7))
    monkeypatch.setattr(hm, "_finish", AsyncMock())
    monkeypatch.setattr(hm, "deals", lambda: [])
    monkeypatch.setattr(hm, "events", lambda: [])
    monkeypatch.setattr(hm, "_configured", lambda: True)
    monkeypatch.setattr(
        hm.research_mod,
        "research",
        lambda question, deals, events: {
            "question": question,
            "answer": "Niteon research answer [1].",
            "mode": "deterministic",
            "evidence": [{"n": 1, "title": "Source", "url": "https://example.com"}],
        },
    )
    saved = {}

    async def save_rpc(_client, function, args):
        saved["function"] = function
        saved.update(args)
        return SimpleNamespace(status_code=200, text="", json=lambda: args["p_id"])

    monkeypatch.setattr(hm, "_rpc", save_rpc)
    response = client.post("/api/research", json={"question": "Niteon company profile"})

    assert response.status_code == 200
    body = response.json()
    assert body["shareable"] is True
    assert body["result_id"] == saved["p_id"]
    assert saved["function"] == "save_shared_research"
    assert saved["p_result"]["result_id"] == body["result_id"]
    assert saved["p_result"]["answer"] == "Niteon research answer [1]."


def test_shared_research_can_be_read_without_a_session(monkeypatch):
    shared = {
        "result_id": "5e48a3ec-8b7d-4b9e-b98c-9ed5a97a4e3c",
        "question": "Niteon",
        "answer": "A sourced answer.",
        "evidence": [],
        "share_expires_at": "2027-05-28T00:00:00+00:00",
    }
    monkeypatch.setattr(hm, "_configured", lambda: True)

    async def get_rpc(_client, function, args):
        assert function == "get_shared_research"
        assert args["p_id"] == shared["result_id"]
        return SimpleNamespace(status_code=200, text="", json=lambda: shared)

    monkeypatch.setattr(hm, "_rpc", get_rpc)
    response = client.get(f"/api/shared-research/{shared['result_id']}")

    assert response.status_code == 200
    assert response.json()["answer"] == "A sourced answer."


def test_invalid_shared_research_id_returns_not_found(monkeypatch):
    called = False

    async def get_rpc(*_args):
        nonlocal called
        called = True
        raise AssertionError("invalid ids must not reach the database")

    monkeypatch.setattr(hm, "_rpc", get_rpc)
    response = client.get("/api/shared-research/not-a-uuid")

    assert response.status_code == 404
    assert called is False


def test_expired_or_unknown_shared_research_returns_not_found(monkeypatch):
    monkeypatch.setattr(hm, "_configured", lambda: True)

    async def get_rpc(_client, _function, _args):
        return SimpleNamespace(status_code=200, text="", json=lambda: None)

    monkeypatch.setattr(hm, "_rpc", get_rpc)
    response = client.get("/api/shared-research/5e48a3ec-8b7d-4b9e-b98c-9ed5a97a4e3c")

    assert response.status_code == 404


def test_public_view_redacts_contacts_and_cleans_scraped_markup():
    from src.engines import shared_research as sr
    saved = {
        "result_id": "5e48a3ec-8b7d-4b9e-b98c-9ed5a97a4e3c", "question": "Niteon",
        "answer": "Call +2348108035894 or write to admin@niteon.co. It raised $400,000 in 2025 [3].",
        "evidence": [{"n": 17, "kind": "web", "title": "Niteonhq(Google W26)", "url": "https://www.niteon.co/about",
                      "source": "tavily.com", "source_quality_note": "A link is present, but ...",
                      "text": "# Niteonhq ## Funding - Rounds: 5 [...] | Round | Date | | --- | --- | Phone: +234 810 803 5894 "
                              "Email: admin@niteon.co Revenue 5,540MW 08108035894 \\\\ end"}],
        "query_plan": ["internal"], "validation": {"grounded_share": 0.89, "uncited_sentences": ["x"], "claim_audit": [1]},
        "limitations": ["Contact admin@niteon.co for figures."],
    }
    out = sr.public_view(saved)
    text = out["evidence"][0]["text"]
    assert "+234" not in text and "admin@niteon.co" not in text and "08108035894" not in text
    assert "#" not in text and "|" not in text and "[...]" not in text and "\\" not in text
    assert "5,540MW" in text and "Rounds: 5" in text
    assert "+2348108035894" not in out["answer"] and "admin@niteon.co" not in out["answer"]
    assert "$400,000 in 2025 [3]" in out["answer"]
    assert out["evidence"][0]["source"] == "niteon.co"           # the site, not the search service
    assert "source_quality_note" not in out["evidence"][0]
    assert "query_plan" not in out and out["validation"] == {"grounded_share": 0.89, "needs_review": True}
    assert out["limitations"] == ["Contact [email removed] for figures."]


def test_long_excerpts_are_cut_at_a_word():
    from src.engines import shared_research as sr
    t = sr.clean_excerpt("word " * 300)
    assert len(t) <= sr.EXCERPT_MAX + 2 and t.endswith("…")


def test_amounts_and_years_are_not_mistaken_for_phone_numbers():
    from src.engines import shared_research as sr
    s = "N300m grant in 2026, $1,500,000,000 raise, 9670874 shares, ISIN NGDANGCEM008, 12,000MW."
    assert sr.redact_contacts(s) == s


def test_older_shares_get_their_research_date_from_the_expiry():
    from src.engines import shared_research as sr
    out = sr.public_view({"question": "q", "answer": "a", "share_expires_at": "2027-05-28T10:00:00+00:00"})
    assert out["researched_at"].startswith("2026-11-29")
