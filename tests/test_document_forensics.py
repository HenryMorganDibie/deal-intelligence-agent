import io
import json
import random
import re
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest
from PIL import Image, PngImagePlugin

from src.engines import document_forensics as df

NOW = datetime(2026, 12, 26, 12, 0, tzinfo=timezone.utc)


def _pdf(info: str = "", text: str = "Annual report 2025 revenue grew") -> bytes:
    """A small but valid single-page PDF with a text layer and the given /Info entries."""
    stream = f"BT /F1 12 Tf 72 720 Td ({text}) Tj ET".encode()
    objs = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >>",
        b"<< /Length " + str(len(stream)).encode() + b" >>\nstream\n" + stream + b"\nendstream",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
        ("<< " + info + " >>").encode(),
    ]
    out, offsets = bytearray(b"%PDF-1.4\n"), []
    for i, body in enumerate(objs, 1):
        offsets.append(len(out))
        out += f"{i} 0 obj\n".encode() + body + b"\nendobj\n"
    xref = len(out)
    out += f"xref\n0 {len(objs) + 1}\n".encode() + b"0000000000 65535 f \n"
    for off in offsets:
        out += f"{off:010d} 00000 n \n".encode()
    out += f"trailer\n<< /Size {len(objs) + 1} /Root 1 0 R /Info 6 0 R >>\nstartxref\n{xref}\n%%EOF\n".encode()
    return bytes(out)


def _amend(original: bytes, new_text: str) -> bytes:
    """An incremental update that replaces the page text, the way an edit to a saved PDF is recorded."""
    prev = int(re.search(rb"startxref\n(\d+)", original).group(1))
    stream = f"BT /F1 12 Tf 72 720 Td ({new_text}) Tj ET".encode()
    out = bytearray(original)
    offset = len(out)
    out += b"4 0 obj\n<< /Length " + str(len(stream)).encode() + b" >>\nstream\n" + stream + b"\nendstream\nendobj\n"
    xref = len(out)
    out += b"xref\n4 1\n" + f"{offset:010d} 00000 n \n".encode()
    out += f"trailer\n<< /Size 7 /Root 1 0 R /Info 6 0 R /Prev {prev} >>\nstartxref\n{xref}\n%%EOF\n".encode()
    return bytes(out)


def _ids(report):
    return {f["id"] for f in report["flags"]}


# ----------------------------------------------------------------------------------------------- PDF

def test_clean_exported_pdf_raises_no_review_flag():
    data = _pdf("/Producer (Microsoft Word) /CreationDate (D:20260105090000) /ModDate (D:20260105090000)")
    report = df.analyze(data, claimed_date="2026-01-06", now=NOW)
    assert report["kind"] == "pdf" and not report["needs_review"]
    assert report["details"]["producer"] == "Microsoft Word" and report["details"]["pages"] == 1


def test_a_single_weak_signal_is_noted_but_not_escalated():
    data = _pdf("/Producer (iLovePDF) /CreationDate (D:20260105090000)")
    report = df.analyze(data, now=NOW)
    flag = next(f for f in report["flags"] if f["id"] == "pdf.editing_tool")
    assert flag["severity"] == df.INFO and "single weak signal" in flag["resolution"]
    assert not report["needs_review"] and report["auto_resolved"] == ["pdf.editing_tool"]


def test_weak_signals_with_one_cause_count_once():
    data = _pdf("/Producer (iLovePDF) /CreationDate (D:20260105090000) /ModDate (D:20260120090000)")
    report = df.analyze(data, now=NOW)
    assert {"pdf.editing_tool", "pdf.modified_after_creation"} <= _ids(report) and not report["needs_review"]


def test_weak_signals_from_independent_causes_are_escalated():
    clean = _pdf("/Producer (iLovePDF) /CreationDate (D:20260105090000)", text="Revenue 120 million grew")
    report = df.analyze(_amend(clean, "Revenue 120 million fell"), now=NOW)
    assert report["needs_review"] and {"pdf.editing_tool", "pdf.wording_changed_in_revision"} <= _ids(report)
    assert all("independent weak signals agree" in f["detail"] for f in report["flags"] if f["severity"] == df.REVIEW)


def test_marker_bytes_inside_compressed_streams_are_not_active_content():
    base = _pdf("/Producer (Microsoft Word) /CreationDate (D:20260105090000)")
    noisy = base.replace(b"BT /F1", b"BT /F1").replace(b"endobj\n", b"endobj\n", 1) + b""
    noisy = noisy.replace(b"stream\n", b"stream\n/JS /Launch /EmbeddedFile garbage ", 1)
    assert not df.analyze(noisy, now=NOW)["needs_review"]


def test_routine_resave_on_an_official_host_is_not_counted(monkeypatch):
    monkeypatch.setattr(df, "_official", lambda url: True)
    data = _pdf("/Producer (Adobe Acrobat Pro) /CreationDate (D:20260105090000) /ModDate (D:20260120090000)")
    report = df.analyze(data, url="https://ngxgroup.com/f.pdf", now=NOW)
    assert not report["needs_review"] and report["details"]["official_host"]


