#!/usr/bin/env python3
"""Renew src/data/c2pa_trust_anchors.pem from the official C2PA Trust List.

Downloads the published list, keeps only well-formed certificates, refuses a list that is suspiciously small, and
rewrites the bundled file with a retrieval date. Run it every few months (the platform notes when the file is more
than 180 days old). Review the diff before committing: a certificate that disappears is a signer that was removed."""
from __future__ import annotations

import os
import re
import sys
import urllib.request
from datetime import date

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from src.engines.document_forensics import TRUST_ANCHORS_FILE  # noqa: E402

SOURCE = "https://raw.githubusercontent.com/c2pa-org/conformance-public/main/trust-list/C2PA-TRUST-LIST.pem"
MIN_CERTS = 10


def parse(text: str) -> list[str]:
    from cryptography import x509
    certs = []
    for block in re.findall(r"-----BEGIN CERTIFICATE-----.*?-----END CERTIFICATE-----", text, re.S):
        x509.load_pem_x509_certificate(block.encode())                  # raises on a damaged certificate
        certs.append(block)
    return certs


def main() -> int:
    with urllib.request.urlopen(SOURCE, timeout=30) as resp:            # noqa: S310 - fixed https URL
        text = resp.read().decode("utf-8")
    certs = parse(text)
    if len(certs) < MIN_CERTS:
        print(f"Refusing to write: only {len(certs)} certificates found (expected at least {MIN_CERTS}).", file=sys.stderr)
        return 1
    header = ("# Official C2PA Trust List (signers of Content Credentials the C2PA programme recognises).\n"
              "# Source: https://github.com/c2pa-org/conformance-public (trust-list/C2PA-TRUST-LIST.pem), "
              f"retrieved {date.today().isoformat()}.\n"
              "# Refresh with scripts/refresh_c2pa_trust_list.py.\n")
    TRUST_ANCHORS_FILE.write_text(header + "\n".join(certs) + "\n", encoding="utf-8")
    print(f"Wrote {len(certs)} certificates to {TRUST_ANCHORS_FILE}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
