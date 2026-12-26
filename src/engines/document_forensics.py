"""Forensic signals for documents and images used as evidence.

What this does, and what it does not. Every check returns signals for a person to review, never a verdict:
a clean report does not prove a document is genuine, and a flag does not prove it was altered. A PDF edited
by a legitimate tool, or a news photo run through an image editor, will raise a flag for review.

Checks
  fingerprint    SHA-256 and size of the exact bytes, and whether a URL has served different bytes before.
  PDF            producer and editing tool, creation and modification dates against the date the document is
                 said to be published, revisions appended after the first save, digital signatures, active
                 content (JavaScript, launch actions, embedded files), encryption, image-only (scanned) pages.
  image          editing-software tags and timestamps in EXIF, stripped metadata, and error level analysis
                 (re-compressing a JPEG and looking for regions whose compression history differs).
  C2PA           Content Credentials: whether a signed manifest is present, whether its signature and
                 hashes still verify and the signer is on the C2PA Trust List, who signed it, and what actions it records.
  AI provenance  AI-generation declared by the file itself: C2PA actions, IPTC digital source type in XMP,
                 generator names in metadata and PNG text chunks.

Not covered: invisible watermarks such as Google SynthID (only the vendor's detector can read them),
copy-move or splice detection beyond error level analysis, and any judgement that unlabelled content was or was
not made by AI. Absence of a signal is not evidence of authenticity.
"""
from __future__ import annotations

import hashlib
import io
import json
import logging
import os
import re
from collections import Counter
from datetime import date, datetime, timedelta, timezone
from functools import lru_cache
from pathlib import Path
from typing import Iterable, Optional

from src.utils.paths import DATA_DIR

log = logging.getLogger(__name__)

REVIEW = "review"
INFO = "info"

MAX_BYTES = 40 * 1024 * 1024
MAX_PIXELS = 60_000_000
ARCHIVE_PATH = DATA_DIR / "document_fingerprints.jsonl"

LIMITS = [
    "Signals are for human review, not verdicts: a flag is not proof of alteration and no flag is not proof of authenticity.",
    "Invisible AI watermarks such as SynthID cannot be read here; only the vendor's detector can.",
    "Error level analysis is a heuristic; on constructed splices it found none, so it is shown as information only.",
    "Splice detection by re-save analysis found 43 to 50% of constructed splices into an image that had already been saved "
    "as a JPEG, with no false alarm among 70 genuine images. It cannot see a splice in an image saved only once, a patch "
    "pasted in before the last save at a grid-aligned position, or a non-JPEG image. A miss is not clearance.",
    "Markers inside compressed PDF object streams may not be seen by the raw scan.",
    "Fetched sources are checked automatically where the fetch path calls the hook: company and merger filings, exchange, "
    "central bank and regulator downloads, the NGX official lists and valuation evidence documents. A file that reaches the "
    "platform any other way is checked when a reviewer uploads it in the admin Document check, which stores nothing.",
]


def capabilities() -> dict:
    """Which optional checks can run in this deployment. Reported with every analysis so a result never implies a check
    that did not run: the copy-move detector needs OpenCV and the signature validator needs pyHanko, and neither is
    guaranteed to be installed."""
    def present(module: str) -> bool:
        try:
            __import__(module)
            return True
        except Exception:                                           # noqa: BLE001 - a broken install counts as absent
            return False
    return {"copy_move": present("cv2"), "splice_recompression": present("cv2"), "pdf_signatures": present("pyhanko"),
            "content_credentials": present("c2pa"), "image_checks": present("PIL")}


def limits() -> list[str]:
    """The fixed limits plus one line for each optional check that is not installed here."""
    caps = capabilities()
    extra = []
    if not caps["copy_move"]:
        extra.append("Copy-move detection did not run: OpenCV is not installed in this deployment. Where it runs it finds "
                     "about 58% of plain copies and 27% of rotated or scaled ones in constructed tests, and notes it only.")
    if not caps["splice_recompression"]:
        extra.append("Splice detection by re-save analysis did not run: OpenCV is not installed in this deployment.")
    if not caps["pdf_signatures"]:
        extra.append("PDF signatures were not validated: the signature validator is not installed in this deployment.")
    if not caps["content_credentials"]:
        extra.append("Content Credentials (C2PA) were not read: the reader is not installed in this deployment.")
    return [*LIMITS, *extra]


# Weak signals that share a cause are one signal: a document re-saved by an editor shows an editing tool, a later
# modification date and an appended revision all at once, and that is a single fact, not three.
_FAMILY = {"pdf.editing_tool": "resave", "pdf.modified_after_creation": "resave", "pdf.modified_after_publication": "resave",
           "pdf.appended_revisions": "resave", "pdf.wording_changed_in_revision": "content", "source.wording_changed": "content",
           "source.content_changed": "content", "file.unreadable": "integrity", "c2pa.unreadable": "integrity",
           "image.editing_software": "image_edit"}


def _flag(flag_id: str, severity: str, detail: str, weak: bool = False) -> dict:
    """A weak flag is common in innocent documents. On its own it is only noted; it reaches a person when weak
    signals from at least two independent causes agree, or when a strong one appears (see `triage`)."""
    flag = {"id": flag_id, "severity": severity, "detail": detail}
    if weak:
        flag["strength"] = "weak"
        flag["family"] = _FAMILY.get(flag_id, flag_id)
    return flag


def triage(flags: list[dict]) -> list[dict]:
    """Decide what really needs a person. Strong evidence always does. Weak signals from one cause do not, because
    editing tools, re-saves and re-exports are routine in genuine documents; weak signals from two independent
    causes that agree do.
    Idempotent: safe to run again after more flags are added."""
    weak = [f for f in flags if f.get("strength") == "weak" and not f.get("resolution")]
    causes = {f.get("family") or f["id"] for f in weak}
    if len(causes) >= 2:
        for f in weak:
            f["severity"] = REVIEW
            f["detail"] = f["detail"].split(" [")[0] + f" [{len(causes)} independent weak signals agree]"
    else:
        for f in weak:
            f["severity"] = INFO
            f["resolution"] = "A single weak signal: noted, not escalated."
    return flags


def _needs_review(flags: list[dict]) -> bool:
    return any(f["severity"] == REVIEW for f in flags)


def _official(url: Optional[str]) -> bool:
    """True when the document was served from an explicitly registered official host (exchange, regulator, central
    bank). Routine re-saves by such an issuer are not evidence of tampering."""
    try:
        from src.engines.official_sources import verify_url
        return verify_url(url).get("status") == "official_host_match"
    except Exception:                                           # noqa: BLE001
        return False


def fingerprint(data: bytes) -> dict:
    return {"sha256": hashlib.sha256(data).hexdigest(), "size": len(data)}