def test_revision_with_identical_text_is_resolved_automatically():
    clean = _pdf("/Producer (Microsoft Word) /CreationDate (D:20260105090000)", text="Revenue 120 million")
    report = df.analyze(_amend(clean, "Revenue 120 million"), now=NOW)
    flag = next(f for f in report["flags"] if f["id"] == "pdf.appended_revisions")
    assert flag["severity"] == df.INFO and not report["needs_review"]
    assert report["details"]["revision_check"]["status"] == "identical"


def test_revision_that_changed_a_figure_shows_exactly_which():
    clean = _pdf("/Producer (Microsoft Word) /CreationDate (D:20260105090000)", text="Revenue 120 million")
    report = df.analyze(_amend(clean, "Revenue 210 million"), now=NOW)
    flag = next(f for f in report["flags"] if f["id"] == "pdf.figures_changed_in_revision")
    assert report["needs_review"] and "Added: 210" in flag["detail"] and "Removed: 120" in flag["detail"]


def test_revision_that_only_changed_wording_is_a_single_weak_signal():
    clean = _pdf("/Producer (Microsoft Word) /CreationDate (D:20260105090000)", text="Revenue 120 million grew")
    report = df.analyze(_amend(clean, "Revenue 120 million fell"), now=NOW)
    assert "pdf.wording_changed_in_revision" in _ids(report) and not report["needs_review"]       # one cause, noted only


def test_dates_after_the_claimed_publication_date_are_flagged():
    data = _pdf("/Producer (Microsoft Word) /CreationDate (D:20261210090000) /ModDate (D:20261220090000)")
    ids = _ids(df.analyze(data, claimed_date="2026-01-06", now=NOW))
    assert {"pdf.created_after_publication", "pdf.modified_after_publication"} <= ids


def test_future_creation_date_and_missing_dates():
    assert "pdf.created_in_future" in _ids(df.analyze(_pdf("/CreationDate (D:20290101000000)"), now=NOW))
    assert "pdf.no_creation_date" in _ids(df.analyze(_pdf("/Producer (X)"), now=NOW))


def test_active_content_is_flagged_but_a_plain_open_destination_is_not():
    base = _pdf("/Producer (Microsoft Word) /CreationDate (D:20260105090000)")
    js = base.replace(b"/Type /Catalog", b"/Type /Catalog /OpenAction << /S /JavaScript /JS (app.alert(1)) >>")
    assert "pdf.javascript" in _ids(df.analyze(js, now=NOW)) and df.analyze(js, now=NOW)["needs_review"]
    launch = base.replace(b"/Type /Catalog", b"/Type /Catalog /OpenAction << /S /Launch /F (cmd.exe) >>")
    assert {"pdf.launch_action", "pdf.auto_action"} <= _ids(df.analyze(launch, now=NOW))
    plain = base.replace(b"/Type /Catalog", b"/Type /Catalog /OpenAction [3 0 R /Fit]")
    assert not df.analyze(plain, now=NOW)["needs_review"]


def test_attachments_are_noted_and_executables_are_reviewed():
    base = _pdf("/Producer (Microsoft Word) /CreationDate (D:20260105090000)")
    sheet = base.replace(b"/Type /Catalog", b"/Type /Catalog /Names << /EmbeddedFiles << /Names [(model.xlsx) 9 0 R] >> >>") + b"/EmbeddedFile"
    assert "pdf.embedded_file" in _ids(df.analyze(sheet, now=NOW)) and not df.analyze(sheet, now=NOW)["needs_review"]
    exe = base + b"/EmbeddedFile (setup.exe)"
    assert df.analyze(exe, now=NOW)["needs_review"]


def test_image_only_pdf_is_noted():
    data = _pdf("/Producer (Scanner) /CreationDate (D:20260105090000)", text="")
    assert "pdf.image_only" in _ids(df.analyze(data, now=NOW))


def test_truncated_download_is_a_transient_note_and_a_crafted_file_alone_is_not_escalated():
    cut = df.analyze(_pdf("/Producer (Word)")[:300], now=NOW)
    assert "file.truncated" in _ids(cut) and not cut["needs_review"]
    broken = df.analyze(b"%PDF-1.7\nnot a real pdf\n%%EOF", now=NOW)
    assert "file.unreadable" in _ids(broken) and not broken["needs_review"]       # one weak signal


# --------------------------------------------------------------------------------------------- images

def _photo(seed: int = 1, size: int = 512) -> Image.Image:
    """A gradient with sensor-like noise, deterministic for a seed."""
    rng = random.Random(seed)
    noise = Image.frombytes("RGB", (size, size), rng.randbytes(size * size * 3))
    gradient = Image.merge("RGB", [Image.linear_gradient("L").resize((size, size)),
                                   Image.linear_gradient("L").rotate(90).resize((size, size)),
                                   Image.linear_gradient("L").rotate(45).resize((size, size))])
    return Image.blend(gradient, noise, 0.1)


