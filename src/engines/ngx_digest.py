"""The Monday NGX digest: the week in review plus the exchange's own sector index closes, written for the owner's
inbox so the routine numbers arrive ready to check and post. Facts only, from stored figures; no language model."""
from __future__ import annotations

import html
from typing import Optional


APP = "https://deal-intelligence.app"


def _pts(v: Optional[float]) -> str:
    return "n/a" if v is None else f"{'+' if v > 0 else ''}{v:.2f}%"


def official_lines(official: Optional[dict]) -> list[str]:
    """The exchange's own index closes (percent points already), or a line saying they could not be read."""
    if not official or not official.get("available"):
        return ["Official NGX sector indices: not read this morning, so check the exchange's list before quoting sectors."]
    a = official["asi"]
    out = [f"Official NGX indices, close of {official['as_of']}" + (" (not the newest session)" if official.get("stale") else "") + ":",
           f"- All Share Index {a['level']:,.2f}, {_pts(a.get('day_pct'))} on the day, {_pts(a.get('week_pct'))} over five days"]
    for s in official["sectors"]:
        out.append(f"- {s['name']} {s['level']:,.2f}, {_pts(s.get('day_pct'))} on the day, {_pts(s.get('week_pct'))} over five days")
    return out


def render(week: dict, official: Optional[dict]) -> tuple[str, str, str]:
    """(subject, html, text). The text is the week's pasteable recap, the official table and the page link."""
    a = week.get("asi") or {}
    move = f", All Share Index {a['weekly'] * 100:+.2f}%" if a.get("weekly") is not None else ""
    subject = f"NGX week in review, {week['from']} to {week['to']}{move}"
    link = f"{APP}/markets/week?market=ngx"
    lines = week["text"].split("\n")
    body_lines = lines + ["", *official_lines(official), "", f"Full page with sources: {link}",
                          "Check any figure before you post it. Nothing here was written by a model."]
    text = "\n".join(body_lines)
    parts = [f"<p style='margin:0 0 12px'><strong>{html.escape(lines[0])}</strong></p>"]
    for ln in lines[1:] + [""] + official_lines(official):
        if not ln:
            continue
        parts.append(f"<p style='margin:0 0 8px'>{html.escape(ln)}</p>")
    page = ("<div style='font-family:system-ui,sans-serif;font-size:14px;line-height:1.5;color:#0f172a;max-width:640px'>"
            + "".join(parts)
            + f"<p style='margin:16px 0'><a href='{link}' style='color:#0f172a'>Open the full page with sources</a></p>"
            + "<p style='color:#64748b;font-size:12px'>Check any figure before you post it. Sent to you only; "
              "it is not a subscriber email.</p></div>")
    return subject, page, text
