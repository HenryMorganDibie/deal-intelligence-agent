"""The chart and the post text for one research edition, built from the same deal records as the report itself.

An edition carries a `visual` (the data behind its two charts) and a `post_text` (the numbered list a publisher can
paste into LinkedIn). The web app draws the charts from `visual`, so the numbers on the image, in the post and in the
report can never disagree.

Rules the charts follow, so they cannot mislead:
- Every value is in US dollars, as stored on the deal record, with the original amount shown beside it. Bars in
  different currencies are never drawn on one scale.
- A figure that is not secured capital (pending, proposed or prospective) is drawn hollow.
- The chart says that the values measure different things and are not added up.
- A deal with no disclosed amount has no bar. It is named in the footer.
"""
from __future__ import annotations

from datetime import date
from typing import Optional

from src.engines import content_drafts as cd

# Status groups in the order they are drawn, with the plain words a reader sees.
STATUSES = ("Completed", "Announced", "Pending", "Financing announced")
HOLLOW = frozenset({"Pending"})                       # an amount that is not yet secured capital
_PLACE_FALLBACK = "Africa"


def status_group(d: dict) -> str:
    stage = str(d.get("stage") or "").lower()
    if stage in ("completed", "closed"):
        return "Completed"
    if stage == "pending":
        return "Pending"
    if d.get("deal_type") == "debt_financing":
        return "Financing announced"
    return "Announced"


def _money(usd: float) -> str:
    if usd >= 1e9:
        return f"US${usd / 1e9:.2f}bn".replace(".00bn", "bn")
    if usd >= 1e7:
        return f"US${usd / 1e6:.0f}m"
    if usd >= 1e6:
        return f"US${usd / 1e6:.1f}m"
    return f"US${usd / 1e3:.0f}k"


def _local(d: dict) -> Optional[str]:
    """The amount in its original currency, when that is not US dollars: 'NGN19.02bn'."""
    amount, cur = d.get("amount"), str(d.get("currency") or "").upper()
    if not amount or not cur or cur == "USD":
        return None
    if amount >= 1e9:
        n = f"{amount / 1e9:.2f}".rstrip("0").rstrip(".") + "bn"
    elif amount >= 1e6:
        n = f"{amount / 1e6:.1f}".rstrip("0").rstrip(".") + "m"
    else:
        n = f"{amount:,.0f}"
    return f"{cur}{n}"


def _name(d: dict) -> str:
    return str(d.get("target") or d.get("buyer") or "Company").strip()


def build(picked: list[dict], *, window: str, published: str, evidence: int, publishers: int,
          where=lambda d: _PLACE_FALLBACK) -> dict:
    """The data behind the charts. `where` names a deal's country."""
    counts = []
    for s in STATUSES:
        names = [_name(d) for d in picked if status_group(d) == s]
        if names:
            counts.append({"status": s, "n": len(names), "names": names})
    values, undisclosed = [], []
    for d in picked:
        usd = d.get("amount_usd")
        if not usd or usd <= 0:
            undisclosed.append(_name(d))
            continue
        status = status_group(d)
        values.append({"name": _name(d), "place": where(d), "status": status, "usd": float(usd),
                       "usd_label": _money(float(usd)), "local": _local(d), "hollow": status in HOLLOW})
    values.sort(key=lambda v: -v["usd"])
    return {"version": 1, "title": "Deal status and capital figures", "window": window, "published": published,
            "total": len(picked), "completed": next((c["n"] for c in counts if c["status"] == "Completed"), 0),
            "counts": counts, "values": values, "undisclosed": undisclosed,
            "evidence": evidence, "publishers": publishers,
            "note": "Values are in US dollars as stored on each record. They measure different things "
                    "(price, facility, target) and are not added up. Outlined bars are not secured capital."}


def post_text(visual: dict, picked: list[dict], *, where, report_url: str, start: date, end: date) -> str:
    """A LinkedIn-ready post: a finding first, one line per development, the report in the first comment."""
    n, done = visual["total"], visual["completed"]
    span = f"{start.day} {start:%B} to {end.day} {end:%B %Y}" if start.year == end.year and start.month != end.month \
        else f"{start.day} to {end.day} {end:%B %Y}"
    lead = (f"Only {done} of the {n} African deals we tracked from {span} have closed." if done * 2 < n
            else f"{done} of the {n} African deals we tracked from {span} have closed.")
    rest = [f"{c['n']} {c['status'].lower()}" for c in visual["counts"] if c["status"] != "Completed"]
    lines = []
    for d in picked:
        status = status_group(d)
        sentence = (cd.summary(d) or d.get("headline") or "").strip().rstrip(".")
        if status != "Completed":                       # a deal that has not closed is not described as done
            sentence = sentence.replace(" acquired ", " agreed to acquire ", 1).replace(" sold ", " agreed to sell ", 1)
        usd = d.get("amount_usd")
        stated = bool(usd) and (cd.money(usd) or "") in sentence
        value = "" if stated and not _local(d) else (f" {_money(float(usd))}" + (f" ({_local(d)})" if _local(d) else "") + "." if usd else " Value undisclosed.")
        lines.append(f"\u27a1\ufe0f {_name(d)} ({where(d)}): {sentence}. Status: {status.lower()}.{value}")
    parts = [lead, ("The rest: " + ", ".join(rest) + ".") if rest else "",
             f"The {n} developments and the key players:", *lines,
             "The values measure different things (price, facility, target), so they are not added up.",
             f"Research and data: Deal Intelligence. Full report in the first comment: {report_url}"]
    return "\n\n".join(p for p in parts if p)
