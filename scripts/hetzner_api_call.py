#!/usr/bin/env python3
"""Call an authenticated Deal Intelligence cron route through the private Hetzner Docker network.

GitHub-hosted runners are challenged by Cloudflare on the public API hostname. This helper
uses the repository's verified SSH deployment credentials, then calls the API over loopback
inside the running API container. The short-lived GitHub OIDC token is sent over SSH stdin,
never placed in the remote command line or printed.
"""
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
request = urllib.request.Request(
    "http://127.0.0.1:8080" + payload["path"],
    headers={
        "Authorization": "Bearer " + payload["token"],
        "Accept": "application/json",
    },
    method="GET",
)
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
    parser.add_argument("path", help="API cron path, for example /api/cron/market-snapshot")
    parser.add_argument("--timeout", type=int, default=330, help="SSH request timeout in seconds")
    args = parser.parse_args()

    if not args.path.startswith("/api/cron/") or ".." in args.path or "\\n" in args.path:
        parser.error("Only safe /api/cron/* paths are accepted")

    token = os.environ.get("ACTIONS_OIDC_TOKEN", "").strip()
    host = os.environ.get("HETZNER_HOST", "").strip()
    user = os.environ.get("HETZNER_USER", "").strip()
    private_key = os.environ.get("HETZNER_SSH_PRIVATE_KEY", "")
    known_hosts = os.environ.get("HETZNER_KNOWN_HOSTS", "")
    missing = [
        name for name, value in (
            ("ACTIONS_OIDC_TOKEN", token),
            ("HETZNER_HOST", host),
            ("HETZNER_USER", user),
            ("HETZNER_SSH_PRIVATE_KEY", private_key),
            ("HETZNER_KNOWN_HOSTS", known_hosts),
        ) if not value
    ]
    if missing:
        print("Missing required Actions environment: " + ", ".join(missing), file=sys.stderr)
        return 2

    remote_command = (
        "cd /opt/deal-intelligence-agent && "
        "sudo docker compose --env-file deploy/hetzner-api.env "
        "-f docker-compose.oracle.yml exec -T api python -c "
        + shlex.quote(REMOTE_PYTHON)
    )
    payload = json.dumps({"token": token, "path": args.path})

    with tempfile.TemporaryDirectory(prefix="deal-intel-ssh-") as directory:
        key_path = Path(directory) / "deploy_key"
        hosts_path = Path(directory) / "known_hosts"
        key_path.write_text(private_key.rstrip() + "\\n", encoding="utf-8")
        hosts_path.write_text(known_hosts.rstrip() + "\\n", encoding="utf-8")
        key_path.chmod(0o600)
        hosts_path.chmod(0o600)

        command = [
            "ssh",
            "-i", str(key_path),
            "-o", "BatchMode=yes",
            "-o", "IdentitiesOnly=yes",
            "-o", "StrictHostKeyChecking=yes",
            "-o", f"UserKnownHostsFile={hosts_path}",
            "-o", "ConnectTimeout=15",
            f"{user}@{host}",
            remote_command,
        ]
        try:
            result = subprocess.run(
                command,
                input=payload,
                text=True,
                capture_output=True,
                timeout=args.timeout,
                check=False,
            )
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
