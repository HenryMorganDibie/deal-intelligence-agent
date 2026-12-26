#!/usr/bin/env python3
"""Benchmark for the document and image forensics checks.

    python scripts/forensics_benchmark.py [--photos DIR] [--authentic-pdfs DIR] [--seed 7] [--out report.json]

What it measures, and what it does not
--------------------------------------
Real tampered documents with known ground truth are not available, so this builds them: each technique below is
applied to genuine inputs by a script that knows exactly what it changed. That gives, for each technique, the share
the checks catch (recall) and, on untouched files, the share they wrongly raise (false positives). It does not give
the accuracy a reviewer would see on forgeries made by a person who is trying to avoid detection, and the photographs
come from one small public-domain set, so treat the figures as a regression gate and a floor, not as accuracy claims.

A technique counts as "noted" when its own flag appears at any severity, and as "escalated" when the report would
reach a person (a review-severity flag after triage).
"""
from __future__ import annotations

import argparse
import hashlib
import io
import json
import math
import random
import re
import sys
import tempfile
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Optional

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.engines import document_forensics as df  # noqa: E402

# Photographs that are repetitive by nature: a stress test for copy-move false positives.
_REPETITIVE = ("brick", "gravel", "grass", "chessboard", "text", "page", "logo", "coins", "phantom", "cell", "ihc",
               "microaneurysms", "horse", "clock_motion")


@dataclass
class Case:
    group: str                      # "pdf" or "image"
    technique: str                  # what was done; "authentic" for untouched files
    data: bytes
    expect: tuple[str, ...] = ()    # flag ids the technique should raise
    claimed_date: Optional[str] = None
    tags: tuple[str, ...] = ()
    by_design_note: bool = False    # a single weak cause: noted by design, never escalated on its own


@dataclass
class Tally:
    n: int = 0
    noted: int = 0
    escalated: int = 0
    any_review: int = 0
    unexpected: list = field(default_factory=list)
    by_design: bool = False
    by_flag: dict = field(default_factory=dict)


def wilson(k: int, n: int, z: float = 1.96) -> tuple[float, float]:
    if n == 0:
        return (0.0, 0.0)
    p = k / n
    d = 1 + z * z / n
    centre = (p + z * z / (2 * n)) / d
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return (max(0.0, centre - half), min(1.0, centre + half))


# ------------------------------------------------------------------------------------------------- PDF builders

def _pdf(text: str, *, producer: str = "Microsoft Word", creator: str = "Microsoft Word", js: Optional[str] = None,
         created: Optional[datetime] = None, modified: Optional[datetime] = None, raw: bool = False) -> bytes:
    from pypdf import PdfReader, PdfWriter
    from reportlab.pdfgen import canvas
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pageCompression=0)
    if raw:
        c.setProducer(producer)
    y = 760
    for line in text.split("\n"):
        c.drawString(72, y, line)
        y -= 18
    c.showPage()
    c.save()
    if raw:                                                     # the generator's own bytes, with a classic xref table
        return buf.getvalue()
    reader = PdfReader(io.BytesIO(buf.getvalue()))
    writer = PdfWriter(clone_from=reader)
    if js:
        from pypdf.generic import DictionaryObject, NameObject, TextStringObject      # add_js was removed in pypdf 7
        writer._root_object[NameObject("/OpenAction")] = DictionaryObject(
            {NameObject("/S"): NameObject("/JavaScript"), NameObject("/JS"): TextStringObject(js)})

    def stamp(d: datetime) -> str:
        return "D:" + d.strftime("%Y%m%d%H%M%S") + "Z"
    created = created or datetime(2025, 3, 3, 9, 0, 0)
    modified = modified or created
    writer.add_metadata({"/Producer": producer, "/Creator": creator, "/CreationDate": stamp(created),
                         "/ModDate": stamp(modified)})
    out = io.BytesIO()
    writer.write(out)
    return out.getvalue()


def _statement(rng: random.Random) -> str:
    rev, prof = rng.randint(100, 900), rng.randint(10, 99)
    return (f"Annual report {rng.randint(2019, 2025)}\nRevenue grew to {rev}.4 million\n"
            f"Profit after tax was {prof}.7 million\nTotal assets {rng.randint(1000, 9000)} million\n"
            f"Dividend per share {rng.randint(1, 9)}.5 cents")