def _jpeg(img: Image.Image, quality: int, **kw) -> bytes:
    buf = io.BytesIO()
    img.save(buf, "JPEG", quality=quality, **kw)
    return buf.getvalue()


def test_unedited_jpeg_has_no_error_level_outlier():
    data = _jpeg(Image.open(io.BytesIO(_jpeg(_photo(), 75))), 75)
    report = df.analyze(data, now=NOW)
    assert "image.error_level_outlier" not in _ids(report)
    assert report["details"]["error_level"]["usable"]


def test_pasted_region_with_a_different_compression_history_is_flagged():
    original = Image.open(io.BytesIO(_jpeg(_photo(1), 60)))
    patch = Image.open(io.BytesIO(_jpeg(_photo(7), 98))).crop((0, 0, 96, 96))
    original.paste(patch, (200, 200))
    report = df.analyze(_jpeg(original, 98), now=NOW)
    assert "image.error_level_outlier" in _ids(report)
    x, y, *_ = report["details"]["error_level"]["hotspot"]
    assert 160 <= x <= 320 and 160 <= y <= 320


def test_editing_software_in_exif_is_flagged_and_stripped_metadata_is_noted():
    exif = Image.Exif()
    exif[305] = "Adobe Photoshop 25.0"
    assert "image.editing_software" in _ids(df.analyze(_jpeg(_photo(), 85, exif=exif), now=NOW))
    assert "image.metadata_stripped" in _ids(df.analyze(_jpeg(_photo(), 85), now=NOW))


def test_image_dated_after_its_claimed_date():
    exif = Image.Exif()
    exif[306] = "2026:12:20 10:00:00"
    ids = _ids(df.analyze(_jpeg(_photo(), 85, exif=exif), claimed_date="2026-01-01", now=NOW))
    assert "image.dated_after_publication" in ids


# ----------------------------------------------------------------------------------------- AI origin

def test_png_generation_parameters_are_declared_ai():
    meta = PngImagePlugin.PngInfo()
    meta.add_text("parameters", "a harbour at dawn, Steps: 20, Sampler: Euler a")
    buf = io.BytesIO()
    Image.new("RGB", (64, 64), "teal").save(buf, "PNG", pnginfo=meta)
    report = df.analyze(buf.getvalue(), now=NOW)
    assert "ai.declared" in _ids(report) and report["needs_review"]


def test_iptc_digital_source_type_in_xmp_is_declared_ai():
    xmp = (b'<x:xmpmeta xmlns:x="adobe:ns:meta/"><rdf:RDF xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#">'
           b'<rdf:Description xmlns:Iptc4xmpExt="http://iptc.org/std/Iptc4xmpExt/2008-02-29/" '
           b'Iptc4xmpExt:DigitalSourceType="http://cv.iptc.org/newscodes/digitalsourcetype/trainedAlgorithmicMedia"/>'
           b'</rdf:RDF></x:xmpmeta>')
    prov = df.ai_provenance(_jpeg(_photo(), 85, xmp=xmp))
    assert prov["ai_declared"] and prov["declared"][0]["value"] == "trainedAlgorithmicMedia"


def test_camera_original_marker_is_not_called_ai():
    xmp = b'DigitalSourceType="http://cv.iptc.org/newscodes/digitalsourcetype/digitalCapture"'
    prov = df.ai_provenance(_jpeg(_photo(), 85, xmp=xmp))
    assert prov["declared"] and not prov["ai_declared"]


def test_generator_name_in_software_tag():
    exif = Image.Exif()
    exif[305] = "Midjourney"
    assert df.ai_provenance(_jpeg(_photo(), 85, exif=exif))["ai_declared"]


# ------------------------------------------------------------------------------------------- C2PA

def _store(codes=(), actions=None):
    return {"active_manifest": "urn:uuid:1", "validation_status": [{"code": c} for c in codes],
            "manifests": {"urn:uuid:1": {
                "claim_generator_info": [{"name": "Example Editor", "version": "1.0"}],
                "signature_info": {"issuer": "Example CA", "time": "2026-12-01T10:00:00+00:00"},
                "assertions": [{"label": "c2pa.actions.v2", "data": {"actions": actions or [{"action": "c2pa.created"}]}}]}}}


def test_manifest_summary_valid_untrusted_invalid_and_ai():
    ok = df.summarise_manifest_store(_store())
    assert ok["validation"] == "valid" and ok["signed_by"] == "Example CA" and ok["generator"] == "Example Editor"
    assert df.summarise_manifest_store(_store(["signingCredential.untrusted"]))["validation"] == "untrusted_signer"
    assert df.summarise_manifest_store(_store(["assertion.dataHash.mismatch"]))["validation"] == "invalid"
    ai = df.summarise_manifest_store(_store(actions=[{
        "action": "c2pa.created",
        "digitalSourceType": "http://cv.iptc.org/newscodes/digitalsourcetype/trainedAlgorithmicMedia",
        "softwareAgent": {"name": "Some Generator"}}]))
    assert ai["ai_generated"] and ai["actions"][0]["software"] == "Some Generator"


