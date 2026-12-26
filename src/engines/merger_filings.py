"""Official merger-control filings: decisions and notices published by competition authorities.

A competition authority reviewing or clearing a named transaction is official evidence that the deal is
real, independent of the press. These records confirm African M&A signals in the backtest and in live
outcome labelling, where few exchange disclosures are machine-readable.

Sources (public-sector publications, read from the authorities' own sites):
  COMESA Competition Commission   merger notices, decisions and summaries for its 21 member states
                                  (each document's own date is read from its first page, because the site's
                                  upload dates reflect a 2026 migration, not the decision)
  Competition Commission of South Africa   the quarterly Government Gazette lists of merger decisions
                                  (dated by the filing month in each case number) and its media statements
  Competition Authority of Kenya   the determinations page: one decision per notified transaction, read from the
                                  decision's own first page (parties, stake, outcome); dated by the month folder
                                  the decision is published under

The committed snapshot is src/data/merger_filings.json, refreshed by scripts/refresh_merger_filings.py;
each refresh reads only documents it has not seen. Only metadata is kept: authority, parties, date, a
short excerpt naming the parties, and the link to the authority's document.
"""
from __future__ import annotations

import html
import io
import json
import logging
import re
from datetime import date, datetime
from pathlib import Path
from typing import Callable, Iterable, Optional
from urllib.parse import quote, unquote

import httpx
from src.utils.storage import read_text_or_gzip

log = logging.getLogger(__name__)

_REFERENCE = Path(__file__).resolve().parent.parent / "data"
FILINGS_PATH = _REFERENCE / "merger_filings.json"

COMESA_MEDIA = "https://www.comesacompetition.org/wp-json/wp/v2/media"
SA_MEDIA = "https://www.compcom.co.za/wp-json/wp/v2/media"
COMESA = "COMESA Competition Commission"
SOUTH_AFRICA = "Competition Commission of South Africa"
KENYA = "Competition Authority of Kenya"
CAK_BASE = "https://www.cak.go.ke"
CAK_LIST = CAK_BASE + "/information-center/CAK-latest-determinations"
# COMESA member states (ISO2): a COMESA filing evidences deals touching these markets.
COMESA_MEMBERS = {"BI", "KM", "CD", "DJ", "EG", "ER", "SZ", "ET", "KE", "LY", "MG", "MW", "MU", "RW", "SC", "SO",
                  "SD", "TN", "UG", "ZM", "ZW"}
_HEADERS = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) deal-intelligence-agent/1.0 (research; merger filings)"}

_MONTHS = {m: i for i, m in enumerate(("january", "february", "march", "april", "may", "june", "july", "august",
                                        "september", "october", "november", "december"), 1)}
_MON = {k[:3]: v for k, v in _MONTHS.items()}
_COMESA_KEEP = re.compile(r"(?i)merger|website[-\s_]*notice|summary|decision|statement[-\s_]*of[-\s_]*merger|acquisition")
_COMESA_SKIP = re.compile(r"(?i)warning|investigation|regulation|guideline|statistic|review\b|practice[-\s_]*note|"
                          r"form[-\s_]?\d|consumer|funeral|press|newsletter|template|application")


# ── Dates ─────────────────────────────────────────────────────────────────────

def _valid(y: int, m: int, d: int) -> Optional[str]:
    try:
        return date(y, m, d).isoformat() if 2005 <= y <= 2100 else None
    except ValueError:
        return None


def date_in_name(name: str) -> Optional[str]:
    """A date written into a file name: 20210817, 2021-08-17, 23.9.19, 10.08.26."""
    m = re.search(r"(?<!\d)(20[0-3]\d)[-_.]?(0[1-9]|1[0-2])[-_.]?([0-3]\d)(?!\d)", name)
    if m:
        return _valid(int(m[1]), int(m[2]), int(m[3]))
    m = re.search(r"(?<!\d)([0-3]?\d)[._-](0?[1-9]|1[0-2])[._-](20)?(\d\d)(?!\d)", name)
    if m:
        return _valid(2000 + int(m[4]), int(m[2]), int(m[1]))
    return None