def _append_revision(orig: bytes, old: bytes, new: bytes) -> bytes:
    """Append a PDF revision that replaces the content stream holding `old` with the same stream holding `new`,
    leaving the first version intact inside the file, as a real edit-and-save in an editor does."""
    for m in re.finditer(rb"(\d+) 0 obj\s*<<(?P<dict>(?:(?!endobj).)*?)>>\s*stream\r?\n(?P<body>.*?)endstream", orig, re.S):
        if old not in m.group("body"):
            continue
        num = int(m.group(1))
        body = m.group("body").replace(old, new).rstrip(b"\r\n")
        offset = len(orig)
        head = re.sub(rb"/Length\s+\d+", b"/Length %d" % len(body), m.group("dict"))
        obj = b"%d 0 obj\n<<%s>>\nstream\n%s\nendstream\nendobj\n" % (num, head, body)
        xref_at = offset + len(obj)
        prev = int(re.findall(rb"startxref\s+(\d+)", orig)[-1])
        root = re.findall(rb"/Root\s+(\d+ \d+ R)", orig)[-1]
        size = int(re.findall(rb"/Size\s+(\d+)", orig)[-1])
        tail = (b"xref\n0 1\n0000000000 65535 f \n%d 1\n%010d 00000 n \ntrailer\n<< /Size %d /Root %s /Prev %d >>\n"
                b"startxref\n%d\n%%%%EOF\n" % (num, offset, size, root, prev, xref_at))
        return orig + obj + tail
    raise ValueError("text not found in an uncompressed content stream")


def _sign(pdf: bytes) -> bytes:
    import datetime as _dt
    from cryptography import x509
    from cryptography.hazmat.primitives import hashes, serialization
    from cryptography.hazmat.primitives.asymmetric import rsa
    from cryptography.x509.oid import NameOID
    from pyhanko.pdf_utils.incremental_writer import IncrementalPdfFileWriter
    from pyhanko.sign import signers
    from pyhanko.sign.signers.pdf_signer import PdfSignatureMetadata, PdfSigner
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "Benchmark Issuer")])
    now = _dt.datetime.now(_dt.timezone.utc)
    cert = (x509.CertificateBuilder().subject_name(name).issuer_name(name).public_key(key.public_key())
            .serial_number(x509.random_serial_number()).not_valid_before(now - _dt.timedelta(days=1))
            .not_valid_after(now + _dt.timedelta(days=30))
            .add_extension(x509.BasicConstraints(ca=True, path_length=None), True).sign(key, hashes.SHA256()))
    with tempfile.TemporaryDirectory() as tmp:
        kp, cp = Path(tmp, "k.pem"), Path(tmp, "c.pem")
        kp.write_bytes(key.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8,
                                         serialization.NoEncryption()))
        cp.write_bytes(cert.public_bytes(serialization.Encoding.PEM))
        signer = signers.SimpleSigner.load(str(kp), str(cp), key_passphrase=None)
        out = PdfSigner(PdfSignatureMetadata(field_name="Sig1"), signer=signer).sign_pdf(
            IncrementalPdfFileWriter(io.BytesIO(pdf)))
    return out.getvalue()


def _append_to_signed(signed: bytes) -> bytes:
    from pyhanko.pdf_utils import generic
    from pyhanko.pdf_utils.incremental_writer import IncrementalPdfFileWriter
    writer = IncrementalPdfFileWriter(io.BytesIO(signed))
    writer.root["/Extra"] = generic.TextStringObject("changed")
    writer.update_root()
    out = io.BytesIO()
    writer.write(out)
    return out.getvalue()