def test_unsigned_image_reports_no_credentials():
    result = df.read_c2pa(_jpeg(_photo(), 85), "image/jpeg")
    assert result.get("present") is False or result.get("available") is False


def test_report_flags_invalid_and_ai_credentials(monkeypatch):
    monkeypatch.setattr(df, "read_c2pa", lambda data, mime: df.summarise_manifest_store(_store(
        ["assertion.dataHash.mismatch"], [{"action": "c2pa.created", "digitalSourceType": "x/trainedAlgorithmicMedia"}])) | {"available": True})
    ids = _ids(df.analyze(_jpeg(_photo(), 85), now=NOW))
    assert {"c2pa.invalid", "c2pa.ai_generated"} <= ids


# ----------------------------------------------------------------------------------------- archive

def test_a_url_serving_different_figures_is_flagged_but_a_reexport_is_not(tmp_path):
    log = tmp_path / "fp.jsonl"
    url = "https://x.example/a.pdf"

    def doc(text, producer="Word"):
        return _pdf(f"/Producer ({producer}) /CreationDate (D:20260105090000)", text=text)
    first = df.check(doc("Revenue 120 million"), url=url, archive=log, now=NOW)
    assert not first["needs_review"] and first["details"]["numbers"] == ["120"]
    assert not df.check(doc("Revenue 120 million"), url=url, archive=log, now=NOW)["needs_review"]
    reexport = df.check(doc("Revenue 120 million", producer="Word 365"), url=url, archive=log, now=NOW)
    assert "source.reexported" in _ids(reexport) and not reexport["needs_review"]
    changed = df.check(doc("Revenue 210 million"), url=url, archive=log, now=NOW)
    flag = next(f for f in changed["flags"] if f["id"] == "source.figures_changed")
    assert changed["needs_review"] and "added: 210" in flag["detail"] and "removed: 120" in flag["detail"]


def test_review_rate_counts_what_reaches_a_person(tmp_path, monkeypatch):
    log = tmp_path / "fp.jsonl"
    monkeypatch.setattr(df, "ARCHIVE_PATH", log)
    ok = _pdf("/Producer (Word) /CreationDate (D:20260105090000)")
    df.check(ok, url="https://x.example/1.pdf", archive=log, now=NOW)
    df.check(_pdf("/Producer (iLovePDF) /CreationDate (D:20260105090000)"), url="https://x.example/2.pdf", archive=log, now=NOW)
    df.check(_amend(ok, "Revenue 9"), url="https://x.example/3.pdf", archive=log, now=NOW)
    rate = df.review_rate(log)
    assert rate["documents"] == 3 and rate["needs_review"] == 1 and rate["noted_only"] == 1 and rate["review_share"] == 0.3333


def test_check_never_raises_on_hostile_input(tmp_path):
    assert df.check(b"", archive=tmp_path / "fp.jsonl")["kind"] == "other"
    with pytest.raises(ValueError):
        df.analyze(b"%PDF-" + b"0" * (df.MAX_BYTES + 1))
    assert "error" in df.check(b"%PDF-" + b"0" * (df.MAX_BYTES + 1), archive=tmp_path / "fp.jsonl")


# ------------------------------------------------------------------------------------ safety and risk

def test_moderate_error_level_outlier_is_a_note_and_a_strong_one_asks_for_review():
    original = Image.open(io.BytesIO(_jpeg(_photo(1), 60)))
    original.paste(Image.open(io.BytesIO(_jpeg(_photo(7), 98))).crop((0, 0, 96, 96)), (200, 200))
    flag = next(f for f in df.analyze(_jpeg(original, 98), now=NOW)["flags"] if f["id"] == "image.error_level_outlier")
    assert flag["severity"] == df.INFO                         # calibrated on synthetic images only


def test_a_missing_c2pa_reader_does_not_stop_the_other_checks(monkeypatch):
    monkeypatch.setitem(__import__("sys").modules, "c2pa", None)       # makes "import c2pa" raise ImportError
    assert df.read_c2pa(b"x", "image/jpeg")["available"] is False
    report = df.analyze(_jpeg(_photo(), 85), now=NOW)
    assert "image.metadata_stripped" in _ids(report)


def test_kill_switch_turns_the_checks_off(monkeypatch, tmp_path):
    monkeypatch.setenv("DOCUMENT_FORENSICS", "0")
    out = df.check(_pdf("/Producer (iLovePDF)"), archive=tmp_path / "fp.jsonl")
    assert out["skipped"] and not out["needs_review"] and not (tmp_path / "fp.jsonl").exists()


def test_an_unwritable_archive_does_not_break_a_check(tmp_path):
    blocker = tmp_path / "file"
    blocker.write_text("x")
    out = df.check(_pdf("/Producer (Word)"), url="https://x.example/b.pdf", archive=blocker / "sub" / "fp.jsonl", now=NOW)
    assert "error" in out and not out["needs_review"]


