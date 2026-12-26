"""The owner's document check: upload a PDF or an image, get the report and which checks could run."""
import base64
import io
import json

from fastapi.testclient import TestClient
from PIL import Image
from reportlab.pdfgen import canvas

from src.engines import document_forensics as df


def _client(monkeypatch):
    import api.index as api
    import src.hosted_market as hm
    monkeypatch.setattr(hm, "ADMIN_KEY", "owner-key")
    monkeypatch.setattr(hm, "_configured", lambda: True)
    return TestClient(api.app)


def _post(client, key="owner-key", **body):
    return client.post("/api/admin/forensics/analyze", content=json.dumps({"key": key, **body}))


def _pdf() -> bytes:
    buf = io.BytesIO()
    c = canvas.Canvas(buf)
    c.drawString(72, 760, "Annual report 2025. Revenue grew to 237.4 million.")
    c.save()
    return buf.getvalue()


def _jpeg() -> bytes:
    buf = io.BytesIO()
    Image.new("RGB", (160, 120), (90, 120, 160)).save(buf, "JPEG", quality=90)
    return buf.getvalue()


def _b64(data: bytes) -> str:
    return base64.b64encode(data).decode()


def test_the_key_is_required(monkeypatch):
    client = _client(monkeypatch)
    assert _post(client, key="nope", data_b64=_b64(_pdf()), filename="a.pdf").status_code == 401


def test_a_pdf_and_an_image_come_back_with_flags_capabilities_and_limits(monkeypatch):
    client = _client(monkeypatch)
    for data, kind, name in ((_pdf(), "pdf", "report.pdf"), (_jpeg(), "jpeg", "photo.jpg")):
        r = _post(client, data_b64=_b64(data), filename=name)
        assert r.status_code == 200, r.text
        report = r.json()
        assert report["kind"] == kind and report["filename"] == name and report["url"] is None
        assert len(report["sha256"]) == 64 and isinstance(report["flags"], list)
        assert set(report["capabilities"]) >= {"copy_move", "pdf_signatures", "content_credentials", "image_checks"}
        assert any("Document check" in line for line in report["limits"])


def test_bad_uploads_are_refused_plainly(monkeypatch):
    client = _client(monkeypatch)
    assert _post(client).status_code == 422
    assert _post(client, data_b64="%%%not base64%%%").status_code == 422
    assert _post(client, data_b64=_b64(_pdf()), claimed_date="last week").status_code == 422
    other = _post(client, data_b64=_b64(b"PK\x03\x04 a zip file"), filename="x.zip").json()
    assert "Only PDF files and images" in other["error"]
    assert _post(client, data_b64="A" * (df.UPLOAD_MAX_BYTES * 2)).status_code == 413


def test_the_fetch_hook_now_checks_images_and_still_ignores_other_files(monkeypatch, tmp_path):
    monkeypatch.setattr(df, "ARCHIVE_PATH", tmp_path / "fingerprints.jsonl")
    assert df.observe(_jpeg(), "https://example.com/chart.jpg")["kind"] == "jpeg"
    assert df.observe(_pdf(), "https://example.com/a.pdf")["kind"] == "pdf"
    assert df.observe(b"<html>not a document</html>", "https://example.com/page") is None


def test_downloads_from_exchanges_regulators_and_evidence_pages_are_checked(monkeypatch):
    """Every fetch path that can bring in a document goes through the hook, images included."""
    import httpx
    from src.engines import markets, valuation_evidence

    seen = []
    monkeypatch.setattr(df, "observe", lambda data, url, claimed_date=None: seen.append((df.sniff(data[:16]), url)))
    files = {"https://regulator.example/auction.pdf": _pdf(), "https://regulator.example/chart.jpg": _jpeg(),
             "https://regulator.example/page": b"<html>hello</html>"}
    client = httpx.Client(transport=httpx.MockTransport(lambda req: httpx.Response(200, content=files[str(req.url)])))
    for url in files:
        assert markets._get(client, url) is not None
    assert [kind for kind, _ in seen] == ["pdf", "jpeg", "other"]            # the hook decides what to ignore

    seen.clear()
    monkeypatch.setattr(valuation_evidence, "_safe", lambda url: True)
    text, status = valuation_evidence.fetch_text("https://regulator.example/auction.pdf", client)
    assert status == "ok" and seen == [("pdf", "https://regulator.example/auction.pdf")]