def date_in_text(text: str) -> Optional[str]:
    """The first written date in a document: "12 March 2025", "12th March, 2025", "March 12, 2025", "12/03/2025"."""
    t = " ".join(text.split())
    candidates = []
    for m in re.finditer(r"\b([0-3]?\d)(?:st|nd|rd|th)?\s+(?:of\s+)?([A-Za-z]{3,9})\.?,?\s+(20\d\d)\b", t):
        mon = _MONTHS.get(m[2].lower()) or _MON.get(m[2].lower()[:3])
        if mon:
            candidates.append((m.start(), _valid(int(m[3]), mon, int(m[1]))))
    for m in re.finditer(r"\b([A-Za-z]{3,9})\.?\s+([0-3]?\d)(?:st|nd|rd|th)?,?\s+(20\d\d)\b", t):
        mon = _MONTHS.get(m[1].lower()) or _MON.get(m[1].lower()[:3])
        if mon:
            candidates.append((m.start(), _valid(int(m[3]), mon, int(m[2]))))
    for m in re.finditer(r"\b([0-3]?\d)/([01]?\d)/(20\d\d)\b", t):
        candidates.append((m.start(), _valid(int(m[3]), int(m[2]), int(m[1]))))
    found = [d for _, d in sorted(candidates) if d]
    return found[0] if found else None


def date_from_case_number(case: str) -> Optional[str]:
    """South African case numbers carry the filing month: "2026Mar0016" (spaces are common in the gazette)."""
    m = re.search(r"(20\d\d)\s*([A-Za-z]{3})\s*[a-z]?\s*(\d{3,4})", case.replace(" ", ""))
    if not m:
        return None
    mon = _MON.get(m[2].lower())
    return _valid(int(m[1]), mon, 15) if mon else None


# ── Parties ───────────────────────────────────────────────────────────────────

_TITLE_NOISE = re.compile(
    r"(?i)\b(summary|of|merger|transaction|website|notice|for|the|executive|cid|decision|statement|no|redacted|"
    r"non[-\s]?confidential|version|stamped|compressed|panel|final|updated?|and|involving|proposed|inquiry|into|"
    r"phase|\d+)\b")


def parties_from_title(title: str) -> list[str]:
    """Party names from a COMESA document title: "Summary-of-Merger-Transaction-TCCC_CCBA" -> ["TCCC", "CCBA"]."""
    t = re.sub(r"[_]+", " | ", title)
    t = re.sub(r"(?<=[A-Za-z])-(?=[A-Za-z])", " ", t)
    t = re.sub(r"\s+-\s+", " | ", t)
    t = re.sub(r"(?i)\s+and\s+", " | ", t)
    t = _TITLE_NOISE.sub(" ", t)
    parts = [" ".join(re.sub(r"[-.,;:]+(?=\s|$)", " ", p).split()) for p in t.split("|")]
    return [p for p in parts if len(p) >= 2 and not p.isdigit()]


# ── Competition Authority of Kenya ────────────────────────────────────────────

_CAK_FILE = re.compile(r"/sites/default/files/determinations/(20\d\d)-(0[1-9]|1[0-2])/([^/\"?#]+\.pdf)", re.I)
_CAK_TITLE = re.compile(r"(?is)\bDECISION\s+ON\s+(?:THE\s+)?(?:PROPOSED\s+)?(.+?)\s+BY\s+(.+?)(?=\s+1\.\s|\s+Page\s+\d|$)")
_CAK_KIND = re.compile(r"(?i)^(acquisition|merger|joint venture|takeover|disposal|transfer)\b[\s,]*(?:of\s+)?")
_CAK_SCOPE = re.compile(
    r"(?i)^(?:(?:sole|joint)\s+control\s+of|control\s+of|certain\s+assets\s+of|(?:the\s+)?assets\s+of|the\s+business\s+of|"
    r"(?:an?\s+)?(?:additional\s+)?(?:approximately\s+)?(?:outstanding\s+)?(?:\w+\s+percent\s+)?\(?\d[\d.]*\s*%?\)?\s*"
    r"(?:aggregate\s+)?(?:beneficial\s+)?(?:of\s+)?(?:the\s+)?(?:issued\s+)?"
    r"(?:(?:ordinary\s+)?share\s+capital|shares?|shareholding|ownership|equity(?:\s+interest)?|stake)?\s*(?:of|in)?|"
    r"outstanding\s+\w+\s+percent\s+\(\d+%\)\s+shareholding\s+in|the)\s+")