def test_merger_filing_text_is_still_read_when_forensics_fails(monkeypatch):
    from src.engines import merger_filings

    class Resp:
        content = _pdf("/Producer (Word)", text="Target Company is a bank")

        def raise_for_status(self):
            pass

    class Client:
        def get(self, url, timeout=None):
            return Resp()

    def boom(*a, **k):
        raise RuntimeError("forensics down")
    monkeypatch.setattr(df, "check", boom)
    assert "Target Company" in merger_filings._pdf_text(Client(), "https://x.example/n.pdf")


def test_signed_credentials_then_tampering_end_to_end(tmp_path, monkeypatch):
    c2pa = pytest.importorskip("c2pa")
    x509 = pytest.importorskip("cryptography.x509")
    from datetime import timedelta
    from cryptography.hazmat.primitives import hashes, serialization
    from cryptography.hazmat.primitives.asymmetric import ec
    from cryptography.x509.oid import ExtendedKeyUsageOID, NameOID

    def name(cn):
        return x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, cn), x509.NameAttribute(NameOID.ORGANIZATION_NAME, cn)])
    now = datetime.now(timezone.utc)
    ca_key, leaf_key = ec.generate_private_key(ec.SECP256R1()), ec.generate_private_key(ec.SECP256R1())
    ca = (x509.CertificateBuilder().subject_name(name("Test Root")).issuer_name(name("Test Root")).public_key(ca_key.public_key())
          .serial_number(1).not_valid_before(now - timedelta(days=1)).not_valid_after(now + timedelta(days=30))
          .add_extension(x509.BasicConstraints(ca=True, path_length=None), critical=True)
          .add_extension(x509.KeyUsage(False, False, False, False, False, True, True, False, False), critical=True)
          .sign(ca_key, hashes.SHA256()))
    leaf = (x509.CertificateBuilder().subject_name(name("Test Signer")).issuer_name(ca.subject).public_key(leaf_key.public_key())
            .serial_number(2).not_valid_before(now - timedelta(days=1)).not_valid_after(now + timedelta(days=30))
            .add_extension(x509.BasicConstraints(ca=False, path_length=None), critical=True)
            .add_extension(x509.KeyUsage(True, False, False, False, False, False, False, False, False), critical=True)
            .add_extension(x509.ExtendedKeyUsage([ExtendedKeyUsageOID.EMAIL_PROTECTION]), critical=False)
            .add_extension(x509.SubjectKeyIdentifier.from_public_key(leaf_key.public_key()), critical=False)
            .add_extension(x509.AuthorityKeyIdentifier.from_issuer_public_key(ca_key.public_key()), critical=False)
            .sign(ca_key, hashes.SHA256()))
    chain = leaf.public_bytes(serialization.Encoding.PEM) + ca.public_bytes(serialization.Encoding.PEM)
    key = leaf_key.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption())
    signer = c2pa.Signer.from_info(c2pa.C2paSignerInfo(c2pa.C2paSigningAlg.ES256, chain, key, None))
    manifest = {"claim_generator_info": [{"name": "Forensics Test", "version": "1.0"}], "title": "t.jpg",
                "assertions": [{"label": "c2pa.actions", "data": {"actions": [{
                    "action": "c2pa.created",
                    "digitalSourceType": "http://cv.iptc.org/newscodes/digitalsourcetype/trainedAlgorithmicMedia"}]}}]}
    out = io.BytesIO()
    c2pa.Builder(json.dumps(manifest)).sign(signer, "image/jpeg", io.BytesIO(_jpeg(_photo(size=128), 90)), out)
    signed = out.getvalue()

    report = df.analyze(signed, now=NOW)
    c = report["details"]["c2pa"]
    assert c["present"] and c["signed_by"] == "Test Signer" and c["ai_generated"]
    assert "c2pa.ai_generated" in _ids(report) and "c2pa.invalid" not in _ids(report)
    assert c["validation"] == "untrusted_signer" and not c["trusted"]   # the test root is on no trust list
    assert df.trust_anchors().count("BEGIN CERTIFICATE") >= 30         # the official C2PA list ships with the platform

    pem = tmp_path / "extra.pem"
    pem.write_bytes(ca.public_bytes(serialization.Encoding.PEM))
    monkeypatch.setenv("C2PA_EXTRA_TRUST_ANCHORS", str(pem))            # an organisation adds its own root
    trusted = df.analyze(signed, now=NOW)["details"]["c2pa"]
    assert trusted["validation"] == "valid" and trusted["trusted"]
    monkeypatch.delenv("C2PA_EXTRA_TRUST_ANCHORS")

    altered = bytearray(signed)
    altered[len(altered) // 2 + 3000] ^= 0xFF
    bad = df.analyze(bytes(altered), now=NOW)
    assert "c2pa.invalid" in _ids(bad) and bad["needs_review"]


# ------------------------------------------------------------------------ reflected in the features

URL = "https://regulator.example/notice.pdf"


@pytest.fixture
def flagged_archive(tmp_path, monkeypatch):
    """An archive in which one source document needs review and another was checked clean."""
    log = tmp_path / "fp.jsonl"
    monkeypatch.setattr(df, "ARCHIVE_PATH", log)
    original = _pdf("/Producer (Microsoft Word) /CreationDate (D:20260105090000)", text="Revenue 120 million")
    df.check(_amend(original, "Revenue 210 million"), url=URL, archive=log, now=NOW)
    df.check(_pdf("/Producer (Microsoft Word) /CreationDate (D:20260105090000)"), url="https://regulator.example/clean.pdf",
             archive=log, now=NOW)
    return log


def _deal(*urls):
    return {"target": "Acme Bank", "buyer": "Beta Capital", "deal_type": "acquisition", "country": "NG",
            "announced": "2026-01-06", "sources": [{"publisher": "Regulator", "url": u, "title": "Beta Capital acquires Acme Bank",
                                                    "date": "2026-01-06"} for u in urls]}


def test_reviews_for_separates_flagged_from_clean_and_unchecked(flagged_archive):
    out = df.reviews_for([URL, "https://regulator.example/clean.pdf", "https://never-fetched.example/x.pdf"])
    assert out["checked"] == 2 and [d["url"] for d in out["flagged"]] == [URL]
    assert out["flagged"][0]["flags"][0]["id"] == "pdf.figures_changed_in_revision"
    assert df.reviews_for(["https://never-fetched.example/x.pdf"]) is None      # not checked is not "genuine"


def test_deal_verification_carries_document_checks_only_when_a_check_exists(flagged_archive):
    from src.engines import provenance
    assert provenance.verify(_deal(URL))["document_checks"]["flagged"][0]["url"] == URL
    assert "document_checks" not in provenance.verify(_deal("https://other.example/story"))


def test_alert_evidence_carries_document_checks(flagged_archive):
    from src.engines import watch
    alert = watch._evidence({"title": "Beta Capital acquires Acme Bank"}, _deal(URL))
    assert alert["document_checks"]["flagged"]
    assert "document_checks" not in watch._evidence({"title": "x"}, _deal("https://other.example/story"))


def test_brief_detail_says_so_in_plain_words(flagged_archive):
    from src.engines import brief_detail
    out = brief_detail.describe(_deal(URL), lambda c: "Nigeria")
    assert out["document_review"] and "carries signals for review" in out["document_review"][0]
    assert "document_review" not in brief_detail.describe(_deal("https://other.example/story"), lambda c: "Nigeria")


def test_research_items_flag_a_reviewed_source(flagged_archive):
    from src.engines import research
    deal = {**_deal(URL), "id": "d1", "sector": "Financial Services", "countries": ["NG"]}
    _, items = research.retrieve("Beta Capital acquisition of Acme Bank", deals=[deal], live_news=False)
    reviewed = [i for i in items if i.get("url") == URL]
    assert reviewed and reviewed[0]["document_review"][0]["id"] == "pdf.figures_changed_in_revision"
    assert all("document_review" not in i for i in items if i.get("url") != URL)


def test_company_profile_lists_the_statement_check(flagged_archive, monkeypatch):
    from src.engines import company_profile
    monkeypatch.setattr(company_profile, "_ngx_section", lambda t, f=None: {
        "financials": {"source_url": URL, "source": "Results: x", "filed": "2026-01-05"}, "identity": {"name": "Acme Bank"}})
    profile = company_profile.build("Acme Bank", ticker="ACME.LG", fetch=lambda u: b"", with_governance=False)
    assert profile["document_checks"]["flagged"][0]["url"] == URL


def test_observe_records_pdfs_fetched_by_the_market_getter(tmp_path, monkeypatch):
    from src.engines import markets
    monkeypatch.setattr(df, "ARCHIVE_PATH", tmp_path / "fp.jsonl")

    class Resp:
        status_code = 200
        content = _pdf("/Producer (Word) /CreationDate (D:20260105090000)")

    class Client:
        def get(self, url, **kw):
            return Resp()
    assert markets._get(Client(), "https://cbk.example/bills.pdf") is not None
    assert df.reviews_for(["https://cbk.example/bills.pdf"])["checked"] == 1
    assert df.observe(b"<html>", "https://x.example/page") is None             # only PDFs are inspected


def test_bundled_trust_list_reports_its_age_and_goes_stale():
    from datetime import date
    retrieved = date.fromisoformat(re.search(r"retrieved (\d{4}-\d{2}-\d{2})", df.TRUST_ANCHORS_FILE.read_text()[:600]).group(1))
    assert df.trust_list_age_days(retrieved) == 0 and not df.trust_list_stale(retrieved)
    assert df.trust_list_stale(retrieved + timedelta(days=df.TRUST_LIST_MAX_AGE_DAYS + 1))


def test_trust_list_refresh_accepts_real_certificates_and_rejects_damaged_ones():
    import importlib.util
    spec = importlib.util.spec_from_file_location("refresh", Path(__file__).resolve().parents[1] / "scripts" / "refresh_c2pa_trust_list.py")
    refresh = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(refresh)
    assert len(refresh.parse(df.TRUST_ANCHORS_FILE.read_text())) >= refresh.MIN_CERTS
    with pytest.raises(Exception):
        refresh.parse("-----BEGIN CERTIFICATE-----\nnotacertificate\n-----END CERTIFICATE-----")


# ------------------------------------------------------------------------------------ digital signatures

def _signed_pdf(text: str = "Revenue 100 million") -> bytes:
    """A PDF signed with a throwaway self-signed certificate, for exercising the validator."""
    import datetime as _dt
    import tempfile
    pytest.importorskip("pyhanko")
    from cryptography import x509
    from cryptography.hazmat.primitives import hashes, serialization
    from cryptography.hazmat.primitives.asymmetric import rsa
    from cryptography.x509.oid import NameOID
    from pyhanko.pdf_utils.incremental_writer import IncrementalPdfFileWriter
    from pyhanko.sign import signers
    from pyhanko.sign.signers.pdf_signer import PdfSignatureMetadata, PdfSigner
    from reportlab.pdfgen import canvas
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pageCompression=0)
    c.drawString(72, 720, text)
    c.showPage()
    c.save()
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "Test Issuer")])
    now = _dt.datetime.now(_dt.timezone.utc)
    cert = (x509.CertificateBuilder().subject_name(name).issuer_name(name).public_key(key.public_key()).serial_number(1)
            .not_valid_before(now - _dt.timedelta(days=1)).not_valid_after(now + _dt.timedelta(days=30))
            .add_extension(x509.BasicConstraints(ca=True, path_length=None), True).sign(key, hashes.SHA256()))
    with tempfile.TemporaryDirectory() as tmp:
        kp, cp = Path(tmp) / "k.pem", Path(tmp) / "c.pem"
        kp.write_bytes(key.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption()))
        cp.write_bytes(cert.public_bytes(serialization.Encoding.PEM))
        signer = signers.SimpleSigner.load(str(kp), str(cp), key_passphrase=None)
        out = PdfSigner(PdfSignatureMetadata(field_name="Sig1"), signer=signer).sign_pdf(IncrementalPdfFileWriter(io.BytesIO(buf.getvalue())))
    return out.getvalue()


