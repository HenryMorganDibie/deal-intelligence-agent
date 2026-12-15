#!/usr/bin/env python3
"""Fetch the central bank pages that refuse the Hetzner address (Kenya, Morocco) from a GitHub-hosted runner and
store them in Supabase under their own scopes. A source that fails is reported; the run fails only when every
source failed, so a single blocked page does not hide the others.

Run it by hand from a network the sources answer (for example a home connection in Lagos), because the GitHub runners
and the Hetzner server are refused by UMOA-Titres, the Central Bank of Kenya and Bank Al-Maghrib:

    python -m venv .venv && source .venv/bin/activate        # on Windows use .venv/Scripts/activate in Git Bash
    pip install -r requirements.txt
    python scripts/runner_instruments.py --dry-run           # reads and prints, writes nothing
    python scripts/runner_instruments.py                     # reads and stores

The write needs the shared API secret (the DEAL_INTEL_API_SECRET repository secret). Set it as an environment
variable, or leave it unset and the script asks for it without echoing. The Supabase URL and publishable key are
public and built in."""
from __future__ import annotations

import getpass
import json
import os
import sys

import httpx

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from src.engines import instruments  # noqa: E402


DEFAULT_URL = "https://ygvpormskihofvgntldo.supabase.co"
DEFAULT_KEY = "sb_publishable_oEqYxYLm60MdGk5JA-QfgQ_6z7uSozn"           # the publishable key; safe to ship


def main() -> int:
    dry = "--dry-run" in sys.argv[1:]
    url = os.environ.get("SUPABASE_URL", "").strip() or DEFAULT_URL
    key = os.environ.get("SUPABASE_PUBLISHABLE_KEY", "").strip() or DEFAULT_KEY
    secret = os.environ.get("DEAL_INTEL_API_SECRET", "").strip()
    if not secret and not dry:
        secret = getpass.getpass("DEAL_INTEL_API_SECRET (hidden): ").strip() if sys.stdin.isatty() else ""
    if not secret and not dry:
        print("missing DEAL_INTEL_API_SECRET", file=sys.stderr)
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
    if dry:
        print("dry run: nothing written")
        return 0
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
