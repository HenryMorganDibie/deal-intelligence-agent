"""The monthly report a partner is owed: what came through their link, counts only.

The agreement with a distribution partner (Boardlot) has Deal Intelligence share, by the 10th of each month, the
engagement that came from the partner and the subscription status of the customers they brought, where applicable.
The figures come from the database function `partner_report`, which counts visits tagged with the partner (the
link's ?ref= tag is recorded as the visit's source), enquiries, accounts linked to the partner and their
subscriptions. No names, emails or other personal data are read or returned.
"""
from __future__ import annotations

import html
from datetime import date
from typing import Optional

MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October",
          "November", "December"]
THRESHOLD = 15            # active paying referred customers at which the referral rate rises (agreement, clause 7)
_STATUS_WORDS = {"active": "active", "non_renewing": "set to stop renewing", "attention": "payment needs attention",
                 "cancelled": "cancelled"}


def previous_month(today: date) -> date:
    """The first day of the calendar month before `today`."""
    return date(today.year - 1, 12, 1) if today.month == 1 else date(today.year, today.month - 1, 1)


def month_label(month: str) -> str:
    year, mon = month.split("-")
    return f"{MONTHS[int(mon) - 1]} {year}"


def fetch(partner: str, month: date) -> Optional[dict]:
    """The partner's report for the month containing `month`, or None when the database is unavailable."""
    from src import hosted_market as hm
    try:
        r = hm._rpc_sync("partner_report", {"p_partner": partner, "p_month": month.isoformat()}, 20)
    except Exception:
        return None
    if r.status_code != 200 or not isinstance(r.json(), dict):
        return None
    return r.json()


def _plural(n: int, one: str, many: Optional[str] = None) -> str:
    return f"{n} {one if n == 1 else (many or one + 's')}"


def lines(rep: dict, partner_name: str) -> list[str]:
    """The report as plain lines: the same words go into the text and HTML bodies."""
    subs = rep.get("subscriptions") or {}
    paying = int(rep.get("paying_now") or 0)
    out = [
        f"Deal Intelligence partner report: {partner_name}, {month_label(rep['month'])}",
        "",
        "Engagement from your link, in the month",
        f"- Page views by those visitors: {int(rep.get('views') or 0)}",
        f"- Visitors (distinct browsers): {int(rep.get('visitors') or 0)}",
        f"- Visitors who viewed two or more pages: {int(rep.get('engaged_visitors') or 0)}",
        f"- Enquiries made through your link: {int(rep.get('enquiries') or 0)}",
        "",
        "Accounts and subscriptions from your link",
        f"- New accounts in the month: {int(rep.get('signups_in_month') or 0)}",
        f"- Accounts since the start: {int(rep.get('signups_total') or 0)}",
    ]
    if subs:
        for status, n in sorted(subs.items(), key=lambda kv: -kv[1]):
            out.append(f"- Subscriptions {_STATUS_WORDS.get(status, status)}: {int(n)}")
    else:
        out.append("- Subscriptions: none yet")
    out += [f"- Active paying customers counting towards the {THRESHOLD}-customer threshold: {paying} of {THRESHOLD}",
            "",
            "Notes",
            "- A visitor is counted when a visit starts from an address that carries your tag. A browser that blocks "
            "storage, or that opens the plain address, is not counted, so these are minimum figures.",
            "- Accounts are linked to you only when the person arrived through your link and then signed in on the "
            "same browser. Subscription figures show the position at the time of this report.",
            "- All figures are counts. No names, emails or other personal data are included."]
    return out


def render(rep: dict, partner_name: str) -> tuple[str, str, str]:
    """(subject, html, text) for the owner's email."""
    ls = lines(rep, partner_name)
    subject = f"Partner report for {partner_name}: {month_label(rep['month'])}"
    text = "\n".join(ls)
    parts, in_list = [], False
    for i, ln in enumerate(ls):
        if ln.startswith("- "):
            if not in_list:
                parts.append("<ul>")
                in_list = True
            parts.append(f"<li>{html.escape(ln[2:])}</li>")
            continue
        if in_list:
            parts.append("</ul>")
            in_list = False
        if ln:
            parts.append(f"<h2 style='font-size:16px'>{html.escape(ln)}</h2>" if i == 0
                         else f"<h3 style='font-size:14px;margin:16px 0 4px'>{html.escape(ln)}</h3>")
    if in_list:
        parts.append("</ul>")
    page = ("<div style='font-family:system-ui,sans-serif;font-size:14px;color:#0f172a'>" + "".join(parts)
            + "<p style='color:#64748b;font-size:12px'>Forward this to the partner by the 10th. It is addressed to you "
              "first so you can check it.</p></div>")
    return subject, page, text