SHA = "ab" * 32


def _log_client(monkeypatch, ok=True, status=200, text="", payload=None):
    import api.index as api
    import src.hosted_market as hm
    from unittest.mock import MagicMock
    monkeypatch.setattr(hm, "ADMIN_KEY", "owner-key")
    monkeypatch.setattr(hm, "_configured", lambda: True)
    calls = []

    async def rpc(_client, fn, args):
        calls.append((fn, args))
        return MagicMock(is_success=ok, status_code=status, text=text, json=lambda: payload or {})
    monkeypatch.setattr(hm, "_rpc", rpc)
    return TestClient(api.app), calls


def _decide(client, path="/api/admin/forensics/review", key="owner-key", **body):
    return client.post(path, content=json.dumps({"key": key, **body}))


def test_a_decision_is_recorded_with_the_evidence_the_reviewer_saw(monkeypatch):
    client, calls = _log_client(monkeypatch, payload={"id": 7, "decision": "alteration_likely"})
    flags = [{"id": "pdf.editing_tool", "severity": "review", "strength": "weak", "detail": "ignored"}, {"id": ""}, "junk"]
    r = _decide(client, sha256=SHA.upper(), decision="alteration_likely", url="https://issuer.example/a.pdf",
                filename="a.pdf", rationale="  The issuer's own copy has a different revenue figure on page 4.  ",
                flags=flags, capabilities={"copy_move": True, "pdf_signatures": False})
    assert r.status_code == 200 and r.json()["id"] == 7
    fn, args = calls[-1]
    assert fn == "admin_forensic_review_add"
    assert args["p_sha256"] == SHA and args["p_decision"] == "alteration_likely"
    assert args["p_rationale"] == "The issuer's own copy has a different revenue figure on page 4."
    assert args["p_flags"] == [{"id": "pdf.editing_tool", "severity": "review", "strength": "weak"}]
    assert args["p_engine"] == {"capabilities": {"copy_move": True, "pdf_signatures": False}}


def test_a_decision_needs_the_key_a_real_outcome_a_hash_and_a_reason(monkeypatch):
    client, calls = _log_client(monkeypatch)
    good = {"sha256": SHA, "decision": "unresolved", "rationale": "Could not obtain the issuer copy to compare."}
    assert _decide(client, key="nope", **good).status_code == 401
    assert _decide(client, **{**good, "decision": "verified"}).status_code == 422          # there is no "verified" outcome
    assert _decide(client, **{**good, "sha256": "abc"}).status_code == 422
    assert _decide(client, **{**good, "rationale": "too short"}).status_code == 422
    assert calls == []                                                                        # nothing reached the database
    assert _decide(client, **good).status_code == 200


def test_the_history_and_outcome_views_ask_the_log(monkeypatch):
    client, calls = _log_client(monkeypatch, payload={"reviews": [], "current": {}, "flag_outcomes": []})
    assert _decide(client, "/api/admin/forensics/reviews").json()["flag_outcomes"] == []
    assert calls[-1] == ("admin_forensic_reviews", {"p_sha256": None})
    _decide(client, "/api/admin/forensics/reviews", sha256=SHA)
    assert calls[-1] == ("admin_forensic_reviews", {"p_sha256": SHA})
    assert _decide(client, "/api/admin/forensics/reviews", sha256="xyz").status_code == 422


def test_a_missing_decision_log_is_reported_plainly(monkeypatch):
    client, _ = _log_client(monkeypatch, ok=False, status=404, text="function not found")
    r = _decide(client, sha256=SHA, decision="unresolved", rationale="Could not obtain the issuer copy to compare.")
    assert r.status_code == 503 and "migration" in r.json()["detail"]
