"""Report alerts: a signed-in account's subscription to newly published research reports.

An alert goes to the account's own confirmed email address, to a webhook (Slack, Teams, Discord, Google Chat or JSON),
or both. The hourly job reads the public report feed (the same /reports/feed.json anyone can subscribe to), so this
module needs no copy of the report list. A report version is sent to a subscription at most once: it is claimed in the
database first and the claim released if delivery fails, so the next run retries it. A subscription only receives
reports dated on or after the day it was created, so a new alert never floods the recipient with old reports.
"""
from __future__ import annotations

import asyncio
import hashlib
import hmac
import html as _h
import logging
import os
import re
import uuid
from datetime import datetime, timezone
from typing import Optional

import httpx
from fastapi import APIRouter, HTTPException, Request
from fastapi.concurrency import run_in_threadpool
from pydantic import BaseModel, Field

from src import hosted_market as hm
from src.engines import chat_formats, watch

log = logging.getLogger("deal_intel.report_alerts")
MAX_ALERTS = 5                  # per account; every signed-in account can use report alerts
MAX_TOPICS = 10
_SLUG = re.compile(r"[a-z0-9-]{1,40}")


def app_url() -> str:
    return os.environ.get("DEAL_INTEL_APP_URL", "https://deal-intelligence.app").rstrip("/")


def feed_url() -> str:
    return f"{app_url()}/reports/feed.json"


def reports_url() -> str:
    return f"{app_url()}/reports"


def clean_topics(raw) -> list[str]:
    """Topic slugs, lower-cased, de-duplicated and validated. An empty list means every report."""
    out: list[str] = []
    for t in raw or []:
        s = str(t).strip().lower()
        if not _SLUG.fullmatch(s):
            raise HTTPException(400, "A topic is not valid.")
        if s not in out:
            out.append(s)
    if len(out) > MAX_TOPICS:
        raise HTTPException(400, f"Choose at most {MAX_TOPICS} topics.")
    return out


def parse_feed(data: dict) -> list[dict]:
    """Reports from a JSON Feed: {key, url, title, summary, day, version, tags}. Items without a url or a date are skipped."""
    out = []
    for it in (data or {}).get("items") or []:
        url, published = str(it.get("url") or ""), str(it.get("date_published") or "")[:10]
        if not url.startswith("https://") or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", published):
            continue
        version = str(it.get("_version") or "")
        out.append({"key": f"{it.get('id') or url}@{version}" if version else str(it.get("id") or url),
                    "url": url, "title": str(it.get("title") or "Research report"), "summary": str(it.get("summary") or ""),
                    "day": published, "version": version, "tags": [str(t) for t in it.get("tags") or []]})
    return out


def fetch_reports() -> list[dict]:
    r = httpx.get(feed_url(), timeout=20, follow_redirects=True, headers={"Accept": "application/feed+json, application/json"})
    r.raise_for_status()
    return parse_feed(r.json())


def matches(report: dict, topics: list[str]) -> bool:
    return not topics or any(t in (report.get("tags") or []) for t in topics)


def _alert_item(r: dict) -> dict:
    bits = ["Research report", r.get("version") or None, chat_formats._day(r.get("day"))]
    return {"id": r["key"], "title": r["title"], "url": r["url"], "day": r["day"],
            "facts_line": " · ".join(b for b in bits if b)}


# Unsubscribe

def unsubscribe_token(sub_id: str) -> str:
    return hmac.new(hm.API_SECRET.encode(), f"report-alert:{sub_id}".encode(), hashlib.sha256).hexdigest()[:40]


def unsubscribe_link(sub_id: str) -> str:
    from src.engines import email_alerts
    return f"{email_alerts.api_base()}/api/report-alerts/unsubscribe?id={sub_id}&token={unsubscribe_token(str(sub_id))}"


# Messages