def sniff(data: bytes) -> str:
    """The kind of file by its first bytes, not by its name or the server's content type."""
    head = data[:16]
    if head.startswith(b"%PDF-"):
        return "pdf"
    if head.startswith(b"\xff\xd8\xff"):
        return "jpeg"
    if head.startswith(b"\x89PNG\r\n\x1a\n"):
        return "png"
    if head[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "webp"
    if head[:6] in (b"GIF87a", b"GIF89a"):
        return "gif"
    if head[:4] in (b"II*\x00", b"MM\x00*"):
        return "tiff"
    return "other"


_MIME = {"pdf": "application/pdf", "jpeg": "image/jpeg", "png": "image/png", "webp": "image/webp",
         "gif": "image/gif", "tiff": "image/tiff"}

# ---------------------------------------------------------------------------------------------- PDF

_EDITING_TOOLS = re.compile(
    r"ilovepdf|smallpdf|sejda|pdfescape|pdf24|pdfcandy|soda\s*pdf|foxit|nitro|pdf-?xchange|pdfelement|wondershare|"
    r"canva|photoshop|gimp|inkscape|online2pdf|acrobat(?!\s*(distiller|pdfmaker))|pdfsam|pdffiller|lightpdf",
    re.I)
_PDF_DATE = re.compile(r"D:(\d{4})(\d{2})?(\d{2})?(\d{2})?(\d{2})?(\d{2})?")


def parse_pdf_date(value: object) -> Optional[datetime]:
    m = _PDF_DATE.match(str(value or ""))
    if not m:
        return None
    y, mo, d, h, mi, s = (int(g) if g else default for g, default in zip(m.groups(), (0, 1, 1, 0, 0, 0)))
    try:
        return datetime(y, mo or 1, d or 1, h, mi, s)
    except ValueError:
        return None


def _day(value: Optional[object]) -> Optional[date]:
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    try:
        return date.fromisoformat(str(value)[:10]) if value else None
    except ValueError:
        return None


_NUMBER = re.compile(r"\d[\d,.\u00a0]*\d|\d")
_EXEC_NAME = re.compile(rb"\(([^()]{1,80}\.(?:exe|js|vbs|bat|cmd|scr|jar|msi|ps1|lnk|dll|hta))\)", re.I)
_STREAM_BODY = re.compile(rb"stream\r?\n.*?\r?\nendstream", re.S)
_RISKY_ACTION = re.compile(rb"/(?:OpenAction|AA)\b[^>]{0,300}?/S\s*/(?:Launch|URI|SubmitForm|ImportData)")


def _pdf_text_of(reader, pages: int = 60) -> str:
    out = []
    for page in list(reader.pages)[:pages]:
        try:
            out.append(page.extract_text() or "")
        except Exception:                                       # noqa: BLE001 - a malformed page must not stop the rest
            continue
    return " ".join(" ".join(out).split())


def revision_diff(data: bytes) -> dict:
    """What a later revision changed. A PDF edited after its first save keeps the first version inside the file:
    reconstruct it and compare the text, so a reviewer sees which figures moved instead of a bare warning."""
    from pypdf import PdfReader
    ends = [m.end() for m in re.finditer(rb"%%EOF", data)]
    if len(ends) < 2:
        return {"status": "none"}
    try:
        earlier = _pdf_text_of(PdfReader(io.BytesIO(data[:ends[0]]), strict=False))
        final = _pdf_text_of(PdfReader(io.BytesIO(data), strict=False))
    except Exception:                                           # noqa: BLE001
        return {"status": "unreconstructable"}
    if not earlier and not final:
        return {"status": "no_text"}
    if earlier == final:
        return {"status": "identical"}
    was, now = Counter(_NUMBER.findall(earlier)), Counter(_NUMBER.findall(final))
    added, removed = sorted((now - was).elements())[:8], sorted((was - now).elements())[:8]
    return {"status": "figures_changed" if added or removed else "wording_changed", "added": added, "removed": removed}


@lru_cache(maxsize=1)
def _public_roots() -> tuple:
    """Public root certificates (the certifi bundle), parsed once. Document signers often chain elsewhere, so a
    signer that is not found here is reported as unverified, not as forged."""
    try:
        import certifi
        from asn1crypto import pem, x509 as asn1_x509
        return tuple(asn1_x509.Certificate.load(der) for _, _, der in pem.unarmor(Path(certifi.where()).read_bytes(), multiple=True))
    except Exception:                                           # noqa: BLE001
        return ()


def verify_signatures(data: bytes, max_bytes: int = 25_000_000, max_signatures: int = 5) -> dict:
    """Cryptographic check of the PDF's digital signatures with pyHanko. Never raises.

    For each signature: whether the signed bytes still hash to the signed digest (`intact`), whether anything was
    added after signing beyond form filling, annotations and long-term-validation data (`modification`), and whether
    the signer's certificate chains to a public trust anchor (`trusted`). A chain that does not validate is common
    for document signers and is reported, not treated as tampering: only a broken digest or a content change after
    signing is evidence of alteration."""
    try:
        from pyhanko.pdf_utils.reader import PdfFileReader
        from pyhanko.sign.validation import validate_pdf_signature
        from pyhanko_certvalidator import ValidationContext
    except ImportError:
        return {"available": False, "status": "unavailable", "note": "The signature validator is not installed."}
    if len(data) > max_bytes:
        return {"available": True, "status": "unchecked", "note": "The file is too large to validate here."}
    try:
        embedded = list(PdfFileReader(io.BytesIO(data)).embedded_signatures)
    except Exception as exc:                                    # noqa: BLE001 - a damaged file cannot be read
        return {"available": True, "status": "unreadable", "note": f"{type(exc).__name__}: {str(exc)[:120]}"}
    if not embedded:
        return {"available": True, "status": "none", "signatures": []}
    roots = _public_roots()
    out = []
    import logging
    quiet = [logging.getLogger(n) for n in ("pyhanko", "pyhanko_certvalidator")]      # they log a traceback per untrusted signer
    levels = [lg.level for lg in quiet]
    for lg in quiet:
        lg.setLevel(logging.CRITICAL)
    try:
        out = _validate_embedded(embedded[:max_signatures], roots, validate_pdf_signature, ValidationContext)
    finally:
        for lg, lv in zip(quiet, levels):
            lg.setLevel(lv)
    return _signature_verdict(out, len(embedded))


def _validate_embedded(embedded, roots, validate_pdf_signature, ValidationContext) -> list[dict]:
    out = []
    for item in embedded:
        row: dict = {"field": getattr(item, "field_name", None)}
        try:
            context = ValidationContext(trust_roots=list(roots), allow_fetching=False) if roots else ValidationContext(allow_fetching=False)
            st = validate_pdf_signature(item, signer_validation_context=context)
            level = getattr(getattr(st, "modification_level", None), "name", None)
            cover = getattr(getattr(st, "coverage", None), "name", None)
            cert = getattr(st, "signing_cert", None)
            signed_on = getattr(st, "signer_reported_dt", None) or getattr(st, "timestamp_validity", None)
            row.update({"intact": bool(st.intact), "valid": bool(st.valid), "trusted": bool(st.trusted),
                        "modification": level, "coverage": cover,
                        "signer": cert.subject.human_friendly if cert is not None else None,
                        "signed_on": signed_on.isoformat() if hasattr(signed_on, "isoformat") else None})
        except Exception as exc:                                # noqa: BLE001
            row.update({"error": f"{type(exc).__name__}: {str(exc)[:120]}"})
        out.append(row)
    return out


def _signature_verdict(out: list[dict], count: int) -> dict:
    broken = [r for r in out if r.get("intact") is False or r.get("valid") is False]
    changed = [r for r in out if r.get("modification") == "OTHER"]
    unread = [r for r in out if "error" in r]
    status = ("invalid" if broken else "modified_after_signing" if changed else "unverified" if unread else "valid")
    return {"available": True, "status": status, "signatures": out, "count": count}


def signature_flags(check: dict) -> list[dict]:
    """The flags a `verify_signatures` result raises."""
    status = check.get("status")
    if status == "invalid":
        return [_flag("pdf.signature_invalid", REVIEW,
                      "A digital signature does not match the document's content: the file was changed after it was signed.")]
    if status == "modified_after_signing":
        return [_flag("pdf.modified_after_signing", REVIEW,
                      "Content was changed after the document was signed (beyond form filling or annotations).")]
    if status == "valid":
        signers = ", ".join(sorted({r["signer"] for r in check.get("signatures", []) if r.get("signer")})[:3]) or "an unnamed signer"
        trusted = all(r.get("trusted") for r in check.get("signatures", []))
        return [_flag("pdf.signed", INFO,
                      f"The signature is intact and the document is unchanged since signing (signer: {signers}). "
                      + ("The signer's certificate chains to a public trust anchor."
                         if trusted else "The signer's certificate was not validated against a public trust anchor, so who "
                                         "signed it is not established."))]
    if status in ("unavailable", "unreadable", "unverified", "unchecked"):
        return [_flag("pdf.signed", INFO, "The PDF is digitally signed, but the signature could not be validated here. "
                                          + (check.get("note") or "Check it in a PDF reader."))]
    return []


def analyze_pdf(data: bytes, claimed_date: Optional[object] = None, now: Optional[datetime] = None,
                official_host: bool = False) -> dict:
    """Signals from one PDF. `claimed_date` is the date the document is said to have been published;
    `official_host` is True when it came from a registered official source."""
    from pypdf import PdfReader
    flags: list[dict] = []
    details: dict = {}
    claimed = _day(claimed_date)
    today = (now or datetime.now(timezone.utc)).date()

    reader = PdfReader(io.BytesIO(data))
    meta = reader.metadata or {}
    producer, creator = str(meta.get("/Producer") or ""), str(meta.get("/Creator") or "")
    created, modified = parse_pdf_date(meta.get("/CreationDate")), parse_pdf_date(meta.get("/ModDate"))
    details.update({"pages": len(reader.pages), "producer": producer or None, "creator": creator or None,
                    "created": created.isoformat() if created else None,
                    "modified": modified.isoformat() if modified else None,
                    "title": str(meta.get("/Title") or "") or None, "author": str(meta.get("/Author") or "") or None,
                    "official_host": official_host})
    # An issuer's own re-saves are routine on an official host: the weak date and tool signals are noted, not counted.
    weak = lambda i, d: _flag(i, INFO if official_host else REVIEW, d, weak=not official_host)      # noqa: E731

    if reader.is_encrypted:
        flags.append(_flag("pdf.encrypted", INFO, "The PDF is encrypted, so its content and some metadata cannot be fully inspected."))

    tool = _EDITING_TOOLS.search(f"{producer} {creator}")
    if tool:
        flags.append(weak("pdf.editing_tool", f"Saved with a general PDF or image editor ({tool.group(0)}). Editing tools "
                          "are legitimate, but a filing is normally exported from the issuer's own systems."))

    # Revisions appended after the first save. A linearised (web-optimised) file legitimately holds two.
    eof = len(re.findall(rb"%%EOF", data))
    if re.search(rb"/Linearized", data[:2048]):
        eof -= 1
    signed = bool(re.search(rb"/ByteRange", data)) and bool(re.search(rb"/Type\s*/Sig\b|/Sig\b", data))
    details["revisions_appended"] = max(eof - 1, 0)
    details["digitally_signed"] = signed
    if eof >= 2:
        diff = revision_diff(data)
        details["revision_check"] = diff
        if diff["status"] == "identical":
            flags.append(_flag("pdf.appended_revisions", INFO,
                               "Revisions were appended after the first save, but the text of the earlier version is "
                               "identical to the final one (a signature, form or annotation, not a change of content)."))
        elif diff["status"] == "figures_changed":
            flags.append(_flag("pdf.figures_changed_in_revision", REVIEW,
                               "A later revision changed the figures. Added: "
                               f"{', '.join(diff['added']) or 'none'}. Removed: {', '.join(diff['removed']) or 'none'}."))
        elif diff["status"] == "wording_changed":
            flags.append(_flag("pdf.wording_changed_in_revision", REVIEW,
                               "A later revision changed the wording; the figures are the same.", weak=True))
        else:
            flags.append(_flag("pdf.appended_revisions", REVIEW,
                               f"{eof - 1} revision(s) were appended after the first save and the earlier version could "
                               "not be compared.", weak=not signed))
    if signed:
        check = verify_signatures(data)
        details["signature_check"] = {k: v for k, v in check.items() if k != "available"}
        flags.extend(signature_flags(check))

    structure = _STREAM_BODY.sub(b"stream\nendstream", data)         # markers inside compressed bytes are noise
    if re.search(rb"/JavaScript|/JS\b", structure):
        flags.append(_flag("pdf.javascript", INFO if re.search(rb"/AcroForm", structure) else REVIEW,
                           "Contains JavaScript" + (" (form field logic)." if re.search(rb"/AcroForm", structure) else
                                                    "; evidence documents normally have none.")))
    if re.search(rb"/Launch\b", structure):
        flags.append(_flag("pdf.launch_action", REVIEW, "Contains a launch action that can run an external program."))
    if _RISKY_ACTION.search(structure):
        flags.append(_flag("pdf.auto_action", REVIEW, "Runs a launch, web or submit action when it is opened."))
    if re.search(rb"/EmbeddedFile", structure):
        executable = _EXEC_NAME.search(structure)
        flags.append(_flag("pdf.embedded_file", REVIEW if executable else INFO,
                           f"Contains an embedded executable ({executable.group(1).decode('latin-1')})." if executable else
                           "Contains an embedded file (an attachment such as a spreadsheet)."))

    if created and created.date() > today + timedelta(days=1):
        flags.append(_flag("pdf.created_in_future", REVIEW, f"Creation date {created.date()} is in the future."))
    if created and modified and modified > created + timedelta(days=1):
        flags.append(weak("pdf.modified_after_creation", f"Modified {(modified - created).days} day(s) after it was created."))
    if claimed and created and created.date() > claimed + timedelta(days=1):
        flags.append(_flag("pdf.created_after_publication", REVIEW,
                           f"Created on {created.date()}, after the {claimed} it is said to have been published."))
    if claimed and modified and modified.date() > claimed + timedelta(days=1):
        flags.append(weak("pdf.modified_after_publication",
                          f"Last modified on {modified.date()}, after the {claimed} it is said to have been published."))
    if not created:
        flags.append(_flag("pdf.no_creation_date", INFO, "No creation date in the metadata (it may have been stripped)."))

    if not reader.is_encrypted:
        text = _pdf_text_of(reader)
        numbers = sorted(set(_NUMBER.findall(text)))
        details.update({"text_characters_sampled": len(text), "text_sha256": hashlib.sha256(text.encode()).hexdigest() if text else None,
                        "numbers": numbers[:300]})
        if len(text) < 20 * min(len(reader.pages), 60):
            flags.append(_flag("pdf.image_only", INFO,
                               "The pages hold almost no text, so this looks like a scan or an image saved as PDF. "
                               "Its figures cannot be cross-checked against a text layer."))
    return {"flags": flags, "details": details}


# --------------------------------------------------------------------------------------------- image

_IMAGE_EDITORS = re.compile(
    r"photoshop|lightroom|gimp|canva|pixelmator|affinity|snapseed|paint\.net|picsart|facetune|luminar|capture one|"
    r"adobe\s*(illustrator|express)|krita|fotor|pixlr", re.I)
_AI_GENERATORS = re.compile(
    r"midjourney|dall[\s\-·]?e|stable\s*diffusion|sdxl|comfyui|automatic1111|invokeai|adobe\s*firefly|\bfirefly\b|"
    r"\bimagen\b|google\s*ai|\bgemini\b|openai|\bflux\b|leonardo\.ai|ideogram|\bsora\b|synthid|made with ai|"
    r"ai[\s\-]generated", re.I)
_DIGITAL_SOURCE = re.compile(
    rb"digitalsourcetype/(trainedAlgorithmicMedia|compositeWithTrainedAlgorithmicMedia|algorithmicMedia|"
    rb"compositeSynthetic|minorHumanEdits|humanEdits|digitalCapture|composite|screenCapture)", re.I)
_AI_SOURCE_TYPES = {"trainedalgorithmicmedia", "compositewithtrainedalgorithmicmedia", "algorithmicmedia", "compositesynthetic"}
_EXIF_DATETIME = re.compile(r"(\d{4}):(\d{2}):(\d{2})[ T](\d{2}):(\d{2}):(\d{2})")


def _exif_dt(value: object) -> Optional[datetime]:
    m = _EXIF_DATETIME.match(str(value or ""))
    try:
        return datetime(*(int(g) for g in m.groups())) if m else None
    except ValueError:
        return None


_STD_LUMA_TABLE = (16, 11, 10, 16, 24, 40, 51, 61, 12, 12, 14, 19, 26, 58, 60, 55, 14, 13, 16, 24, 40, 57, 69, 56,
                   14, 17, 22, 29, 51, 87, 80, 62, 18, 22, 37, 56, 68, 109, 103, 77, 24, 35, 55, 64, 81, 104, 113, 92,
                   49, 64, 78, 87, 103, 121, 120, 101, 72, 92, 95, 98, 112, 100, 103, 99)
RECOMPRESSION_MAX_PIXELS = 3_000_000
RECOMPRESSION_SCORE = 0.012


def jpeg_quality(img) -> Optional[int]:
    """The libjpeg-style quality a JPEG was last saved at, read from its quantisation table, or None."""
    tables = getattr(img, "quantization", None)
    if not tables or 0 not in tables or len(tables[0]) != 64:
        return None
    table = list(tables[0])

    def scaled(q: int) -> list[float]:
        factor = 5000 / q if q < 50 else 200 - 2 * q
        return [min(255.0, max(1.0, (v * factor + 50) // 100)) for v in _STD_LUMA_TABLE]

    return min(range(10, 100), key=lambda q: sum(abs(a - b) for a, b in zip(scaled(q), table)))


def _resave_differences(rgb, qualities: list[int], rows: int, cols: int, block: int):
    """For each candidate quality, how much re-saving the picture at that quality changes each `block` pixel tile.
    Returns an array of shape (qualities, rows, cols)."""
    import numpy as np
    from PIL import Image
    luma = np.asarray(rgb.convert("L"), dtype=np.float32)
    out = []
    for q in qualities:
        buf = io.BytesIO()
        rgb.save(buf, "JPEG", quality=q)
        buf.seek(0)
        again = np.asarray(Image.open(buf).convert("L"), dtype=np.float32)
        d = ((luma - again)[: rows * block, : cols * block]) ** 2
        out.append(d.reshape(rows, block, cols, block).mean(axis=(1, 3)))
    return np.stack(out)


def recompression(img, block: int = 16, step: int = 1, lowest: int = 40, hole_level: float = -0.1,
                  min_share: float = 0.45) -> dict:
    """JPEG ghost analysis. An image saved twice carries a trace of the first save: re-saving it at that earlier
    quality changes it least. A region pasted in from elsewhere never went through that first save, so it lacks
    the trace the rest of the image has. This looks for a compact region that lacks a trace the picture otherwise
    carries. It needs the picture to have been saved at least twice, and it cannot see a patch whose own earlier
    save is aligned with the picture's grid. Needs OpenCV (which brings NumPy)."""
    try:
        import cv2
        import numpy as np
    except ImportError:
        return {"available": False, "usable": False, "reason": "OpenCV is not installed"}
    quality = jpeg_quality(img) if img.format == "JPEG" else None
    if quality is None or quality < 60:
        return {"available": True, "usable": False, "reason": "not a JPEG saved at a high enough quality"}
    if img.width * img.height > RECOMPRESSION_MAX_PIXELS:
        return {"available": True, "usable": False, "reason": "too large for this check"}
    rgb = img.convert("RGB")
    luma = np.asarray(rgb.convert("L"), dtype=np.float32)
    rows, cols = luma.shape[0] // block, luma.shape[1] // block
    if rows < 8 or cols < 8:
        return {"available": True, "usable": False, "reason": "too small for this check"}
    qualities = list(range(lowest, quality - 1, step))
    stack = _resave_differences(rgb, qualities, rows, cols, block)
    low, high = stack.min(0), stack.max(0)
    normal = (stack - low) / (high - low + 1e-6)
    best_q = normal.argmin(0)
    gy, gx = np.gradient(luma[: rows * block, : cols * block])
    energy = (gx ** 2 + gy ** 2).reshape(rows, block, cols, block).mean(axis=(1, 3))
    informative = (energy > np.percentile(energy, 35)) & ((high - low) > 0.04 * np.maximum(high, 1e-6))
    n_informative = int(informative.sum())
    if n_informative < 60:
        return {"available": True, "usable": False, "reason": "too little texture for this check"}
    top = len(qualities) - 1
    counts = np.bincount(best_q[informative & (best_q < top)], minlength=len(qualities))
    if counts.sum() == 0:
        return {"available": True, "usable": True, "earlier_save": False, "share": 0.0, "score": 0.0}
    earlier = int(counts.argmax())
    share = float(((np.abs(best_q - earlier) <= 1) & (best_q < top) & informative).sum() / n_informative)
    result = {"available": True, "usable": True, "quality": quality, "earlier_quality": qualities[earlier],
              "share": round(share, 3), "earlier_save": share >= min_share, "score": 0.0}
    if share < min_share:
        return result
    evidence = ((stack[top] - stack[earlier]) / (stack[top] + stack[earlier] + 1e-6)).astype(np.float32)
    weight = informative.astype(np.float32)
    local = cv2.blur(np.where(informative, evidence, 0).astype(np.float32), (3, 3))
    density = cv2.blur(weight, (3, 3))
    smooth = np.where(density > 0.5, local / np.maximum(density, 1e-6), np.nan)
    hole = ((smooth < hole_level) & informative).astype(np.uint8)
    hole = cv2.morphologyEx(hole, cv2.MORPH_OPEN, np.ones((2, 2), np.uint8))
    count, labels, stats, _ = cv2.connectedComponentsWithStats(hole, connectivity=8)
    best = (0.0, None)
    for i in range(1, count):
        area, w, h = int(stats[i, cv2.CC_STAT_AREA]), int(stats[i, 2]), int(stats[i, 3])
        fraction = area / n_informative
        if area < 10 or area / max(1, w * h) < 0.5 or not 0.015 <= fraction <= 0.5:
            continue
        inside = float(np.nanmean(smooth[labels == i]))
        outside = float(np.nanmean(smooth[(labels != i) & informative]))
        score = fraction * (outside - inside)
        if score > best[0]:
            x, y = int(stats[i, 0]) * block, int(stats[i, 1]) * block
            best = (score, [x, y, x + w * block, y + h * block])
    result["score"] = round(best[0], 4)
    if best[1]:
        result["box"] = best[1]
    return result


def error_level(img, quality: int = 90, tile: int = 32) -> dict:
    """Error level analysis for a JPEG: re-save at a known quality and measure how much each tile changes.
    Regions pasted in from another image, or edited and saved separately, often re-compress differently from
    the rest of the picture. Returns the spread of per-tile error and the most unusual region."""
    from PIL import Image, ImageChops
    buf = io.BytesIO()
    img.convert("RGB").save(buf, "JPEG", quality=quality)
    buf.seek(0)
    again = Image.open(buf).convert("RGB")
    diff = ImageChops.difference(img.convert("RGB"), again).convert("L")
    w, h = diff.size
    scores: list[tuple[float, tuple[int, int, int, int]]] = []
    from PIL import ImageStat
    for top in range(0, h - tile + 1, tile):
        for left in range(0, w - tile + 1, tile):
            box = (left, top, left + tile, top + tile)
            scores.append((ImageStat.Stat(diff.crop(box)).mean[0], box))
    if len(scores) < 16:
        return {"tiles": len(scores), "usable": False}
    values = sorted(s for s, _ in scores)
    median = values[len(values) // 2]
    p99 = values[min(len(values) - 1, int(len(values) * 0.99))]
    top_score, top_box = max(scores, key=lambda s: s[0])
    ratio = p99 / max(median, 0.5)
    return {"tiles": len(scores), "usable": True, "median": round(median, 2), "p99": round(p99, 2),
            "max": round(top_score, 2), "ratio": round(ratio, 2), "hotspot": list(top_box)}


def copy_move(img, max_side: int = 1000, ratio: float = 0.6, min_inliers: int = 12, min_separation: float = 0.08) -> dict:
    """Copy-move check: does one region of the picture reappear elsewhere in it? Local features are matched against
    the same image, matches between points that sit far apart are kept, and a coherent shift, rotation or scale
    shared by many of them is reported. Uses OpenCV when installed and never raises.

    Repetitive subjects (tiles, text lines, fences, logos) match themselves legitimately, so a hit is a note for a
    reviewer to look at, not a finding."""
    try:
        import cv2
        import numpy as np
    except ImportError:
        return {"available": False, "usable": False, "note": "The image matcher is not installed."}
    try:
        gray = np.asarray(img.convert("L"))
        scale = min(1.0, max_side / max(gray.shape))
        if scale < 1.0:
            gray = cv2.resize(gray, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA)
        if min(gray.shape) < 64:
            return {"available": True, "usable": False, "note": "The image is too small."}
        sift = cv2.SIFT_create(nfeatures=4000)
        keypoints, desc = sift.detectAndCompute(gray, None)
        if desc is None or len(keypoints) < 40:
            return {"available": True, "usable": False, "note": "Too few distinctive features."}
        knn = cv2.BFMatcher(cv2.NORM_L2).knnMatch(desc, desc, k=4)
        sep = min_separation * max(gray.shape)
        src, dst = [], []
        for i, row in enumerate(knn):
            others = [m for m in row if m.trainIdx != i]
            if len(others) < 2 or others[0].distance >= ratio * others[1].distance:
                continue
            a, b = keypoints[i].pt, keypoints[others[0].trainIdx].pt
            if (a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2 >= sep ** 2:
                src.append(a)
                dst.append(b)
        if len(src) < min_inliers:
            return {"available": True, "usable": True, "pairs": len(src), "inliers": 0}
        src_a, dst_a = np.float32(src), np.float32(dst)
        _, mask = cv2.estimateAffinePartial2D(src_a, dst_a, method=cv2.RANSAC, ransacReprojThreshold=3.0)
        inliers = int(mask.sum()) if mask is not None else 0
        # Matches in both directions describe one copied region; count each source point once.
        picked = src_a[mask.ravel().astype(bool)] if mask is not None and inliers else np.empty((0, 2), np.float32)
        extent = float(np.ptp(picked, axis=0).max()) / max(gray.shape) if len(picked) else 0.0
        return {"available": True, "usable": True, "pairs": len(src), "inliers": inliers, "extent": round(extent, 3),
                "found": inliers >= min_inliers and extent >= 0.05}
    except Exception as exc:                                    # noqa: BLE001
        return {"available": True, "usable": False, "note": f"{type(exc).__name__}: {str(exc)[:100]}"}


def analyze_image(data: bytes, claimed_date: Optional[object] = None) -> dict:
    """Signals from one raster image: editing tags and timestamps, stripped metadata, error level analysis and
    any AI generation the file declares."""
    from PIL import Image
    Image.MAX_IMAGE_PIXELS = MAX_PIXELS
    flags: list[dict] = []
    details: dict = {}
    claimed = _day(claimed_date)
    img = Image.open(io.BytesIO(data))
    img.load()
    details.update({"format": img.format, "width": img.width, "height": img.height, "mode": img.mode})

    exif = img.getexif()
    software = str(exif.get(305) or img.info.get("Software") or "")
    make, model = str(exif.get(271) or ""), str(exif.get(272) or "")
    try:
        sub = exif.get_ifd(0x8769)
    except Exception:                                           # noqa: BLE001
        sub = {}
    original = _exif_dt(sub.get(0x9003) or sub.get(0x9004))
    modified = _exif_dt(exif.get(306))
    details.update({"software": software or None, "camera": " ".join(x for x in (make, model) if x) or None,
                    "taken": original.isoformat() if original else None,
                    "modified": modified.isoformat() if modified else None,
                    "has_gps": bool(exif.get_ifd(0x8825)) if exif else False})

    if software and _IMAGE_EDITORS.search(software):
        flags.append(_flag("image.editing_software", REVIEW,
                           f"The metadata names an image editor ({software}). Processing is not necessarily manipulation, "
                           "but the image is not an unprocessed original.", weak=True))
    if original and modified and modified > original + timedelta(days=1):
        flags.append(_flag("image.modified_after_capture", INFO,
                           f"Modified {(modified - original).days} day(s) after the capture time recorded in the file."))
    stamp = original or modified
    if claimed and stamp and stamp.date() > claimed + timedelta(days=1):
        flags.append(_flag("image.dated_after_publication", REVIEW,
                           f"The file's own timestamp ({stamp.date()}) is after the {claimed} it is said to date from."))
    if img.format in ("JPEG", "TIFF") and not exif and not software:
        flags.append(_flag("image.metadata_stripped", INFO,
                           "No EXIF metadata, as happens when a platform or tool strips it. Origin cannot be traced from the file."))

    if img.format == "JPEG":
        ela = error_level(img)
        details["error_level"] = ela
        # Measured on real photographs: it flagged 2% of unedited images and caught about 6% of pasted regions, so it
        # cannot decide anything. It is shown as a note to help a reviewer look, and never raises a review on its own.
        if ela.get("usable") and ela["ratio"] >= 4.5 and ela["p99"] >= 2.5:
            flags.append(_flag("image.error_level_outlier", INFO,
                               f"Some regions re-compress very differently from the rest (error level {ela['p99']} against a "
                               f"typical {ela['median']}, around {ela['hotspot']}). That can mean part of the image was edited, "
                               "or that it was heavily re-saved. This test cannot separate the two reliably; it is a note, not a finding."))
        ghost = recompression(img)
        details["recompression"] = ghost
        if ghost.get("score", 0.0) >= RECOMPRESSION_SCORE:
            where = ghost.get("box")
            flags.append(_flag("image.recompression_inconsistent", REVIEW,
                               "This picture carries the trace of an earlier save (quality about "
                               f"{ghost['earlier_quality']}), but one region{f' around {where}' if where else ''} does not. "
                               "A region pasted in from another image would lack that trace. Compare it with the original."))
    else:
        details["error_level"] = {"usable": False, "reason": "error level analysis applies to JPEG"}
    if img.width * img.height <= MAX_PIXELS // 4:
        match = copy_move(img)
        details["copy_move"] = match
        if match.get("found"):
            flags.append(_flag("image.copy_move", INFO,
                               f"{match['inliers']} features in one region match another region of the same image "
                               "with a consistent shift. A region may have been duplicated, but repeated patterns "
                               "(tiles, text, fences) match themselves legitimately. It is a note, not a finding."))
    return {"flags": flags, "details": details}


def ai_provenance(data: bytes) -> dict:
    """AI generation that the file itself declares: IPTC digital source type, generator names in the metadata
    and PNG text chunks. Absence proves nothing, since metadata is easily stripped."""
    declared: list[dict] = []
    for m in _DIGITAL_SOURCE.finditer(data):
        value = m.group(1).decode("ascii", "ignore")
        declared.append({"source": "iptc_digital_source_type", "value": value,
                         "ai": value.lower() in _AI_SOURCE_TYPES})
    texts: list[tuple[str, str]] = []
    try:
        from PIL import Image
        img = Image.open(io.BytesIO(data))
        for key, val in (getattr(img, "text", None) or {}).items():
            texts.append((f"png:{key}", str(val)))
        for key in ("Software", "Comment", "Description", "parameters", "prompt", "workflow"):
            if key in img.info:
                texts.append((f"info:{key}", str(img.info[key])))
        texts.append(("exif:Software", str(img.getexif().get(305) or "")))
    except Exception:                                           # noqa: BLE001 - not an image, or unreadable
        pass
    for where, text in texts:
        hit = _AI_GENERATORS.search(text)
        if hit:
            declared.append({"source": where, "value": hit.group(0), "ai": True})
        elif where in ("png:parameters", "png:prompt", "png:workflow", "info:parameters", "info:prompt", "info:workflow"):
            declared.append({"source": where, "value": "generation parameters present", "ai": True})
    return {"declared": declared, "ai_declared": any(d["ai"] for d in declared)}


# ----------------------------------------------------------------------------------------------- C2PA

_TAMPER_CODES = ("mismatch", "hash", "tamper", "malformed", "corrupt", "invalid")
_TRUST_CODES = ("untrusted", "expired", "notvalid", "unknown")


def summarise_manifest_store(store: dict) -> dict:
    """A short, stable summary of a C2PA manifest store as the SDK reports it."""
    active = store.get("active_manifest")
    manifest = (store.get("manifests") or {}).get(active) or {}
    sig = manifest.get("signature_info") or {}
    gen = manifest.get("claim_generator_info") or []
    generator = (gen[0].get("name") if gen and isinstance(gen[0], dict) else None) or manifest.get("claim_generator")

    actions: list[dict] = []
    for assertion in manifest.get("assertions") or []:
        if str(assertion.get("label", "")).startswith("c2pa.actions"):
            for act in (assertion.get("data") or {}).get("actions") or []:
                source_type = str(act.get("digitalSourceType") or "")
                actions.append({"action": act.get("action"), "software": act.get("softwareAgent") if not isinstance(
                    act.get("softwareAgent"), dict) else act["softwareAgent"].get("name"),
                    "digital_source_type": source_type.rsplit("/", 1)[-1] or None})
    ai_actions = [a for a in actions if (a["digital_source_type"] or "").lower() in _AI_SOURCE_TYPES]

    codes: list[str] = []
    for status in (store.get("validation_status") or []) + (manifest.get("validation_status") or []):
        code = status.get("code") if isinstance(status, dict) else str(status)
        if code:
            codes.append(code)
    state = "valid"
    if any(any(t in c.lower() for t in _TAMPER_CODES) and not any(t in c.lower() for t in _TRUST_CODES) for c in codes):
        state = "invalid"
    elif any(any(t in c.lower() for t in _TRUST_CODES) for c in codes):
        state = "untrusted_signer"
    return {"present": True, "trusted": state == "valid" and store.get("validation_state") == "Trusted",
            "generator": generator, "signed_by": sig.get("issuer") or sig.get("common_name"),
            "signed_at": sig.get("time"), "actions": actions, "ai_generated": bool(ai_actions),
            "ai_actions": ai_actions, "ingredients": len(manifest.get("ingredients") or []),
            "validation": state, "validation_codes": codes}


TRUST_ANCHORS_FILE = Path(__file__).resolve().parents[1] / "data" / "c2pa_trust_anchors.pem"


def trust_anchors() -> str:
    """Certificates a signer must chain to for its Content Credentials to count as trusted: the official C2PA
    Trust List shipped with the platform, plus any extra PEM file named by C2PA_EXTRA_TRUST_ANCHORS."""
    pems: list[str] = []
    for path in (TRUST_ANCHORS_FILE, os.environ.get("C2PA_EXTRA_TRUST_ANCHORS")):
        try:
            text = Path(path).read_text(encoding="utf-8") if path else ""
        except OSError:
            continue
        pems += re.findall(r"-----BEGIN CERTIFICATE-----.*?-----END CERTIFICATE-----", text, re.S)
    return "\n".join(pems) + "\n" if pems else ""


TRUST_LIST_MAX_AGE_DAYS = 180


def trust_list_age_days(today: Optional[date] = None) -> Optional[int]:
    """Days since the bundled trust list was retrieved, from its header line; None when it cannot be read."""
    try:
        head = TRUST_ANCHORS_FILE.read_text(encoding="utf-8")[:600]
    except OSError:
        return None
    m = re.search(r"retrieved (\d{4}-\d{2}-\d{2})", head)
    if not m:
        return None
    return ((today or datetime.now(timezone.utc).date()) - date.fromisoformat(m.group(1))).days


def trust_list_stale(today: Optional[date] = None) -> bool:
    """True when the bundled list is old enough that a newly added or revoked signer could be misjudged. Run
    scripts/refresh_c2pa_trust_list.py to renew it."""
    age = trust_list_age_days(today)
    return age is None or age > TRUST_LIST_MAX_AGE_DAYS


def read_c2pa(data: bytes, mime: str) -> dict:
    """Read Content Credentials from a file. Never raises: an unreadable manifest is reported as such."""
    try:
        import c2pa
    except ImportError:
        return {"available": False, "present": None, "note": "The C2PA reader is not installed."}
    try:
        anchors = trust_anchors()
        context = c2pa.Context.from_dict({"trust": {"trust_anchors": anchors}}) if anchors else None
    except Exception:                                           # noqa: BLE001 - without a list every signer is untrusted
        context = None
    try:
        reader = (c2pa.Reader(mime, io.BytesIO(data), context=context) if context
                  else c2pa.Reader(mime, io.BytesIO(data)))
        store = json.loads(reader.json())
    except Exception as exc:                                    # noqa: BLE001
        name = type(exc).__name__
        if "NotFound" in name or "no JUMBF" in str(exc) or "ManifestNotFound" in str(exc):
            return {"available": True, "present": False}
        return {"available": True, "present": None, "error": f"{name}: {str(exc)[:160]}"}
    out = summarise_manifest_store(store)
    out["available"] = True
    return out


# --------------------------------------------------------------------------------------------- report

def analyze(data: bytes, url: Optional[str] = None, claimed_date: Optional[object] = None,
            now: Optional[datetime] = None) -> dict:
    """The full report for one document or image."""
    if len(data) > MAX_BYTES:
        raise ValueError("file too large to analyse")
    kind = sniff(data)
    report: dict = {"url": url, "kind": kind, **fingerprint(data),
                    "analyzed_at": (now or datetime.now(timezone.utc)).isoformat(timespec="seconds"),
                    "flags": [], "details": {}, "limits": limits(), "capabilities": capabilities()}
    try:
        if kind == "pdf":
            part = analyze_pdf(data, claimed_date, now, _official(url))
        elif kind in ("jpeg", "png", "webp", "gif", "tiff"):
            part = analyze_image(data, claimed_date)
        else:
            part = {"flags": [_flag("file.unrecognised", INFO, "Not a PDF or a common image format; no checks applied.")],
                    "details": {}}
        report["flags"] += part["flags"]
        report["details"].update(part["details"])
    except Exception as exc:                                    # noqa: BLE001 - a broken file is itself a signal
        if kind == "pdf" and b"%%EOF" not in data[-2048:]:
            report["flags"].append(_flag("file.truncated", INFO,
                                         "The download ends before the PDF does (no end marker): an interrupted fetch, "
                                         "not evidence of tampering. It is fetched again on the next run."))
        else:
            report["flags"].append(_flag("file.unreadable", REVIEW,
                                         f"The file could not be parsed as a {kind} ({type(exc).__name__}). It may be damaged or crafted.",
                                         weak=True))

    if kind in _MIME and not any(f["id"].startswith("file.") for f in report["flags"]):   # one cause, one signal
        c2pa = read_c2pa(data, _MIME[kind])
        report["details"]["c2pa"] = c2pa
        if c2pa.get("present"):
            who = c2pa.get("signed_by") or "an unnamed signer"
            if c2pa["validation"] == "invalid":
                report["flags"].append(_flag("c2pa.invalid", REVIEW,
                                             "Content Credentials are present but do not verify: the content may have changed "
                                             f"after signing, or the manifest is damaged ({', '.join(c2pa['validation_codes'][:3])})."))
            elif c2pa["validation"] == "untrusted_signer":
                report["flags"].append(_flag("c2pa.untrusted_signer", INFO,
                                             f"Content Credentials from {who}; the signing certificate is not on a trust list."
                                             + (f" The bundled trust list is {trust_list_age_days()} days old, so a newer signer may "
                                                "be missing; refresh it with scripts/refresh_c2pa_trust_list.py."
                                                if trust_list_stale() else "")))
            else:
                report["flags"].append(_flag("c2pa.present", INFO, (
                    f"Carries Content Credentials from {who}, which verify and chain to the C2PA Trust List."
                    if c2pa.get("trusted") else f"Carries Content Credentials from {who} that verify.")))
            if c2pa["ai_generated"]:
                report["flags"].append(_flag("c2pa.ai_generated", REVIEW,
                                             "Its own Content Credentials record AI generation "
                                             f"({', '.join(sorted({a['digital_source_type'] for a in c2pa['ai_actions']}))})."))
        elif c2pa.get("present") is None and c2pa.get("error"):
            report["flags"].append(_flag("c2pa.unreadable", REVIEW, f"Content Credentials could not be read: {c2pa['error']}", weak=True))

    if kind in ("jpeg", "png", "webp", "gif", "tiff"):
        prov = ai_provenance(data)
        report["details"]["ai_provenance"] = prov
        if prov["ai_declared"] and not any(f["id"] == "c2pa.ai_generated" for f in report["flags"]):
            what = ", ".join(sorted({f"{d['value']} ({d['source']})" for d in prov["declared"] if d["ai"]}))
            report["flags"].append(_flag("ai.declared", REVIEW, f"The file's metadata declares AI generation: {what}."))

    triage(report["flags"])
    report["needs_review"] = _needs_review(report["flags"])
    report["auto_resolved"] = [f["id"] for f in report["flags"] if f.get("resolution")]
    return report


# ------------------------------------------------------------------------------------------- archive

def _read_archive(path: Path) -> list[dict]:
    try:
        return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
    except (OSError, ValueError):
        return []


def record(report: dict, path: Optional[Path] = None) -> dict:
    """Append this observation to the fingerprint archive and compare it with what the same URL served before.
    The archive holds hashes, the figures that appear in the text and flag details, never the document. A change in
    bytes alone (a re-export) is resolved automatically; a change in the figures is what reaches a person."""
    path = path or ARCHIVE_PATH
    url = report.get("url")
    earlier = [r for r in _read_archive(path) if url and r.get("url") == url]
    first, last = (earlier[0], earlier[-1]) if earlier else (None, None)
    details = report.get("details", {})
    text_sha, numbers = details.get("text_sha256"), details.get("numbers") or []
    changed = bool(last and last["sha256"] != report["sha256"])
    if changed:
        since = f"first recorded on {first['seen_at'][:10]}"
        if text_sha and last.get("text_sha256") == text_sha:
            report["flags"].append(_flag("source.reexported", INFO,
                                         f"The file at this address has different bytes from when it was {since}, but the "
                                         "extracted text is identical (a re-export, not a change of content)."))
        elif text_sha and last.get("numbers") is not None:
            was, now = Counter(last["numbers"]), Counter(numbers)
            added, removed = sorted((now - was).elements())[:8], sorted((was - now).elements())[:8]
            if added or removed:
                report["flags"].append(_flag("source.figures_changed", REVIEW,
                                             f"The document at this address changed after it was {since}. Figures added: "
                                             f"{', '.join(added) or 'none'}; removed: {', '.join(removed) or 'none'}."))
            else:
                report["flags"].append(_flag("source.wording_changed", REVIEW,
                                             f"The text at this address changed after it was {since}; the figures are the same.",
                                             weak=True))
        else:
            report["flags"].append(_flag("source.content_changed", REVIEW,
                                         f"The file at this address has different content from when it was {since} "
                                         f"(earlier fingerprint {last['sha256'][:12]}, now {report['sha256'][:12]}); "
                                         "there is no text to compare.", weak=True))
        triage(report["flags"])
        report["needs_review"] = _needs_review(report["flags"])
        report["auto_resolved"] = [f["id"] for f in report["flags"] if f.get("resolution")]
    if not earlier or changed:
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps({"url": url, "sha256": report["sha256"], "size": report["size"], "kind": report["kind"],
                                 "seen_at": report["analyzed_at"], "needs_review": report["needs_review"],
                                 "first_seen": first["seen_at"] if first else report["analyzed_at"],
                                 "text_sha256": text_sha, "numbers": numbers[:300],
                                 "flags": [{"id": f["id"], "severity": f["severity"], "detail": f["detail"][:240]}
                                           for f in report["flags"]]}) + "\n")
    report["first_seen"] = first["seen_at"] if first else report["analyzed_at"]
    return report


def check(data: bytes, url: Optional[str] = None, claimed_date: Optional[object] = None,
          archive: Optional[Path] = None, now: Optional[datetime] = None) -> dict:
    """Analyse a document and record its fingerprint. Never raises, so a caller in an ingest path can use it
    without risking the run."""
    if os.environ.get("DOCUMENT_FORENSICS", "1") == "0":        # kill switch: DOCUMENT_FORENSICS=0 turns every check off
        return {"url": url, "skipped": True, "flags": [], "needs_review": False}
    try:
        return record(analyze(data, url, claimed_date, now), archive)
    except Exception as exc:                                    # noqa: BLE001
        log.warning("document forensics failed for %s: %s", url, exc)
        return {"url": url, "error": f"{type(exc).__name__}: {str(exc)[:160]}", "flags": [], "needs_review": False}


OBSERVED_KINDS = ("pdf", "jpeg", "png", "webp", "gif", "tiff")
UPLOAD_MAX_BYTES = 15 * 1024 * 1024


def analyze_upload(data: bytes, filename: str = "", claimed_date: Optional[object] = None) -> dict:
    """The report for a file a reviewer uploads. Nothing is stored (an upload has no address to compare against), and
    every failure comes back as a plain message in `error` rather than an exception."""
    name = (filename or "")[:160]
    if not data:
        return {"filename": name, "error": "The file is empty."}
    if len(data) > UPLOAD_MAX_BYTES:
        return {"filename": name, "error": f"The file is larger than {UPLOAD_MAX_BYTES // (1024 * 1024)} MB."}
    kind = sniff(data[:16])
    if kind not in OBSERVED_KINDS:
        return {"filename": name, "error": "Only PDF files and images (JPEG, PNG, WebP, GIF, TIFF) can be checked."}
    try:
        report = analyze(data, None, claimed_date)
    except Exception as exc:                                    # noqa: BLE001
        log.warning("document forensics failed for upload %s: %s", name, exc)
        return {"filename": name, "error": "The file could not be analysed. It may be damaged or password protected."}
    report["filename"] = name
    report["url"] = None
    return report


def observe(data: bytes, url: Optional[str], claimed_date: Optional[object] = None) -> Optional[dict]:
    """The hook for fetch paths: check a downloaded PDF or image and record it. Does nothing for any other kind of
    file, never raises, and logs a warning when the document needs review."""
    try:
        if not url or sniff(data[:16]) not in OBSERVED_KINDS:
            return None
        report = check(data, url, claimed_date)
        if report.get("needs_review"):
            log.warning("document forensics flagged %s: %s", url,
                        ", ".join(f["id"] for f in report["flags"] if f["severity"] == REVIEW))
        return report
    except Exception as exc:                                    # noqa: BLE001 - evidence checks never stop a fetch
        log.warning("document forensics skipped for %s: %s", url, exc)
        return None


# ----------------------------------------------------------------------------------- read side

_index_cache: dict = {"key": None, "rows": {}}


def _latest(path: Optional[Path] = None) -> dict[str, dict]:
    """The newest archived check for each URL, re-read only when the archive file changes."""
    path = path or ARCHIVE_PATH
    try:
        stat = path.stat()
    except OSError:
        return {}
    key = (str(path), stat.st_mtime_ns, stat.st_size)
    if _index_cache["key"] != key:
        rows: dict[str, dict] = {}
        for row in _read_archive(path):
            if row.get("url"):
                rows[row["url"]] = row
        _index_cache.update(key=key, rows=rows)
    return _index_cache["rows"]


def _public(row: dict) -> dict:
    flags = [f for f in row.get("flags") or [] if isinstance(f, dict)]
    return {"url": row["url"], "kind": row.get("kind"), "checked_at": row.get("seen_at"),
            "first_seen": row.get("first_seen"), "sha256": row.get("sha256"),
            "needs_review": bool(row.get("needs_review")),
            "flags": [f for f in flags if f.get("severity") == REVIEW]}


def reviews_for(urls: Iterable[Optional[str]], path: Optional[Path] = None) -> Optional[dict]:
    """What the document checks found for these source URLs, or None when none of them were ever checked.
    `checked` counts documents inspected; `flagged` lists those with signals a person should look at. A document
    that was never fetched is simply absent: no entry means not checked, never means genuine."""
    latest = _latest(path)
    if not latest:
        return None
    rows = [latest[u] for u in dict.fromkeys(u for u in urls if u) if u in latest]
    if not rows:
        return None
    return {"checked": len(rows), "flagged": [_public(r) for r in rows if r.get("needs_review")],
            "note": "Automated signals for review, not verdicts. A document with no signal is not proved genuine."}


def review_lines(reviews: Optional[dict]) -> list[str]:
    """Plain sentences for text surfaces (briefs, reports): one per flagged document."""
    out = []
    for doc in (reviews or {}).get("flagged", []):
        reasons = "; ".join(f["detail"].rstrip(".") for f in doc["flags"][:2])
        out.append(f"A source document ({doc['url']}) carries signals for review: {reasons}.")
    return out


def review_rate(path: Optional[Path] = None) -> dict:
    """How many distinct documents the checks have looked at and what share reached a person. Measured over the
    archive, so the figure reflects real traffic and is the number to watch."""
    rows = list(_latest(path).values())
    flagged = sum(1 for r in rows if r.get("needs_review"))
    noted = sum(1 for r in rows if not r.get("needs_review") and any(f.get("severity") == INFO for f in r.get("flags") or []
                                                                      if isinstance(f, dict)))
    return {"documents": len(rows), "needs_review": flagged, "noted_only": noted,
            "clean": len(rows) - flagged - noted,
            "review_share": round(flagged / len(rows), 4) if rows else None}
