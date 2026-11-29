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