def render_email(sub: dict, reports: list[dict]) -> tuple[str, str, str]:
    """(subject, html, text): one email listing the reports this run found for the alert."""
    from src.engines import email_alerts
    items = [_alert_item(r) for r in reports]
    n = len(items)
    subject = f"{items[0]['title']}" if n == 1 else f"{n} new Deal Intelligence reports"
    unsub = unsubscribe_link(str(sub["id"]))
    manage = f"{app_url()}/app/watchlists#report-alerts"
    rows, text = [], [f"{n} new research report{'s' if n != 1 else ''}", ""]
    for i in items[:25]:
        rows.append(f'<tr><td style="padding:10px 0;border-bottom:1px solid #e5e7eb"><div style="font-weight:600">'
                    f'<a href="{_h.escape(i["url"])}" style="color:#0f172a">{_h.escape(i["title"])}</a></div>'
                    f'<div style="color:#64748b;font-size:13px">{_h.escape(i["facts_line"])}</div></td></tr>')
        text += [f"- {i['title']}", f"  {i['facts_line']}", f"  {i['url']}"]
    text += ["", f"Manage your report alerts: {manage}", f"Stop this alert: {unsub}"] + email_alerts.footer_address_text()
    body = ('<div style="font-family:-apple-system,Segoe UI,Roboto,Helvetica,Arial,sans-serif;max-width:600px;margin:0 auto;'
            'color:#0f172a;line-height:1.5">' + email_alerts.brand_header() +
            f'<p>{n} new research report{"s" if n != 1 else ""} from Deal Intelligence.</p>'
            f'<table role="presentation" style="width:100%;border-collapse:collapse">{"".join(rows)}</table>'
            f'<p style="margin:24px 0"><a href="{_h.escape(manage)}" style="background:#0f172a;color:#ffffff;padding:10px 16px;'
            'border-radius:6px;text-decoration:none;display:inline-block">Manage report alerts</a></p>'
            '<p style="color:#64748b;font-size:12px">You receive this because you turned on report alerts in Deal Intelligence. '
            f'<a href="{_h.escape(unsub)}" style="color:#64748b">Stop this alert</a>.</p>'
            + email_alerts.footer_address_html() + "</div>")
    return subject, body, "\n".join(text)


def _payload(sub: dict, reports: list[dict]) -> dict:
    items = [_alert_item(r) for r in reports]
    wl = {"id": sub["id"], "name": sub.get("name") or "Research reports", "button": "All research reports",
          "kind_label": "report alert", "noun": "report"}
    generic = {"subscription": {"id": str(sub["id"]), "name": sub.get("name")}, "type": "report_alert",
               "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
               "reports": [{"title": r["title"], "url": r["url"], "version": r.get("version"), "published": r["day"],
                            "topics": r.get("tags") or [], "summary": r.get("summary")} for r in reports]}
    return chat_formats.payload(sub.get("webhook_url"), wl, items, reports_url(), generic)


async def _email(sub: dict, reports: list[dict]) -> bool:
    from src.engines import email_alerts
    r = hm._rpc_sync("election_alert_recipient", {"p_owner": sub["owner"]})   # the account's confirmed address only
    to = r.json() if r.status_code == 200 else None
    if not to:
        return False
    subject, body, text = render_email(sub, reports)
    async with httpx.AsyncClient() as client:
        res = await email_alerts.send(client, to, subject, body, text, unsubscribe_link(str(sub["id"])),
                                      email_alerts.idempotency_key(f"report-{sub['id']}-{reports[0]['key']}", str(sub["id"])),
                                      tags=["report-alert"])
    return bool(res["sent"])


async def _send_all(subs: list[dict], reports: list[dict]) -> dict:
    sent = failed = 0
    for sub in subs:
        since = str(sub.get("created_at") or "")[:10]
        topics = list(sub.get("topics") or [])
        due = [r for r in reports if r["day"] >= since and matches(r, topics)]
        if not due:
            continue
        r = hm._rpc_sync("report_alert_claim", {"p_sub": sub["id"], "p_keys": [d["key"] for d in due]})
        claimed = set(r.json() or []) if r.status_code == 200 else set()
        due = [d for d in due if d["key"] in claimed]
        if not due:
            continue
        # A claimed batch counts as delivered if any of the alert's channels took it; otherwise the claim is released.
        emailed = await _email(sub, due) if sub.get("email") else False
        hook, hooked_any = sub.get("webhook_url"), False
        for i in range(0, len(due), chat_formats.MAX_SHOWN):
            batch = due[i:i + chat_formats.MAX_SHOWN]
            hooked = False
            if hook:
                result = await watch.deliver_webhook(hook, _payload(sub, batch), f"di-report-{sub['id']}-{batch[0]['key']}")
                hooked = bool(result["delivered"])
                if not hooked:
                    log.warning("report alert %s webhook not delivered: %s", sub["id"], result.get("error"))
            hooked_any |= hooked
            if hooked or emailed:
                sent += len(batch)
            else:
                failed += len(batch)
                hm._rpc_sync("report_alert_release", {"p_sub": sub["id"], "p_keys": [d["key"] for d in batch]})
    return {"subscriptions": len(subs), "sent": sent, "failed": failed}