_CAK_STAKE = re.compile(r"(?i)\b(\d{1,3}(?:\.\d{1,2})?)\s*(?:%|per\s*cent)")


def _tidy_party(name: str) -> str:
    name = re.sub(r"\s*\(\d\)\s*$", "", name)                 # "(1)": a re-upload of the same document
    name = re.sub(r"(?i)\s*\((?:under\s+administration|in\s+administration|in\s+liquidation|in\s+receivership)\)", "", name)
    return re.sub(r"(?i)^the\s+", "", " ".join(name.replace("\n", " ").split()).strip(" ,.;"))


def parse_cak_decision(text: str, filename: str = "") -> Optional[dict]:
    """Acquirer, target, outcome and stake from a CAK decision's first page; None if it is not a merger decision.

    "CAK DECISION ON THE PROPOSED ACQUISITION OF CONTROL OF EAST AFRICAN CABLES PLC (UNDER ADMINISTRATION) BY CABLE
    EXPERTS LIMITED" -> target East African Cables PLC, acquirer Cable Experts Limited, kind acquisition."""
    t = " ".join(text.split())
    filename = unquote(filename)
    m = _CAK_TITLE.search(t)
    if m and not _CAK_KIND.match(m[1].strip()):              # "...decision on complaints by X": not a transaction
        m = None
    if not m and filename:                                  # the file name carries the same title: "Decision_on_Proposed_..._by_X"
        m = _CAK_TITLE.search(re.sub(r"(?i)\.pdf$", "", filename).replace("_", " ").replace("%20", " ").strip() + " 1. ")
    kind = target = acquirer = None
    if m:
        what, acquirer = m[1].strip(), _tidy_party(m[2])
        km = _CAK_KIND.match(what)
        kind = km[1].lower() if km else "acquisition"
        rest = what[km.end():] if km else what
        while (sm := _CAK_SCOPE.match(rest)):
            rest = rest[sm.end():]
        target = _tidy_party(rest)
    else:                                                   # fall back to the file name: "... A v B.pdf"
        base = re.sub(r"(?i)\.pdf$", "", filename).replace("%20", " ").replace("_", " ")
        fm = re.search(r"(?i)\bv\s+(.+)$", base)
        if not fm:
            return None
        acquirer = _tidy_party(re.sub(r"(?i)^.*?DECISION\s+(?:ON\s+)?(?:THE\s+)?", "", base[:fm.start()]))
        target, kind = _tidy_party(fm[1]), "acquisition"
    if not target or not acquirer or len(target) > 160 or len(acquirer) > 160:
        return None
    # Paragraph 1 states the decision. Judge it, not the whole page: party names carry full stops ("B.F S.p.A").
    pm = re.search(r"(?s)\b1\.\s+(The\s+Competition\s+Authority.+?)(?=\s2\.\s|$)", t)
    para = pm[1] if pm else t[:1200]
    if re.search(r"(?i)\b(declin|reject|prohibit|not\s+approv)", para):
        outcome = "prohibited"
    elif re.search(r"(?i)\bunconditional", para):
        outcome = "approved_unconditionally"
    elif re.search(r"(?i)\bapproved\b", para) and re.search(r"(?i)\b(subject\s+to|with)\b[^.]{0,40}\bcondition", para):
        outcome = "approved_with_conditions"
    elif re.search(r"(?i)\bapproved\b", para):
        outcome = "approved"
    else:
        outcome = None
    stake = None
    sm = _CAK_STAKE.search(m[1]) if m else None
    if not sm:
        sm = re.search(r"(?i)(?:will\s+hold|hold(?:ing)?|acquir\w+)[^.]{0,80}?\b(\d{1,3}(?:\.\d{1,2})?)\s*(?:%|per\s*cent)", t)
    if sm and 0 < float(sm[1]) <= 100:
        stake = float(sm[1])
    return {"kind": kind, "acquirer": acquirer, "target": target, "outcome": outcome, "stake_pct": stake}


