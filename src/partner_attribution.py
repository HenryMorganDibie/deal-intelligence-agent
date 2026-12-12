"""Partner attribution: link a signed-in account to the partner whose link brought it, and send the owner the
partner's monthly report.

    POST /api/account/referral        the signed-in account's first-touch partner (from ?ref= on the landing address)
    GET  /api/cron/partner-report     scheduled: builds last month's report and emails it to the owner to forward
"""
from __future__ import annotations

import os
import uuid
from datetime import date, datetime, timezone
from typing import Optional

import httpx
from fastapi import APIRouter, HTTPException, Request
from fastapi.concurrency import run_in_threadpool
from pydantic import BaseModel, Field

from src import hosted_market as hm
from src.contact import referral
from src.engines import email_alerts, partner_report

router = APIRouter()
PARTNERS = {"boardlot": "Boardlot Africa"}          # slug -> the name the report uses


class ReferralIn(BaseModel):
    partner: str = Field(..., max_length=40)


def record_account(owner: str, partner: str) -> bool:
    """Link an account to a partner (first touch wins). Best effort: never raises."""
    slug = referral(partner)
    if not slug:
        return False
    try:
        r = hm._rpc_sync("record_partner_account", {"p_user": owner, "p_partner": slug}, 10)
        return r.status_code in (200, 204)
    except Exception:
        return False


def record_enquiry(partner: Optional[str]) -> None:
    """Count one enquiry that came through a partner's link. Best effort: never raises, never blocks the form."""
    slug = referral(partner)
    if not slug:
        return
    try:
        hm._rpc_sync("record_partner_event", {"p_partner": slug, "p_kind": "enquiry"}, 5)
    except Exception:
        pass


@router.post("/api/account/referral")
async def account_referral(body: ReferralIn, request: Request) -> dict:
    from src import request_identity as rid
    owner = rid.account(request)
    if not owner:
        raise HTTPException(401, "Sign in first.")
    if not referral(body.partner):
        raise HTTPException(400, "Unknown partner tag.")
    return {"recorded": await run_in_threadpool(record_account, owner, body.partner)}


@router.get("/api/cron/partner-report")
async def cron_partner_report(request: Request, partner: str = "boardlot", month: str = "", dry_run: bool = False) -> dict:
    """Build the partner's report for `month` (YYYY-MM, default the previous month) and email it to the owner."""
    if not hm._authorized_cron(request):
        raise HTTPException(401, "Unauthorized")
    slug = referral(partner)
    if not slug or slug not in PARTNERS:
        raise HTTPException(400, "Unknown partner.")
    try:
        first = date.fromisoformat(f"{month}-01") if month else partner_report.previous_month(datetime.now(timezone.utc).date())
    except ValueError:
        raise HTTPException(400, "month must be YYYY-MM.")
    rep = await run_in_threadpool(partner_report.fetch, slug, first)
    if rep is None:
        raise HTTPException(503, "The report could not be built: the database did not answer.")
    subject, page, text = partner_report.render(rep, PARTNERS[slug])
    if dry_run:
        return {"dry_run": True, "report": rep, "subject": subject, "text": text}
    async with httpx.AsyncClient() as client:
        sent = await email_alerts.send(client, email_alerts.reply_to(), subject, page, text, None,
                                       f"partner-report-{slug}-{rep['month']}", tags=["partner-report", f"ref-{slug}"])
    return {"sent": bool(sent.get("sent")), "to": "owner inbox", "report": rep, "subject": subject}