def deliver(reports: Optional[list[dict]] = None) -> dict:
    """Send new reports to every active subscription. Never raises: a failure here must not fail the scheduler."""
    try:
        reports = fetch_reports() if reports is None else reports
        if not reports:
            return {"subscriptions": 0, "sent": 0, "failed": 0, "reports": 0}
        r = hm._rpc_sync("report_alert_active", {})
        subs = (r.json() or []) if r.status_code == 200 else []
        out = asyncio.run(_send_all(subs, reports)) if subs else {"subscriptions": 0, "sent": 0, "failed": 0}
        return out | {"reports": len(reports)}
    except Exception as e:                       # noqa: BLE001
        log.error("report alerts failed: %s", e)
        return {"error": type(e).__name__}


# Managing subscriptions

def create(owner: str, name: str, webhook_url: Optional[str], topics, email: bool = False) -> dict:
    url = (webhook_url or "").strip()
    if not url and not email:
        raise HTTPException(400, "Choose where to send the alert: your email, a webhook, or both.")
    if url and (not watch.valid_webhook(url) or not hm._public_host(url)):
        raise HTTPException(400, "webhook_url must be an https URL on a public host.")
    r = hm._rpc_sync("report_alert_create", {"p_owner": owner, "p_name": (name or "").strip()[:80] or "Research reports",
                                               "p_url": url or None, "p_topics": clean_topics(topics), "p_email": bool(email),
                                               "p_max": MAX_ALERTS})
    if r.status_code != 200:
        if "email_not_confirmed" in r.text:
            raise HTTPException(403, "Confirm your account's email address first, then turn on email for alerts.")
        if "alert_limit" in r.text:
            raise HTTPException(400, f"You can have {MAX_ALERTS} report alerts at a time. Delete one first.")
        raise HTTPException(503, "The alert could not be saved.")
    return _public(r.json())


def _public(row: dict) -> dict:
    out = {k: row.get(k) for k in ("id", "name", "topics", "active", "created_at", "sent") if k in row}
    url = row.get("webhook_url") or ""
    out["email"] = bool(row.get("email"))
    channels = ([chat_formats.LABELS[chat_formats.destination(url)]] if url else []) + (["Email"] if out["email"] else [])
    out["destination"] = " and ".join(channels)
    out["webhook"] = (url[:28] + "..." if len(url) > 28 else url) or None   # never echo the full secret URL
    return out


def list_for(owner: str) -> list[dict]:
    r = hm._rpc_sync("report_alert_list", {"p_owner": owner})
    if r.status_code != 200:
        raise HTTPException(503, "Alerts are unavailable.")
    return [_public(x) for x in r.json() or []]


def delete(owner: str, sub_id: str) -> dict:
    r = hm._rpc_sync("report_alert_delete", {"p_owner": owner, "p_id": sub_id})
    if r.status_code != 200 or not r.json():
        raise HTTPException(404, "No such alert.")
    return {"deleted": True}


def _sample_report() -> dict:
    day = datetime.now(timezone.utc).date().isoformat()
    return {"key": "test", "url": reports_url(), "title": "Test alert: this is how a new report will look", "day": day,
            "version": "Version 1", "tags": [], "summary": ""}


def _mine(owner: str, sub_id: str) -> dict:
    r = hm._rpc_sync("report_alert_active", {})
    subs = [s for s in (r.json() or []) if str(s["id"]) == sub_id and str(s["owner"]) == owner] if r.status_code == 200 else []
    if not subs:
        raise HTTPException(404, "No such alert.")
    return subs[0]


def test(owner: str, sub_id: str) -> dict:
    """Send a clearly marked sample to the alert's channels."""
    sub, sample = _mine(owner, sub_id), _sample_report()
    if not sub.get("webhook_url"):
        ok = asyncio.run(_email(sub, [sample]))
        return {"delivered": ok, "error": None if ok else "email_not_sent"}
    result = asyncio.run(watch.deliver_webhook(sub["webhook_url"], _payload(sub, [sample]), "di-report-test-" + uuid.uuid4().hex[:16]))
    return {"delivered": bool(result["delivered"]), "error": result.get("error")}


# For the web app: the signed-in account, passed by the site's proxy

router = APIRouter()