def fetch_cak(client: httpx.Client, seen: set[str]) -> list[dict]:
    """Every decision on the CAK determinations pages that has not been read yet (newest pages first)."""
    out: list[dict] = []
    for page in range(0, 15):
        r = client.get(CAK_LIST, params={"page": page})
        if r.status_code != 200:
            break
        files, ordered = {}, []
        for m in _CAK_FILE.finditer(r.text.replace("%20", " ").replace("&amp;", "&")):
            path = m[0]
            if path not in files:
                files[path] = (m[1], m[2], m[3])
                ordered.append(path)
        if not ordered:
            break
        fresh = 0
        for path in ordered:
            year, month, name = files[path]
            key = "cak:" + re.sub(r"[^a-z0-9]+", "-", f"{year}-{month}-{name[:-4]}".lower())[:120].strip("-")
            if key in seen:
                continue
            fresh += 1
            url = CAK_BASE + quote(path, safe="/%")
            try:
                text = _pdf_text(client, url, pages=2)
            except Exception as e:
                log.info("CAK decision unreadable %s: %s", url, e)
                continue
            parsed = parse_cak_decision(text, name)
            if not parsed:                                  # penalties, consumer cases and other non-merger papers
                out.append({"id": key, "authority": KENYA, "title": name[:-4], "list": True, "url": url,
                            "parties": [], "date": None, "markets": ["KE"]})
                continue
            out.append({"id": key, "authority": KENYA, "title": f"{parsed['acquirer']} / {parsed['target']}"[:240],
                        "parties": [parsed["acquirer"], parsed["target"]], "date": f"{year}-{month}-15",
                        "date_basis": "month the decision was published", "url": url,
                        "excerpt": " ".join(text.split())[:400], "markets": ["KE"], **parsed})
        if fresh == 0 and any(k for k in seen if k.startswith("cak:")):
            break                                           # a page already read in full: older ones are held
    return out


# ── Nigeria, Namibia and Botswana ─────────────────────────────────────────────

NIGERIA = "Federal Competition and Consumer Protection Commission (Nigeria)"
NAMIBIA = "Namibian Competition Commission"
BOTSWANA = "Competition and Consumer Authority (Botswana)"
FCCPC_LIST = "https://mergers.fccpc.gov.ng/publications"
NACC_PAGES = (("https://www.nacc.com.na/determined-mergers-and-acquisitions", "determined"),
              ("https://www.nacc.com.na/mergers-under-investigation", "under_review"))
CCA_BASE = "https://www.competitionauthority.co.bw"
CCA_LISTS = (CCA_BASE + "/merger-decisions", CCA_BASE + "/merger-notices")

_FCCPC_CARD = re.compile(r'(?s)<h4 class="pub-card-title"[^>]*>(.*?)</h4>(.*?)(?=<h4 class="pub-card-title"|\Z)')
_TAGS = re.compile(r"(?s)<[^>]+>")
_ROLE = re.compile(r"(?i)\s*\((?:acquirer|acquiring|target|acquiree|purchaser|vendor|seller|merging party)s?\)\s*")
_DAY_MON_YEAR = re.compile(r"(?i)\b(\d{1,2})\s+([A-Za-z]{3})[a-z]*\.?,?\s+(20\d\d)\b")


def _text(fragment: str) -> str:
    return " ".join(html.unescape(_TAGS.sub(" ", fragment)).split())


def _dmy(text: str) -> Optional[str]:
    """The first '4 Dec. 2026' or 'Thursday, 07 Nov 2024' style date in `text`."""
    m = _DAY_MON_YEAR.search(text or "")
    return _valid(int(m[3]), _MON[m[2].lower()], int(m[1])) if m and m[2].lower() in _MON else None


def _slug(text: str, limit: int = 100) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")[:limit]