def test_an_unaltered_signed_pdf_is_reported_intact_but_not_trusted():
    check = df.verify_signatures(_signed_pdf())
    assert check["status"] == "valid" and check["signatures"][0]["intact"] is True
    assert check["signatures"][0]["trusted"] is False                 # a self-signed certificate is not a public anchor
    flags = {f["id"]: f for f in df.analyze_pdf(_signed_pdf())["flags"]}
    assert flags["pdf.signed"]["severity"] == "info" and "not established" in flags["pdf.signed"]["detail"]


def test_a_changed_byte_after_signing_breaks_the_signature():
    signed = _signed_pdf()
    assert b"100 million" in signed
    tampered = signed.replace(b"100 million", b"900 million", 1)
    assert df.verify_signatures(tampered)["status"] == "invalid"
    ids = {f["id"]: f for f in df.analyze_pdf(tampered)["flags"]}
    assert ids["pdf.signature_invalid"]["severity"] == "review" and not ids["pdf.signature_invalid"].get("weak")


def test_content_appended_after_signing_is_reported():
    pytest.importorskip("pyhanko")
    from pyhanko.pdf_utils import generic
    from pyhanko.pdf_utils.incremental_writer import IncrementalPdfFileWriter
    writer = IncrementalPdfFileWriter(io.BytesIO(_signed_pdf()))
    writer.root["/Extra"] = generic.TextStringObject("changed")
    writer.update_root()
    out = io.BytesIO()
    writer.write(out)
    assert df.verify_signatures(out.getvalue())["status"] == "modified_after_signing"