def pdf_cases(n: int, rng: random.Random, real_pdfs: Optional[Path] = None) -> list[Case]:
    cases: list[Case] = []
    for _ in range(n):
        text = _statement(rng)
        base = _pdf(text, raw=True)
        cases.append(Case("pdf", "authentic", base, tags=("synthetic",)))
        cases.append(Case("pdf", "authentic", _pdf(text), tags=("synthetic",)))
        cases.append(Case("pdf", "authentic", _pdf(text, producer="LibreOffice 7.6", creator="Writer",
                                                   modified=datetime(2025, 3, 3, 9, 0, 40)), tags=("synthetic",)))
        old = re.search(rb"Revenue grew to (\d+\.\d) million", base).group(0)
        # Legitimate later revision that changes nothing (a form, an annotation, a re-sign): must not alarm.
        cases.append(Case("pdf", "authentic", _append_revision(base, old, old), tags=("synthetic", "identical_revision")))
        signed = _sign(base)
        cases.append(Case("pdf", "authentic", signed, tags=("synthetic", "valid_signature")))
        figure = re.search(rb"(\d+)\.(\d) million", old)
        changed = old.replace(figure.group(0), b"%d.%d million" % (int(figure.group(1)) + 400, int(figure.group(2))))
        cases.append(Case("pdf", "figure_edited_in_new_revision", _append_revision(base, old, changed),
                          ("pdf.figures_changed_in_revision",)))
        flipped = signed.replace(old, changed, 1) if old in signed else signed
        cases.append(Case("pdf", "signed_then_content_altered", flipped, ("pdf.signature_invalid",)))
        cases.append(Case("pdf", "signed_then_revision_appended", _append_to_signed(signed), ("pdf.modified_after_signing",)))
        cases.append(Case("pdf", "javascript_injected", _pdf(text, js="this.print();"), ("pdf.javascript",)))
        cases.append(Case("pdf", "creation_date_in_future",
                          _pdf(text, created=datetime.now(timezone.utc).replace(tzinfo=None) + timedelta(days=90)),
                          ("pdf.created_in_future",)))
        cases.append(Case("pdf", "edited_after_stated_publication",
                          _pdf(text, created=datetime(2025, 3, 3), modified=datetime(2025, 6, 20)),
                          ("pdf.modified_after_publication",), claimed_date="2025-03-03", by_design_note=True))
        cases.append(Case("pdf", "online_editor_producer", _pdf(text, producer="iLovePDF"), ("pdf.editing_tool",), by_design_note=True))
        cases.append(Case("pdf", "editor_plus_late_edit_one_cause",
                          _pdf(text, producer="iLovePDF", created=datetime(2025, 3, 3), modified=datetime(2025, 6, 20)),
                          ("pdf.editing_tool", "pdf.modified_after_publication"), claimed_date="2025-03-03", by_design_note=True))
        reworded = _append_revision(_pdf(text, raw=True, producer="iLovePDF"), b"Revenue grew", b"Revenue fell ")
        cases.append(Case("pdf", "editor_plus_reworded_revision_two_causes", reworded,
                          ("pdf.editing_tool", "pdf.wording_changed_in_revision")))
    if real_pdfs and real_pdfs.is_dir():
        for path in sorted(real_pdfs.glob("**/*.pdf"))[:200]:
            try:
                cases.append(Case("pdf", "authentic", path.read_bytes(), tags=("real", path.name)))
            except OSError:
                continue
    return cases


# ----------------------------------------------------------------------------------------------- image builders

def _load_photos(folder: Path) -> list[tuple[str, "object"]]:
    from PIL import Image
    out = []
    for path in sorted(folder.glob("**/*")):
        if path.suffix.lower() not in (".png", ".jpg", ".jpeg"):
            continue
        try:
            img = Image.open(path).convert("RGB")
        except OSError:
            continue
        if min(img.size) < 256:
            continue
        out.append((path.stem, img))
    return out


def _jpeg(img, quality: int = 90, exif: Optional[bytes] = None, xmp: Optional[bytes] = None) -> bytes:
    buf = io.BytesIO()
    kwargs = {"quality": quality}
    if exif:
        kwargs["exif"] = exif
    if xmp:
        kwargs["xmp"] = xmp
    img.save(buf, "JPEG", **kwargs)
    return buf.getvalue()


def _reopen(data: bytes):
    from PIL import Image
    return Image.open(io.BytesIO(data)).convert("RGB")