def parse_fccpc_cards(page: str) -> list[dict]:
    """Merger notifications and decisions on the FCCPC portal (published within days of the notification)."""
    out = []
    for m in _FCCPC_CARD.finditer(page):
        title, body = _text(m[1]), m[2]
        link = re.search(r'href="(https://mergers\.fccpc\.gov\.ng/publications/(\d+)-[^"]*)"', body)
        published = re.search(r"Published:\s*([^<]+)<", body)
        when = _dmy(published[1]) if published else None
        if not (link and when):
            continue
        row = re.search(r'(?s)Parties:</div>\s*<div[^>]*>(.*?)</div>', body)
        raw = re.split(r"\s*\|\s*", _text(row[1])) if row else []
        parties = [n for n in (_ROLE.sub(" ", p).strip() for p in raw or title.split(" / ")) if n]
        if not parties:
            parties = [n for n in (_ROLE.sub(" ", p).strip() for p in title.split(" / ")) if n]
        acquirers = [_ROLE.sub("", p).strip() for p in raw if re.search(r"(?i)\((acquirer|acquiring|purchaser)", p)]
        targets = [_ROLE.sub("", p).strip() for p in raw if re.search(r"(?i)\((target|acquiree)", p)]
        badge = re.search(r'pub-type-badge[^"]*"\s*>\s*([A-Za-z ]+?)\s*<', body)
        stage = "decision" if badge and badge[1].strip().lower().startswith("decision") else "notified"
        ref = re.search(r"(FCCPC\|[^<\s]+)", body)
        subject = re.search(r'(?s)Subject:</div>.*?<a[^>]*>(.*?)</a>', body)
        out.append({
            "id": f"fccpc:{link[2]}", "authority": NIGERIA, "title": title[:240], "parties": parties,
            "acquirer": "; ".join(acquirers) or None, "target": "; ".join(targets) or None,
            "date": when, "date_basis": "date the FCCPC published the notice", "url": link[1],
            "excerpt": (_text(subject[1]) if subject else title)[:400], "markets": ["NG"], "stage": stage,
            "case_ref": html.unescape(ref[1]) if ref else None,
        })
    return out


def fetch_fccpc(client: httpx.Client, seen: set[str]) -> list[dict]:
    """Notifications and decisions on the FCCPC merger portal that have not been read (newest pages first)."""
    out: list[dict] = []
    for page in range(1, 60):
        r = client.get(FCCPC_LIST, params={"page": page})
        if r.status_code != 200:
            break
        rows = parse_fccpc_cards(r.text)
        if not rows:
            break
        fresh = [x for x in rows if x["id"] not in seen]
        out += fresh
        seen |= {x["id"] for x in fresh}
        if not fresh and any(k.startswith("fccpc:") for k in seen):
            break
    return out


def parse_nacc_table(page: str, status: str) -> list[dict]:
    """Rows of the Namibian Competition Commission's determined / under-investigation tables."""
    out = []
    for tr in re.findall(r"(?s)<tr[^>]*>(.*?)</tr>", page):
        cells = re.findall(r"(?s)<td([^>]*)>(.*?)</td>", tr)
        if len(cells) < 6:
            continue
        case = _text(cells[0][1])
        if not re.match(r"(?i)20\d\d[A-Z]{3}\d+", case):
            continue
        link = re.search(r'href="([^"]+)"', cells[0][1])
        received = re.search(r'data-sort="(20\d\d-\d\d-\d\d)', cells[1][0]) or None
        received = received[1] if received else _dmy(_text(cells[1][1]))
        determined = _dmy(_text(cells[2][1])) if status == "determined" else None
        acquirer, target, kind = _text(cells[3][1]), _text(cells[4][1]), _text(cells[5][1])
        when = determined or received
        if when and when > date.today().isoformat():        # a mistyped future date: fall back to the case month
            when, determined = date_from_case_number(case), None
        if not when:
            continue
        out.append({
            "id": f"nacc:{case.lower()}:{status}", "authority": NAMIBIA, "title": f"{acquirer} / {target}"[:240],
            "parties": [acquirer, target], "acquirer": acquirer, "target": target, "date": when,
            "date_basis": "determination date" if determined else "date the notification was received",
            "url": ("https://www.nacc.com.na" + link[1]) if link and link[1].startswith("/") else (link[1] if link else NACC_PAGES[0][0]),
            "excerpt": f"{case}: {acquirer} / {target} ({kind})"[:400], "markets": ["NA"], "stage": status,
            "case_ref": case, "merger_type": kind or None,
        })
    return out


def fetch_namibia(client: httpx.Client, seen: set[str]) -> list[dict]:
    out: list[dict] = []
    for url, status in NACC_PAGES:
        r = client.get(url)
        if r.status_code != 200:
            continue
        fresh = [x for x in parse_nacc_table(r.text, status) if x["id"] not in seen]
        out += fresh
        seen |= {x["id"] for x in fresh}
    return out


