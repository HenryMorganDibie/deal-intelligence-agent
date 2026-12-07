#!/usr/bin/env python3
"""Call trusted API routes through the private Hetzner Docker network, bypassing Cloudflare challenges."""
from __future__ import annotations

import argparse
import json
import os
import shlex
import subprocess
import sys
import tempfile
from pathlib import Path

REMOTE_PYTHON = r"""
import json
import sys
import urllib.error
import urllib.request

payload = json.load(sys.stdin)
headers = {"Accept": "application/json"}
if payload.get("token"):
    headers["Authorization"] = "Bearer " + payload["token"]
elif payload.get("secret"):
    headers["X-Deal-Intel-Client"] = payload["secret"]
else:
    raise SystemExit("No API credential supplied")
request = urllib.request.Request("http://127.0.0.1:8080" + payload["path"], headers=headers, method="GET")
try:
    with urllib.request.urlopen(request, timeout=300) as response:
        sys.stdout.write(response.read().decode("utf-8"))
except urllib.error.HTTPError as error:
    body = error.read().decode("utf-8", "replace")
    sys.stderr.write(f"API returned HTTP {error.code}: {body[:1200]}\\n")
    raise SystemExit(22)
"""


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("path", help="Safe API GET path")
    parser.add_argument("--timeout", type=int, default=330, help="SSH request timeout in seconds")
    args = parser.parse_args()

    path = args.path
    cron_route = path.startswith("/api/cron/")
    data_route = path.startswith("/api/deals") or path.startswith("/api/events")
    if not (cron_route or data_route) or ".." in path or "\\n" in path:
        parser.error("Only /api/cron/*, /api/deals*, and /api/events* GET routes are accepted")

    token = os.environ.get("ACTIONS_OIDC_TOKEN", "").strip() if cron_route else ""
    secret = os.environ.get("DEAL_INTEL_API_SECRET", "").strip() if data_route else ""
    host = os.environ.get("HETZNER_HOST", "").strip()
    user = os.environ.get("HETZNER_USER", "").strip()
    private_key = os.environ.get("HETZNER_SSH_PRIVATE_KEY", "")
    known_hosts = os.environ.get("HETZNER_KNOWN_HOSTS", "")
    credentials = token if cron_route else secret
    missing = [name for name, value in (
        ("API credential", credentials), ("HETZNER_HOST", host), ("HETZNER_USER", user),
        ("HETZNER_SSH_PRIVATE_KEY", private_key), ("HETZNER_KNOWN_HOSTS", known_hosts),
    ) if not value]
    if missing:
        print("Missing required Actions environment: " + ", ".join(missing), file=sys.stderr)
        return 2

    remote_command = (
        "cd /opt/deal-intelligence-agent && "
        "sudo docker compose --env-file deploy/hetzner-api.env "
        "-f docker-compose.oracle.yml exec -T api python -c " + shlex.quote(REMOTE_PYTHON)
    )
    payload = json.dumps({"token": token, "secret": secret, "path": path})

    with tempfile.TemporaryDirectory(prefix="deal-intel-ssh-") as directory:
        key_path = Path(directory) / "deploy_key"
        hosts_path = Path(directory) / "known_hosts"
        key_path.write_text(private_key.rstrip() + "\\n", encoding="utf-8")
        hosts_path.write_text(known_hosts.rstrip() + "\\n", encoding="utf-8")
        key_path.chmod(0o600)
        hosts_path.chmod(0o600)
        command = [
            "ssh", "-i", str(key_path), "-o", "BatchMode=yes", "-o", "IdentitiesOnly=yes",
            "-o", "StrictHostKeyChecking=yes", "-o", f"UserKnownHostsFile={hosts_path}",
            "-o", "ConnectTimeout=15", f"{user}@{host}", remote_command,
        ]
        try:
            result = subprocess.run(command, input=payload, text=True, capture_output=True,
                                    timeout=args.timeout, check=False)
        except subprocess.TimeoutExpired:
            print("Timed out waiting for the private Hetzner API request.", file=sys.stderr)
            return 124

    if result.returncode:
        if result.stderr:
            print(result.stderr, end="", file=sys.stderr)
        if result.stdout:
            print(result.stdout, end="", file=sys.stderr)
        return result.returncode
    sys.stdout.write(result.stdout)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