def image_cases(photos: list, per_photo: int, rng: random.Random) -> list[Case]:
    from PIL import Image, ImageDraw
    cases: list[Case] = []
    for idx, (name, img) in enumerate(photos):
        w, h = img.size
        repetitive = any(k in name for k in _REPETITIVE)
        tag = ("repetitive",) if repetitive else ("photo",)
        cases.append(Case("image", "authentic", _jpeg(img, 90), tags=tag + (name,)))
        cases.append(Case("image", "authentic", _jpeg(img, 75), tags=tag + (name, "lower_quality")))
        # Genuine images are often saved more than once (a camera, then a platform): these must not look like splices.
        for first, final in ((85, 90), (70, 90), (80, 95)):
            cases.append(Case("image", "authentic", _jpeg(_reopen(_jpeg(img, first)), final), tags=tag + (name, f"saved_{first}_then_{final}")))
        if repetitive:
            continue                     # tampering is built only from real photographs
        donor = photos[(idx + 1) % len(photos)][1].resize((w, h))
        for _ in range(per_photo):
            pw, ph = int(w * rng.uniform(0.18, 0.3)), int(h * rng.uniform(0.18, 0.3))
            dx, dy = rng.randint(0, w - pw), rng.randint(0, h - ph)
            sx, sy = rng.randint(0, w - pw), rng.randint(0, h - ph)
            patch = donor.crop((sx, sy, sx + pw, sy + ph))
            first, final = rng.choice([(85, 90), (80, 90), (75, 90), (85, 95), (80, 95)])
            # Splice: a patch from another photograph, pasted into a photograph that was saved once already.
            base = _reopen(_jpeg(img, first))
            spliced = base.copy()
            spliced.paste(patch, (dx, dy))
            cases.append(Case("image", "splice_from_other_photo", _jpeg(spliced, final), ("image.recompression_inconsistent",), tags=(name,)))
            # The same with an irregular (elliptical) outline, as a person cutting around an object would make.
            mask = Image.new("L", patch.size, 0)
            ImageDraw.Draw(mask).ellipse((0, 0, patch.width - 1, patch.height - 1), fill=255)
            cut = _reopen(_jpeg(img, first)).copy()
            cut.paste(patch, (dx, dy), mask)
            cases.append(Case("image", "splice_irregular_outline", _jpeg(cut, final), ("image.recompression_inconsistent",), tags=(name,)))
            # The patch is rescaled first, so it matches nothing of the picture's own grid.
            resized = patch.resize((max(16, int(pw * rng.uniform(0.8, 1.2))), max(16, int(ph * rng.uniform(0.8, 1.2)))))
            scaled = _reopen(_jpeg(img, first)).copy()
            scaled.paste(resized, (min(dx, w - resized.width), min(dy, h - resized.height)))
            cases.append(Case("image", "splice_rescaled_patch", _jpeg(scaled, final), ("image.recompression_inconsistent",), tags=(name,)))
            # Out of scope by construction: the picture was never saved before, so there is no earlier save to be missing.
            raw = img.copy()
            raw.paste(_reopen(_jpeg(patch, 80)), (dx, dy))
            cases.append(Case("image", "splice_into_never_saved_image", _jpeg(raw, 90), ("image.recompression_inconsistent",), tags=(name,)))
            # Copy-move: one region of the photograph duplicated elsewhere in it.
            moved = img.copy()
            sx, sy = rng.randint(0, w - pw), rng.randint(0, h - ph)
            while True:
                tx, ty = rng.randint(0, w - pw), rng.randint(0, h - ph)
                if abs(tx - sx) > pw or abs(ty - sy) > ph:
                    break
            moved.paste(img.crop((sx, sy, sx + pw, sy + ph)), (tx, ty))
            cases.append(Case("image", "copy_move_within_photo", _jpeg(moved, 90), ("image.copy_move",), tags=(name,)))
            # Copy-move after a rotation and scale of the duplicated patch: harder than a plain copy.
            twisted = img.copy()
            patch = img.crop((sx, sy, sx + pw, sy + ph)).rotate(rng.choice([-12, 8, 15]), expand=True).resize(
                (int(pw * rng.uniform(0.85, 1.15)), int(ph * rng.uniform(0.85, 1.15))))
            twisted.paste(patch, (min(tx, w - patch.width), min(ty, h - patch.height)))
            cases.append(Case("image", "copy_move_rotated_scaled", _jpeg(twisted, 90), ("image.copy_move",), tags=(name,)))
        xmp = (b'<?xpacket begin="" id="W5M0MpCehiHzreSzNTczkc9d"?><x:xmpmeta xmlns:x="adobe:ns:meta/">'
               b'<rdf:RDF xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#"><rdf:Description '
               b'xmlns:Iptc4xmpExt="http://iptc.org/std/Iptc4xmpExt/2008-02-29/" '
               b'Iptc4xmpExt:DigitalSourceType="http://cv.iptc.org/newscodes/digitalsourcetype/trainedAlgorithmicMedia"/>'
               b'</rdf:RDF></x:xmpmeta><?xpacket end="w"?>')
        cases.append(Case("image", "declared_ai_generated", _jpeg(img, 90, xmp=xmp), ("ai.declared",), tags=(name,)))
        exif = Image.Exif()
        exif[305] = "Adobe Photoshop 25.1"
        cases.append(Case("image", "editor_named_in_metadata", _jpeg(img, 90, exif=exif.tobytes()), ("image.editing_software",), tags=(name,), by_design_note=True))
    return cases