class AlertIn(BaseModel):
    name: str = Field("Research reports", max_length=80)
    webhook_url: Optional[str] = Field(None, max_length=500)
    email: bool = False
    topics: list[str] = Field(default_factory=list, max_length=MAX_TOPICS)


def _id(alert_id: str) -> str:
    if not re.fullmatch(r"[0-9a-f-]{36}", alert_id or ""):
        raise HTTPException(400, "That is not an alert id.")
    return alert_id


def _me(request: Request) -> str:
    from src import request_identity as rid
    user = rid.account(request)
    if not user:
        raise HTTPException(401, "Sign in to manage report alerts.")
    return user


@router.get("/api/report-alerts")
async def app_list(request: Request) -> dict:
    owner = _me(request)
    return {"alerts": await run_in_threadpool(list_for, owner), "allowance": MAX_ALERTS}


@router.post("/api/report-alerts")
async def app_create(body: AlertIn, request: Request) -> dict:
    owner = _me(request)
    return await run_in_threadpool(create, owner, body.name, body.webhook_url, body.topics, body.email)


@router.post("/api/report-alerts/{alert_id}/test")
async def app_test(alert_id: str, request: Request) -> dict:
    return await run_in_threadpool(test, _me(request), _id(alert_id))


@router.delete("/api/report-alerts/{alert_id}")
async def app_delete(alert_id: str, request: Request) -> dict:
    return await run_in_threadpool(delete, _me(request), _id(alert_id))


@router.post("/api/report-alerts/{alert_id}/active")
async def app_set_active(alert_id: str, request: Request) -> dict:
    """Resume (or pause) one of the account's alerts: {"active": true}."""
    owner = _me(request)
    body = await request.json()
    if not any(str(r["id"]) == _id(alert_id) for r in await run_in_threadpool(list_for, owner)):
        raise HTTPException(404, "No such alert.")
    r = hm._rpc_sync("report_alert_set_active", {"p_id": alert_id, "p_active": bool(body.get("active"))})
    if r.status_code != 200 or not r.json():
        raise HTTPException(503, "The alert could not be updated.")
    return r.json()


def _check_unsub(alert_id: str, token: str) -> None:
    if not hmac.compare_digest(token or "", unsubscribe_token(_id(alert_id))):
        raise HTTPException(404, "This link is not valid.")


@router.get("/api/report-alerts/unsubscribe")
async def unsubscribe_page(id: str = "", token: str = ""):
    """A confirmation page (email scanners open links; only the button stops the alert)."""
    from src.election_alerts import _unsub_page
    try:
        _check_unsub(id, token)
    except HTTPException:
        return _unsub_page("Link not valid", "This unsubscribe link is not valid.")
    form = (f'<form method="post"><input type="hidden" name="id" value="{_h.escape(id)}"><input type="hidden" '
            f'name="token" value="{_h.escape(token)}"><button type="submit" style="background:#0f172a;color:#fff;border:0;'
            'border-radius:6px;padding:10px 16px;font-size:15px;cursor:pointer">Stop this alert</button></form>')
    return _unsub_page("Stop this report alert?", "Emails and channel messages for this alert will stop. You can turn it "
                       "back on from the Alerts page.", form)


@router.post("/api/report-alerts/unsubscribe")
async def unsubscribe(request: Request, id: str = "", token: str = ""):
    """One-click unsubscribe (also the List-Unsubscribe-Post target): pauses the alert."""
    from src.election_alerts import _unsub_page
    if not id or not token:
        try:
            form = await request.form()
            id, token = str(form.get("id") or id), str(form.get("token") or token)
        except Exception:                             # noqa: BLE001
            pass
    try:
        _check_unsub(id, token)
    except HTTPException:
        return _unsub_page("Link not valid", "This unsubscribe link is not valid.")
    r = hm._rpc_sync("report_alert_set_active", {"p_id": id, "p_active": False})
    name = (r.json() or {}).get("name") if r.status_code == 200 else None
    return _unsub_page("Alert stopped", f"The report alert \"{name or 'this alert'}\" will send nothing more. "
                       "Turn it back on any time from the Alerts page.")


@router.get("/api/cron/report-alerts")
async def cron_report_alerts(request: Request) -> dict:
    """Hourly: send any newly published reports to the subscriptions they match."""
    if not hm._authorized_cron(request):
        raise HTTPException(status_code=401, detail="Scheduled workflow authorization required.")
    return await run_in_threadpool(deliver)
