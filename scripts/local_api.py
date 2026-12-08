"""Call trusted API routes in-process from GitHub Actions, without the public Cloudflare edge."""
from __future__ import annotations

import argparse
import json
import os
import secrets
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
_client = None


def get_json(path: str) -> dict:
    global _client
    if not path.startswith("/api/") or ".." in path or "\\n" in path:
        raise ValueError("Only safe internal API paths are accepted")
    if _client is None:
        # Match scripts/run_cron.py: a per-run bearer credential for cron handlers.
        os.environ.setdefault("CRON_SECRET", secrets.token_urlsafe(32))
        from fastapi.testclient import TestClient
        from api.index import app
        _client = TestClient(app, raise_server_exceptions=False)
        _client.__enter__()

    if path.startswith("/api/cron/"):
        token = os.environ.get("CRON_SECRET", "")
        if not token:
            raise RuntimeError("CRON_SECRET is required for internal cron reads")
        headers = {"Authorization": f"Bearer {token}", "Accept": "application/json"}
    else:
        secret = os.environ.get("DEAL_INTEL_API_SECRET", "").strip()
        if not secret:
            raise RuntimeError("DEAL_INTEL_API_SECRET is required for trusted internal API reads")
        headers = {"X-Deal-Intel-Client": secret, "Accept": "application/json"}

    response = _client.get(path, headers=headers)
    if response.status_code >= 400:
        raise RuntimeError(f"Internal API returned HTTP {response.status_code}: {response.text[:1200]}")
    payload = response.json()
    if not isinstance(payload, dict):
        raise RuntimeError(f"Unexpected API response for {path}")
    return payload


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("path", help="Internal API GET path")
    args = parser.parse_args()
    print(json.dumps(get_json(args.path), ensure_ascii=False))
