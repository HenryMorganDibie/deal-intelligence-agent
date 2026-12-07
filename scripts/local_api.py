"""Run trusted API GET routes in-process for GitHub Actions, avoiding the public Cloudflare edge."""
from __future__ import annotations

import os

_client = None


def get_json(path: str) -> dict:
    global _client
    if not path.startswith("/api/") or ".." in path or "\\n" in path:
        raise ValueError("Only safe internal API paths are accepted")
    secret = os.environ.get("DEAL_INTEL_API_SECRET", "").strip()
    if not secret:
        raise RuntimeError("DEAL_INTEL_API_SECRET is required for trusted internal API reads")
    if _client is None:
        from fastapi.testclient import TestClient
        from api.index import app
        _client = TestClient(app, raise_server_exceptions=False)
        _client.__enter__()
    response = _client.get(path, headers={"X-Deal-Intel-Client": secret, "Accept": "application/json"})
    if response.status_code >= 400:
        raise RuntimeError(f"Internal API returned HTTP {response.status_code}: {response.text[:1200]}")
    payload = response.json()
    if not isinstance(payload, dict):
        raise RuntimeError(f"Unexpected API response for {path}")
    return payload