_CCA_ROW = re.compile(r'(?s)<a href="(/merger-(?:decision|notice)-[^"]+)"[^>]*>(.*?)</a>.*?<time datetime="(20\d\d-\d\d-\d\d)')
_CCA_TITLE = re.compile(r"(?i)^merger\s+(decision|notice)\s+no\.?\s*(\d+)\s+(20\d\d)\s*[-–—]\s*(.+)$")


def parse_cca_rows(page: str) -> list[dict]:
    """Merger decisions and notices listed by Botswana's Competition and Consumer Authority."""
    out = []
    for path, raw, day in _CCA_ROW.findall(page):
        title = _text(raw)
        m = _CCA_TITLE.match(title)
        if not m:
            continue
        names = [n.strip() for n in re.split(r"\s+and\s+", m[4], maxsplit=1)] if m[4].count(" and ") == 1 else [m[4].strip()]
        out.append({
            "id": "cca-bw:" + _slug(path.lstrip("/")), "authority": BOTSWANA, "title": m[4][:240], "parties": names,
            "acquirer": names[0] if len(names) == 2 else None, "target": names[1] if len(names) == 2 else None,
            "date": day, "date_basis": "date the authority posted it", "url": CCA_BASE + path,
            "excerpt": title[:400], "markets": ["BW"], "stage": "decision" if m[1].lower() == "decision" else "notified",
        })
    return out


def fetch_botswana(client: httpx.Client, seen: set[str]) -> list[dict]:
    out: list[dict] = []
    for base in CCA_LISTS:
        held: set[str] = set()
        for page in range(0, 40):
            r = client.get(base, params={"page": page})
            if r.status_code != 200:
                break
            rows = parse_cca_rows(r.text)
            if not rows or all(x["id"] in held for x in rows):
                break
            held |= {x["id"] for x in rows}
            fresh = [x for x in rows if x["id"] not in seen]
            out += fresh
            seen |= {x["id"] for x in fresh}
            if not fresh:
                break
    return out


# ── Fetching ──────────────────────────────────────────────────────────────────

def _media(client: httpx.Client, base: str, term: str) -> list[dict]:
    out, page = [], 1
    while page <= 10:
        r = client.get(base, params={"search": term, "per_page": 100, "page": page,
                                     "_fields": "id,date,title,source_url,mime_type"})
        if r.status_code != 200:
            break
        rows = r.json()
        if not rows:
            break
        out += rows
        page += 1
    return out


def _pdf_text(client: httpx.Client, url: str, pages: int = 1) -> str:
    from pypdf import PdfReader
    r = client.get(url, timeout=60)
    r.raise_for_status()
    from src.engines import document_forensics
    document_forensics.observe(r.content, url)
    reader = PdfReader(io.BytesIO(r.content))
    return " ".join((reader.pages[i].extract_text() or "") for i in range(min(pages, len(reader.pages))))


_TARGET_HOME = re.compile(r"(?:Target(?:\s+Firm)?|Target\s+Company)\s+is\s+(?:a\s+|an\s+)?[^.]{0,120}?"
                          r"(?:incorporated|registered|domiciled)[^.]{0,80}?\bin\s+(?:the\s+)?(?P<where>[A-Z][A-Za-z' ]{2,30})")


def target_home(text: str) -> Optional[str]:
    """Where a COMESA notice says the target is incorporated ("a Global Business Licence company in Mauritius"), kept
    because the stored excerpt is too short to hold it and the party names rarely show a country."""
    m = _TARGET_HOME.search(" ".join((text or "").split()))
    return m.group("where").strip() if m else None


_TARGET_ACTIVITY = re.compile(r"Target(?:\s+Firm)?\s+is\s+active\s+in\s+(?P<what>[^.]{5,160})")


def target_activity(text: str) -> Optional[str]:
    """What a COMESA notice says the target does ("the production and supply of wheat flour, maize, pasta, and
    bran"), kept because a notice rarely states a sector and the stored excerpt is too short to hold this."""
    m = _TARGET_ACTIVITY.search(" ".join((text or "").split()))
    return m.group("what").strip() if m else None