def test_unsigned_and_damaged_files_do_not_raise():
    assert df.verify_signatures(_pdf())["status"] == "none"
    pytest.importorskip("pyhanko")
    assert df.verify_signatures(_signed_pdf()[:-40])["status"] in ("unreadable", "unverified", "invalid")
    assert df.verify_signatures(b"not a pdf")["status"] == "unreadable"


def test_the_pdf_benchmark_escalates_known_tampering_and_never_flags_authentic_files():
    import importlib.util
    import pathlib
    import random
    spec = importlib.util.spec_from_file_location(
        "forensics_benchmark", pathlib.Path(__file__).resolve().parents[1] / "scripts" / "forensics_benchmark.py")
    fb = importlib.util.module_from_spec(spec)
    import sys
    sys.modules["forensics_benchmark"] = fb
    spec.loader.exec_module(fb)
    result = fb.run(fb.pdf_cases(2, random.Random(7)))
    rows = {r["technique"]: r for r in result["rows"] if r["group"] == "pdf"}
    assert rows["authentic"]["escalated"] == 0 and rows["authentic"]["noted"] == 0
    for technique in ("figure_edited_in_new_revision", "signed_then_content_altered", "signed_then_revision_appended",
                      "javascript_injected", "creation_date_in_future"):
        assert rows[technique]["escalated"] == rows[technique]["n"], technique


