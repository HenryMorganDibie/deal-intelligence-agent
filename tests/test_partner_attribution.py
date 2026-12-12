"""A partner's link is tracked to its enquiries, accounts and subscriptions, and the monthly report is counts only."""
import asyncio
from datetime import date

import pytest
from fastapi import HTTPException

from src import contact, partner_attribution as pa
from src.engines import email_alerts, partner_report as pr

REPORT = {"partner": "boardlot", "month": "2026-12", "views": 40, "visitors": 22, "engaged_visitors": 9, "enquiries": 2,
          "signups_in_month": 3, "signups_total": 3, "subscriptions": {"active": 2, "cancelled": 1}, "paying_now": 2}


def test_the_report_covers_the_previous_calendar_month():
    assert pr.previous_month(date(2027, 1, 10)) == date(2026, 12, 1)
    assert pr.previous_month(date(2027, 3, 9)) == date(2027, 2, 1)
    assert pr.month_label("2026-12") == "December 2026"


def test_the_report_is_counts_only_in_plain_words_without_dashes():
    subject, page, text = pr.render(REPORT, "Boardlot Africa")
    assert subject == "Partner report for Boardlot Africa: December 2026"
    assert "Visitors (distinct browsers): 22" in text and "2 of 15" in text and "Subscriptions cancelled: 1" in text
    assert "@" not in text and "—" not in text and "–" not in text and "<" not in text
    assert "<li>Page views by those visitors: 40</li>" in page


def test_a_partner_with_no_subscriptions_says_so():
    quiet = {**REPORT, "subscriptions": {}, "paying_now": 0}
    assert "Subscriptions: none yet" in pr.render(quiet, "Boardlot Africa")[2]


def test_a_missing_database_gives_no_report(monkeypatch):
    from src import hosted_market as hm

    def boom(*a, **k):
        raise RuntimeError("down")
    monkeypatch.setattr(hm, "_rpc_sync", boom)
    assert pr.fetch("boardlot", date(2026, 12, 1)) is None


def test_an_enquiry_through_the_link_is_counted_and_a_failure_never_blocks_the_form(monkeypatch):
    seen = []

    async def ok(*a, **k):
        return {"sent": True, "status": 200, "error": None}
    monkeypatch.setattr(email_alerts, "send", ok)
    monkeypatch.setattr(contact, "_account_email", lambda owner: "x@example.org")
    monkeypatch.setattr(pa, "record_enquiry", lambda partner: seen.append(partner))
    contact._recent.clear()
    out = asyncio.run(contact.submit("u1", "free", contact.ContactIn(message="Interested in institutional access.", ref="boardlot")))
    assert out["sent"] is True and seen == ["boardlot"]
    contact._recent.clear()
    asyncio.run(contact.submit("u2", "free", contact.ContactIn(message="Interested in institutional access.")))
    assert seen == ["boardlot"]                       # no tag, nothing counted


def test_recording_ignores_a_bad_tag_and_survives_a_database_error(monkeypatch):
    from src import hosted_market as hm
    calls = []
    monkeypatch.setattr(hm, "_rpc_sync", lambda fn, args, timeout=30: calls.append((fn, args)) or (_ for _ in ()).throw(RuntimeError("x")))
    pa.record_enquiry("Bad Tag!")
    assert calls == [] and pa.record_account("u", "../x") is False
    assert pa.record_account("u", "boardlot") is False and calls[0][0] == "record_partner_account"
    pa.record_enquiry("boardlot")


def test_linking_an_account_needs_a_signed_in_user_and_a_valid_tag(monkeypatch):
    class Req:
        headers = {}
    monkeypatch.setattr("src.request_identity.account", lambda request: None)
    with pytest.raises(HTTPException) as e:
        asyncio.run(pa.account_referral(pa.ReferralIn(partner="boardlot"), Req()))
    assert e.value.status_code == 401
    monkeypatch.setattr("src.request_identity.account", lambda request: "0" * 8 + "-0000-0000-0000-" + "0" * 12)
    with pytest.raises(HTTPException) as e:
        asyncio.run(pa.account_referral(pa.ReferralIn(partner="Not A Tag"), Req()))
    assert e.value.status_code == 400
    monkeypatch.setattr(pa, "record_account", lambda owner, partner: True)
    assert asyncio.run(pa.account_referral(pa.ReferralIn(partner="boardlot"), Req())) == {"recorded": True}


def test_the_monthly_job_emails_the_owner_not_the_partner(monkeypatch):
    sent = []

    async def fake_send(client, to, subject, page, text, unsub, key, **kw):
        sent.append((to, subject, key))
        return {"sent": True, "status": 200, "error": None}
    monkeypatch.setattr(email_alerts, "send", fake_send)
    monkeypatch.setattr(pr, "fetch", lambda partner, month: REPORT)
    monkeypatch.setattr(pa.hm, "_authorized_cron", lambda request: True)
    out = asyncio.run(pa.cron_partner_report(object(), partner="boardlot", month="2026-12", dry_run=False))
    assert out["sent"] is True and sent == [(email_alerts.reply_to(), "Partner report for Boardlot Africa: December 2026", "partner-report-boardlot-2026-12")]
    dry = asyncio.run(pa.cron_partner_report(object(), partner="boardlot", month="2026-12", dry_run=True))
    assert dry["dry_run"] is True and len(sent) == 1
    with pytest.raises(HTTPException):
        asyncio.run(pa.cron_partner_report(object(), partner="unknown-partner", month="2026-12"))
