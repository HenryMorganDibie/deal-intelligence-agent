import pytest
from fastapi import HTTPException

from src import hosted_market as hm
from src import report_alerts as ra
from src.engines import watch

FEED = {"items": [
    {"id": "https://deal-intelligence.app/reports/ngx-corporate-actions-2026", "url": "https://deal-intelligence.app/reports/ngx-corporate-actions-2026",
     "title": "Corporate actions on Nigerian shares", "summary": "Exchange price lists", "date_published": "2026-12-31T00:00:00Z",
     "_version": "Version 2", "tags": ["nigeria", "markets"]},
    {"id": "https://deal-intelligence.app/reports/african-energy-capital-flows-2026", "url": "https://deal-intelligence.app/reports/african-energy-capital-flows-2026",
     "title": "Where the money went", "summary": "", "date_published": "2026-12-17T00:00:00Z", "_version": "Version 3", "tags": ["financing"]},
    {"id": "x", "url": "http://insecure.example/r", "title": "Skipped: not https", "date_published": "2026-12-01T00:00:00Z"},
    {"id": "y", "url": "https://deal-intelligence.app/reports/nodate", "title": "Skipped: no date"},
]}


class R:
    status_code = 200

    def __init__(self, d):
        self._d = d
        self.text = ""

    def json(self):
        return self._d


def test_feed_parsing_keeps_valid_reports_and_keys_them_by_version():
    reports = ra.parse_feed(FEED)
    assert [r["day"] for r in reports] == ["2026-12-31", "2026-12-17"]
    assert reports[0]["key"].endswith("ngx-corporate-actions-2026@Version 2")
    assert reports[0]["tags"] == ["nigeria", "markets"]


def test_topics_select_reports_and_empty_means_all():
    a, b = ra.parse_feed(FEED)
    assert ra.matches(a, []) and ra.matches(b, [])
    assert ra.matches(a, ["markets"]) and not ra.matches(b, ["markets"])
    assert ra.matches(b, ["health", "financing"])


def test_topics_are_validated():
    assert ra.clean_topics(["Nigeria", "nigeria", " markets "]) == ["nigeria", "markets"]
    for bad in (["bad topic"], ["x" * 41], [f"t{i}" for i in range(11)]):
        with pytest.raises(HTTPException):
            ra.clean_topics(bad)


def test_messages_read_as_report_alerts_with_no_dashes():
    sub = {"id": "a1", "name": "Nigeria research", "webhook_url": "https://hooks.slack.com/services/x"}
    report = ra.parse_feed(FEED)[0]
    text = str(ra._payload(sub, [report]))
    assert "1 new report for Nigeria research" in text and "Research report" in text and "Version 2" in text
    assert "All research reports" in text
    generic = ra._payload(dict(sub, webhook_url="https://example.org/hook"), [report])
    assert generic["type"] == "report_alert" and generic["reports"][0]["topics"] == ["nigeria", "markets"]
    assert "[watchlist" not in text
    subject, html, plain = ra.render_email({"id": "a1"}, ra.parse_feed(FEED))
    assert subject == "2 new Deal Intelligence reports"
    assert "Stop this alert" in html and "Stop this alert" in plain and "/api/report-alerts/unsubscribe?id=a1&token=" in plain
    assert not any(c in subject + html + plain for c in "\u2013\u2014")


def test_unsubscribe_token_is_per_alert_and_checked():
    assert ra.unsubscribe_token("a1") != ra.unsubscribe_token("a2")
    ra._check_unsub("11111111-1111-1111-1111-111111111111", ra.unsubscribe_token("11111111-1111-1111-1111-111111111111"))
    with pytest.raises(HTTPException):
        ra._check_unsub("11111111-1111-1111-1111-111111111111", "wrong")


