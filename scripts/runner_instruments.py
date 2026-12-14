#!/usr/bin/env python3
"""Fetch the central bank pages that refuse the Hetzner address (Kenya, Morocco) from a GitHub-hosted runner and
store them in Supabase under their own scopes. A source that fails is reported; the run fails only when every
source failed, so a single blocked page does not hide the others."""
from __future__ import annotations

import json
import os
import sys

import httpx

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from src.engines import instruments  # noqa: E402


def main() -> int:
    url, key, secret = (os.environ.get(k, "").strip() for k in ("SUPABASE_URL", "SUPABASE_PUBLISHABLE_KEY", "DEAL_INTEL_API_SECRET"))
    if not (url and key and secret):
        print("missing SUPABASE_URL, SUPABASE_PUBLISHABLE_KEY or DEAL_INTEL_API_SECRET", file=sys.stderr)
        return 2
    instruments.take_errors()
    instruments.take_refusals()
    with httpx.Client(timeout=30, follow_redirects=True) as client:
        rows = instruments.build_runner_fallback(client)
    failures = instruments.take_errors()
    summary = {"scopes": [r["scope"] for r in rows], "source_failures": failures,
               "source_refusals": instruments.take_refusals()}
    print(json.dumps(summary))
    if not rows:
        return 1
    r = httpx.post(f"{url}/rest/v1/rpc/upsert_market_snapshots",
                   headers={"apikey": key, "Authorization": f"Bearer {key}", "Content-Type": "application/json"},
                   json={"secret": secret, "p_rows": rows}, timeout=60)
    if not r.is_success:
        print(f"write failed: {r.status_code} {r.text[:300]}", file=sys.stderr)
        return 1
    print(f"written: {r.text}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
