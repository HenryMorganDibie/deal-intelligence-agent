"""
Post drafts for the published monitor editions (African Deal Flow Monitor, African Climate & Green Finance Monitor, Nigeria Election Monitor).

Like the deal drafts, every sentence is taken from the stored edition text: the title block, the opening
paragraph of its executive summary and its main-point bullets, with citation markers removed. Nothing is written by
a language model, so a draft cannot state a figure or a status the edition does not. The edition's own hedging
("announced", "approval reported", "not independently confirmed") is carried into the post unchanged.
"""
from __future__ import annotations

import re
from typing import Optional

APP = "https://deal-intelligence.app"
X_LIMIT = 280
X_LINK_LENGTH = 23

HASHTAGS = {
    "African Deal Flow Monitor": "#Africa #DealFlow #PrivateEquity #DevelopmentFinance",
    "African Climate & Green Finance Monitor": "#Africa #ClimateFinance #GreenFinance #EnergyAccess",
    "Nigeria Election Monitor": "#Nigeria #Nigeria2027 #Elections",
}
_CITATIONS = re.compile(r"\s*(?:\[\d+\])+")


def _clean(text: str) -> str:
    return _CITATIONS.sub("", text).strip()


def _x_length(text: str) -> int:
    return sum(X_LINK_LENGTH if w.startswith(("http://", "https://")) else len(w) for w in text.split(" ")) \
        + text.count(" ")


def parse(answer: str) -> Optional[dict]:
    """Title, edition label, period, executive-summary opening and main-point bullets; None if it is not an edition."""
    lines = [ln.rstrip() for ln in (answer or "").splitlines()]
    if len(lines) < 3 or "|" not in lines[0] or "|" not in lines[1]:
        return None
    title = lines[0].split("|", 1)[1].strip()
    edition, period = (p.strip() for p in lines[1].split("|", 1))
    try:
        start = next(i for i, ln in enumerate(lines) if ln.strip().lower() == "## executive summary")
    except StopIteration:
        return None
    end = next((i for i in range(start + 1, len(lines)) if lines[i].startswith("## ")), len(lines))
    section = lines[start + 1:end]
    paragraphs, current = [], []
    for ln in section:
        if ln.strip():
            current.append(ln)
        elif current:
            paragraphs.append(current)
            current = []
    if current:
        paragraphs.append(current)
    intro = next((" ".join(p) for p in paragraphs if not p[0].lstrip().startswith("- ")), "")
    bullets = [_clean(ln.lstrip()[2:]) for ln in section if ln.lstrip().startswith("- ")]
    count = re.search(r"(\d+) material developments", intro)
    return {"title": title, "edition": edition, "period": period, "intro": _clean(intro).split("\n")[0],
            "bullets": bullets, "count": int(count.group(1)) if count else None}


def draft(row: dict) -> Optional[dict]:
    """One draft (LinkedIn and X) for one edition row {id, question, answer}."""
    parsed = parse(row.get("answer") or "")
    if not parsed or not row.get("id"):
        return None
    link = f"{APP}/shared/research/{row['id']}"
    head = f"{parsed['title']}, {parsed['edition'].lower()} ({parsed['period']})"
    first_sentence = re.split(r"(?<=[.!?])\s", parsed["intro"], maxsplit=1)[0] if parsed["intro"] else ""
    bullets = parsed["bullets"][:4]
    linkedin = "\n\n".join(x for x in (
        f"New edition: {head}.",
        first_sentence or None,
        ("\n".join(f"- {b}" for b in bullets) if bullets else None),
        f"Every item carries a status and its sources, and the report says where evidence is headline-level. "
        f"Read it or download the PDF: {link}",
        HASHTAGS.get(row.get("question") or "", "#Africa #DealFlow"),
    ) if x)
    x = None
    count = parsed["count"]
    for candidate in (
        f"{parsed['title']}, {parsed['edition'].lower()} ({parsed['period']}): "
        + (f"{count} developments tracked, " if count else "") + f"each with its sources and status. {link}",
        f"{parsed['title']}, {parsed['edition'].lower()}: each item with its sources and status. {link}",
        f"{parsed['title']}: {link}",
    ):
        if _x_length(candidate) <= X_LIMIT:
            x = candidate
            break
    return {"kind": f"Monitor edition: {parsed['title']}", "deal_ids": [], "linkedin": linkedin, "x": x}


def drafts(rows: list[dict]) -> list[dict]:
    out = []
    for row in rows or []:
        if isinstance(row, dict) and (d := draft(row)):
            out.append(d)
    return out