def test_a_report_says_which_optional_checks_could_not_run(monkeypatch):
    import builtins
    real = builtins.__import__

    def blocked(name, *a, **k):
        if name == "cv2":
            raise ImportError(name)
        return real(name, *a, **k)
    monkeypatch.setattr(builtins, "__import__", blocked)
    assert df.capabilities()["copy_move"] is False
    assert any("Copy-move detection did not run" in line for line in df.limits())
    assert any("Document check" in line for line in df.limits())


def test_copy_move_runs_in_a_deployment_that_installs_the_requirements():
    """requirements.txt lists OpenCV, so a runtime built from it can find a region pasted elsewhere in the same image."""
    import pathlib
    import numpy as np
    from PIL import Image
    cv2 = pytest.importorskip("cv2")
    assert cv2 is not None
    requirements = (pathlib.Path(__file__).resolve().parents[1] / "requirements.txt").read_text()
    assert "opencv-python-headless" in requirements and "pyhanko" in requirements
    rng = np.random.default_rng(5)
    base = rng.integers(0, 255, (360, 480, 3), dtype=np.uint8)
    base = cv2.GaussianBlur(base, (0, 0), 1.6)
    for _ in range(40):                                   # distinctive structure so the matcher has features to find
        x, y = int(rng.integers(0, 440)), int(rng.integers(0, 320))
        cv2.circle(base, (x, y), int(rng.integers(4, 14)), tuple(int(v) for v in rng.integers(0, 255, 3)), -1)
    pasted = base.copy()
    pasted[200:300, 300:420] = base[40:140, 40:160]       # the same patch appears twice
    result = df.copy_move(Image.fromarray(pasted))
    assert result["available"] and result["usable"], result
    assert result["found"] is True, result
    clean = df.copy_move(Image.fromarray(base))
    assert clean["usable"] and not clean.get("found") and clean["inliers"] == 0, clean


def _texture(seed: int, size=(480, 360)):
    import numpy as np
    from PIL import Image
    cv2 = pytest.importorskip("cv2")
    rng = np.random.default_rng(seed)
    a = cv2.GaussianBlur(rng.integers(0, 255, (size[1], size[0], 3), dtype=np.uint8), (0, 0), 1.4)
    for _ in range(60):
        cv2.circle(a, (int(rng.integers(0, size[0])), int(rng.integers(0, size[1]))), int(rng.integers(5, 18)),
                   tuple(int(v) for v in rng.integers(0, 255, 3)), -1)
    return Image.fromarray(cv2.GaussianBlur(a, (0, 0), 0.8))


def _save(img, quality: int):
    from PIL import Image
    buf = io.BytesIO()
    img.save(buf, "JPEG", quality=quality)
    return Image.open(io.BytesIO(buf.getvalue()))


@pytest.mark.parametrize("seed", [2, 3])
def test_a_patch_pasted_into_a_resaved_jpeg_is_found_where_it_was_pasted(seed):
    base, other = _texture(seed), _texture(seed + 100)
    resaved = _save(base, 80).convert("RGB")
    spliced = resaved.copy()
    spliced.paste(other.crop((40, 40, 200, 160)), (200, 150))
    found = df.recompression(_save(spliced, 90))
    assert found["usable"] and found["earlier_save"] and found["score"] >= df.RECOMPRESSION_SCORE, found
    x0, y0, x1, y1 = found["box"]
    assert x0 < 360 and x1 > 200 and y0 < 270 and y1 > 150, found["box"]       # the region overlaps the pasted patch
    # Untouched copies of the same picture, saved once or twice, are not flagged.
    assert df.recompression(_save(base, 90))["score"] == 0.0
    assert df.recompression(_save(resaved, 90))["score"] < df.RECOMPRESSION_SCORE
    # The full report carries it as a flag a person is asked to look at.
    report = df.analyze(_jpeg_bytes_from(spliced, 90))
    assert "image.recompression_inconsistent" in {f["id"] for f in report["flags"]}
    assert report["needs_review"] is True


def _jpeg_bytes_from(img, quality: int) -> bytes:
    buf = io.BytesIO()
    img.save(buf, "JPEG", quality=quality)
    return buf.getvalue()


def test_splice_detection_says_so_when_opencv_is_missing(monkeypatch):
    img = _save(_texture(2), 90)
    real_import = __import__

    def blocked(name, *args, **kwargs):
        if name == "cv2":
            raise ImportError("no cv2 here")
        return real_import(name, *args, **kwargs)

    monkeypatch.setattr("builtins.__import__", blocked)
    assert df.recompression(img) == {"available": False, "usable": False, "reason": "OpenCV is not installed"}
    assert df.capabilities()["splice_recompression"] is False
    assert any("Splice detection by re-save analysis did not run" in line for line in df.limits())