def fetch_comesa(client: httpx.Client, seen: set[str]) -> list[dict]:
    items: dict[int, dict] = {}
    for term in ("merger", "notice", "decision", "summary", "statement", "acquisition"):
        for row in _media(client, COMESA_MEDIA, term):
            items[row["id"]] = row
    out = []
    for row in items.values():
        title = html.unescape(row["title"]["rendered"])
        url = row.get("source_url") or ""
        key = f"comesa:{row['id']}"
        if key in seen or not url.lower().endswith(".pdf") or not _COMESA_KEEP.search(title) or _COMESA_SKIP.search(title + url):
            continue
        try:
            text = _pdf_text(client, url)
        except Exception as e:
            log.info("COMESA document unreadable %s: %s", url, e)
            continue
        when = date_in_name(title) or date_in_name(url.rsplit("/", 1)[-1]) or date_in_text(text)
        out.append({"id": key, "authority": COMESA, "title": title, "parties": parties_from_title(title),
                    "date": when, "date_basis": "document" if when else None, "url": url,
                    "excerpt": " ".join(text.split())[:400], "markets": sorted(COMESA_MEMBERS),
                    **({"target_home": home} if (home := target_home(text)) else {}),
                    **({"target_activity": what} if (what := target_activity(text)) else {})})
    return out


_SA_CASE = re.compile(r"Case\s+number:\s*([0-9A-Za-z ]{8,16}?)\s*[–—-]\s*(.+?)(?=\s*\d+\.\s+Case\s+number:|\Z)", re.S)


def sa_gazette_entries(text: str, url: str) -> list[dict]:
    """Entries of one South African gazette list: "Case number: 2026Mar0016 – Acquirer and Target"."""
    out = []
    for m in _SA_CASE.finditer(" ".join(text.split())):
        case, body = m[1].strip(), m[2].strip()
        parties = [p.strip(" ,.;") for p in re.split(r"\s+and\s+", body, maxsplit=1) if p.strip()]
        out.append({"id": f"za:{re.sub(r'[^0-9A-Za-z]', '', case)}", "authority": SOUTH_AFRICA, "title": body[:240],
                    "parties": parties, "date": date_from_case_number(case), "date_basis": "case number filing month",
                    "case_number": re.sub(r"\s+", "", case), "url": url, "excerpt": body[:400], "markets": ["ZA"]})
    return out


def fetch_south_africa(client: httpx.Client, seen: set[str]) -> list[dict]:
    rows: dict[int, dict] = {}
    for term in ("merger notices", "approves", "merger"):
        for row in _media(client, SA_MEDIA, term):
            rows[row["id"]] = row
    out = []
    for row in rows.values():
        title = html.unescape(row["title"]["rendered"])
        url = row.get("source_url") or ""
        if not url.lower().endswith(".pdf"):
            continue
        if re.search(r"(?i)merger\s*notices", title) and f"za-list:{row['id']}" not in seen:
            try:
                text = _pdf_text(client, url, pages=20)
            except Exception as e:
                log.info("South African gazette list unreadable %s: %s", url, e)
                continue
            entries = [e for e in sa_gazette_entries(text, url) if e["id"] not in seen]
            out += entries + [{"id": f"za-list:{row['id']}", "authority": SOUTH_AFRICA, "title": title, "list": True,
                               "url": url, "parties": [], "date": None, "markets": ["ZA"]}]
        elif re.search(r"(?i)\b(approves|approved|prohibits|clears)\b", title) and f"za:{row['id']}" not in seen:
            out.append({"id": f"za:{row['id']}", "authority": SOUTH_AFRICA, "title": title,
                        "parties": parties_from_title(re.sub(r"(?i).*?\b(approves|approved|prohibits|clears)\b", "", title)),
                        "date": row["date"][:10], "date_basis": "media statement", "url": url,
                        "excerpt": title[:400], "markets": ["ZA"]})
    return out