# ------------------------------------------------------------------------------------------------------ running

def run(cases: list[Case]) -> dict:
    tallies: dict[tuple[str, str], Tally] = {}
    for case in cases:
        report = df.analyze(case.data, claimed_date=case.claimed_date)
        flags = {f["id"]: f for f in report["flags"]}
        key = (case.group, case.technique)
        t = tallies.setdefault(key, Tally())
        t.n += 1
        t.by_design = t.by_design or case.by_design_note
        reviewed = any(f["severity"] == df.REVIEW for f in report["flags"])
        t.any_review += reviewed
        if case.technique == "authentic":
            # A false positive is any review-severity flag, or a note from one of the detectors under test.
            noisy = [i for i, f in flags.items() if f["severity"] == df.REVIEW or i in ("image.error_level_outlier", "image.copy_move", "image.recompression_inconsistent")]
            for i in noisy:
                t.by_flag[i] = t.by_flag.get(i, 0) + 1
            t.noted += bool(noisy)
            t.escalated += reviewed
            if noisy:
                t.unexpected.append({"flags": noisy, "tags": list(case.tags)[:2]})
        else:
            present = [i for i in case.expect if i in flags]
            t.noted += bool(present)
            t.escalated += any(flags[i]["severity"] == df.REVIEW for i in present)
    rows = []
    for (group, technique), t in sorted(tallies.items(), key=lambda kv: (kv[0][0], kv[0][1] != "authentic", kv[0][1])):
        lo, hi = wilson(t.escalated, t.n)
        nlo, nhi = wilson(t.noted, t.n)
        rows.append({"group": group, "technique": technique, "n": t.n, "noted": t.noted, "noted_pct": round(100 * t.noted / t.n, 1),
                     "noted_ci": [round(100 * nlo, 1), round(100 * nhi, 1)], "escalated": t.escalated,
                     "escalated_pct": round(100 * t.escalated / t.n, 1), "escalated_ci": [round(100 * lo, 1), round(100 * hi, 1)],
                     "noted_only_by_design": t.by_design, "false_alarms_by_flag": t.by_flag,
                     "examples_of_false_alarms": t.unexpected[:4] if technique == "authentic" else []})
    return {"rows": rows}


def render(result: dict) -> str:
    lines = [f"{'group':6} {'technique':34} {'n':>4} {'noted':>14} {'reaches a person':>20}"]
    for r in result["rows"]:
        label = "authentic (false alarms)" if r["technique"] == "authentic" else r["technique"]
        if r["noted_only_by_design"]:
            label += " *"
        lines.append(f"{r['group']:6} {label:34} {r['n']:>4} {r['noted_pct']:>6}% [{r['noted_ci'][0]:>4},{r['noted_ci'][1]:>5}] "
                     f"{r['escalated_pct']:>6}% [{r['escalated_ci'][0]:>4},{r['escalated_ci'][1]:>5}]")
    lines.append("* a single weak cause: noted by design and never escalated on its own")
    return "\n".join(lines)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--photos", type=Path, help="a folder of real photographs (PNG or JPEG)")
    ap.add_argument("--authentic-pdfs", type=Path, help="a folder of PDFs presumed genuine, to measure false alarms")
    ap.add_argument("--pdfs", type=int, default=12, help="how many generated documents per technique")
    ap.add_argument("--per-photo", type=int, default=3)
    ap.add_argument("--seed", type=int, default=7)
    ap.add_argument("--out", type=Path)
    args = ap.parse_args()
    rng = random.Random(args.seed)
    cases = pdf_cases(args.pdfs, rng, args.authentic_pdfs)
    if args.photos:
        cases += image_cases(_load_photos(args.photos), args.per_photo, rng)
    result = run(cases)
    result["seed"], result["corpus_sha256"] = args.seed, hashlib.sha256(b"".join(c.data for c in cases)).hexdigest()[:16]
    print(render(result))
    if args.out:
        args.out.write_text(json.dumps(result, indent=1) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