def test_delivery_sends_once_skips_backlog_filters_topics_and_retries_failures(monkeypatch):
    sent_db, posts = {}, []
    subs = [
        {"id": "a1", "owner": "acct", "name": "Markets", "webhook_url": "https://example.org/hook",
         "created_at": "2026-12-20T09:00:00Z", "topics": ["markets"], "email": False},
        {"id": "a2", "owner": "acct", "name": "Old", "webhook_url": "https://example.org/hook2",
         "created_at": "2027-01-02T09:00:00Z", "topics": [], "email": False},       # created after both reports
    ]

    def fake(fn, args, timeout=30):
        if fn == "report_alert_active":
            return R(subs)
        if fn == "report_alert_claim":
            new = [k for k in args["p_keys"] if (args["p_sub"], k) not in sent_db]
            for k in new:
                sent_db[(args["p_sub"], k)] = True
            return R(new)
        if fn == "report_alert_release":
            for k in args["p_keys"]:
                sent_db.pop((args["p_sub"], k), None)
            return R(len(args["p_keys"]))
        raise AssertionError(fn)
    outcome = {"delivered": False}

    async def deliver(url, payload, key):
        posts.append((url, payload))
        return {"delivered": outcome["delivered"], "error": None if outcome["delivered"] else "http_500"}
    monkeypatch.setattr(hm, "_rpc_sync", fake)
    monkeypatch.setattr(watch, "deliver_webhook", deliver)
    reports = ra.parse_feed(FEED)

    out = ra.deliver(reports)                     # webhook down: claim released, nothing lost
    assert out["failed"] == 1 and out["sent"] == 0 and sent_db == {}
    outcome["delivered"] = True
    out = ra.deliver(reports)                     # retried next run: only the markets report, only for a1
    assert out["sent"] == 1 and out["failed"] == 0 and len(sent_db) == 1
    assert {p[0] for p in posts} == {"https://example.org/hook"}
    assert "ngx-corporate-actions-2026" in str(posts[-1][1])
    posts.clear()
    assert ra.deliver(reports)["sent"] == 0 and posts == []   # never sent twice


def test_email_goes_to_the_accounts_confirmed_address_only(monkeypatch):
    calls = []

    def fake(fn, args, timeout=30):
        calls.append((fn, args))
        return R("owner@example.org" if fn == "election_alert_recipient" else None)
    sent = []

    async def send(client, to, subject, html, text, unsub, key, tags=None):
        sent.append((to, subject, unsub, tags))
        return {"sent": True}
    monkeypatch.setattr(hm, "_rpc_sync", fake)
    monkeypatch.setattr("src.engines.email_alerts.send", send)
    import asyncio
    ok = asyncio.run(ra._email({"id": "a1", "owner": "acct-1"}, ra.parse_feed(FEED)[:1]))
    assert ok and sent[0][0] == "owner@example.org" and sent[0][3] == ["report-alert"]
    assert calls[0] == ("election_alert_recipient", {"p_owner": "acct-1"})
    monkeypatch.setattr(hm, "_rpc_sync", lambda fn, args, timeout=30: R(None))   # unconfirmed address: nothing sent
    assert asyncio.run(ra._email({"id": "a1", "owner": "acct-1"}, ra.parse_feed(FEED)[:1])) is False


def test_create_needs_a_destination_a_public_https_webhook_and_maps_database_errors(monkeypatch):
    with pytest.raises(HTTPException):
        ra.create("acct", "n", None, [], False)
    with pytest.raises(HTTPException):
        ra.create("acct", "n", "http://example.org/hook", [], False)

    class Err:
        status_code = 400

        def __init__(self, text):
            self.text = text

    monkeypatch.setattr(hm, "_rpc_sync", lambda fn, args, timeout=30: Err("email_not_confirmed"))
    with pytest.raises(HTTPException) as e:
        ra.create("acct", "n", None, [], True)
    assert e.value.status_code == 403
    monkeypatch.setattr(hm, "_rpc_sync", lambda fn, args, timeout=30: Err("alert_limit"))
    with pytest.raises(HTTPException) as e:
        ra.create("acct", "n", None, [], True)
    assert "5 report alerts" in e.value.detail
    row = {"id": "a1", "name": "n", "topics": ["nigeria"], "active": True, "email": True,
           "webhook_url": "https://hooks.slack.com/services/T000/B000/secretsecretsecret"}
    shown = ra._public(row)
    assert shown["destination"] == "Slack and Email" and "secretsecret" not in str(shown)


def test_the_routes_are_mounted_and_protected():
    from fastapi.testclient import TestClient

    from api.index import app
    client = TestClient(app, raise_server_exceptions=False)
    assert client.get("/api/cron/report-alerts").status_code == 401          # the hourly job needs the scheduler's token
    assert client.get("/api/report-alerts").status_code == 401               # managing alerts needs a signed-in account
    assert client.post("/api/report-alerts", json={"email": True}).status_code == 401
    page = client.get("/api/report-alerts/unsubscribe?id=not-an-alert&token=bad")
    assert page.status_code in (200, 404, 400) and "Stop this alert" not in page.text   # a bad link offers no button