def refresh(path: Optional[Path] = None, client: Optional[httpx.Client] = None) -> dict:
    """Add documents not yet in the snapshot; keep everything already read."""
    path = path or FILINGS_PATH
    current = load(path)
    seen = {r["id"] for r in current.get("filings", [])}
    c = client or httpx.Client(timeout=60, headers=_HEADERS, follow_redirects=True)
    added = []
    for name, fetch in (("COMESA", fetch_comesa), ("South Africa", fetch_south_africa), ("Kenya", fetch_cak),
                         ("Nigeria", fetch_fccpc), ("Namibia", fetch_namibia), ("Botswana", fetch_botswana)):
        try:
            new = fetch(c, seen)
        except Exception as e:                       # one authority being down never loses the other
            log.warning("%s merger filings unavailable: %s", name, e)
            continue
        added += new
        seen |= {r["id"] for r in new}
    snapshot = {"generated_at": datetime.utcnow().isoformat(timespec="seconds") + "Z",
                "sources": [COMESA, SOUTH_AFRICA, KENYA, NIGERIA, NAMIBIA, BOTSWANA],
                "filings": sorted(current.get("filings", []) + added, key=lambda r: (r.get("date") or "", r["id"]))}
    path.write_text(json.dumps(snapshot, indent=0, ensure_ascii=False))
    global _SNAPSHOT
    _SNAPSHOT = None
    return {"added": len(added), "total": len(snapshot["filings"])}


# ── Reading ───────────────────────────────────────────────────────────────────

_SNAPSHOT: Optional[dict] = None


def load(path: Optional[Path] = None) -> dict:
    global _SNAPSHOT
    if path and path != FILINGS_PATH:
        try:
            return json.loads(read_text_or_gzip(path))
        except (OSError, ValueError):
            return {"filings": []}
    if _SNAPSHOT is None:
        try:
            _SNAPSHOT = json.loads(read_text_or_gzip(FILINGS_PATH))
        except (OSError, ValueError):
            _SNAPSHOT = {"filings": []}
    return _SNAPSHOT


def events_for(company: str, ticker: Optional[str] = None, filings: Optional[Iterable[dict]] = None,
               matchers: Optional[list] = None) -> list[dict]:
    """Dated merger-control filings naming this company, as confirmation events for M&A."""
    from src.engines.deterministic_engine import _company_matchers
    ms = matchers if matchers is not None else _company_matchers(company, ticker=ticker)
    if not ms:
        return []
    out, seen = [], set()
    for f in filings if filings is not None else load().get("filings", []):
        if f.get("list") or not f.get("date"):
            continue
        # Judge on the parties and filing text when they name the company; the slug title is a fallback.
        prose = "\n".join([*(f.get("parties") or []), f.get("excerpt") or ""])
        verdict = _names_company(prose, ms)
        if verdict is None:
            verdict = _names_company(f.get("title") or "", ms)
        # One deal often has a notice and a decision on the same day, or several gazette rows.
        key = (f["date"], re.sub(r"[^a-z0-9]", "", (f.get("title") or "").lower()))
        if verdict and key not in seen:
            seen.add(key)
            out.append({"date": f["date"], "signal_types": ["m_and_a_activity"], "official": True,
                        "source": f"{f['authority']} merger filing: {(f.get('title') or '')[:120]}",
                        "url": f.get("url")})
    return out


# A name followed by one of these is still the company ("Access Bank Plc", "MTN Group Limited").
_ENTITY_SUFFIXES = {
    "ag", "bank", "bhd", "capital", "co", "company", "corp", "corporation", "financial", "global", "group",
    "holding", "holdings", "inc", "incorporated", "international", "limited", "llc", "lp", "ltd", "nv",
    "plc", "proprietary", "pty", "sa", "trust",
}
_NEXT_WORD = re.compile(r"[ \t]+([A-Z][\w&'.-]*)")


def _names_company(text: str, matchers: list) -> Optional[bool]:
    """True if the text names the company, False if it only names a namesake, None if neither.

    A match immediately followed by another proper noun is a different entity: "Paramount Aerospace",
    "Coca Cola Sabco". Country subsidiaries are already excluded by the matchers themselves.
    """
    found = False
    for m in matchers:
        pos = 0
        while (hit := m.search(text, pos)) is not None:
            found, pos = True, max(hit.end(), pos + 1)
            nxt = _NEXT_WORD.match(text, hit.end())
            if not nxt or nxt.group(1).lower().strip(".") in _ENTITY_SUFFIXES:
                return True
    return False if found else None


def coverage(markets: Callable[[str], bool] = lambda iso2: True) -> list[str]:
    """Markets with official merger-filing coverage."""
    return sorted(m for m in COMESA_MEMBERS | {"ZA", "KE", "NG", "NA", "BW"} if markets(m))
