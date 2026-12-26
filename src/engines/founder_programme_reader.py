"""Reads one grant, accelerator or prize page into a directory entry, with no model in the loop.

Every sentence an entry shows is copied from the programme's own page, so the entry says what the page says and nothing
more. A field the page does not state stays "not_stated". A page qualifies only when it is readable, names Africa
clearly, states an offer, states who can apply and shows how to apply. Anything else is refused with the reasons, and
no entry is made from it.

These entries are labelled as machine-read wherever they are shown. They are never marked as reviewed by a person.
"""
from __future__ import annotations

import re
from html.parser import HTMLParser
from typing import Optional
from urllib.parse import urlparse

KINDS = ("grant", "accelerator", "fellowship", "competition", "fund")

_AFRICA = re.compile(r"(?i)\bafric(?:a|an|ans)\b|\b(?:nigeria|kenya|ghana|egypt|ethiopia|rwanda|uganda|tanzania|senegal|"
                     r"morocco|zambia|zimbabwe|south africa|cameroon|ivory coast|c[oô]te d.ivoire|mozambique|botswana|"
                     r"namibia|malawi|sierra leone|liberia|tunisia|algeria|mali|burkina faso|benin|togo|gabon|angola|"
                     r"mauritius|madagascar|dr congo|drc|sudan|somalia|eswatini|lesotho)\b")
_OFFER = re.compile(r"(?i)\bgrants?\b|\bfunding\b|seed capital|\bprizes?\b|\bawards?\b|\bcash\b|stipend|\bmentor\w*|\bcoaching\b|"
                    r"\bcredits\b|equity-free|non-dilutive|\binvestment\b|(?:us\$|\$|€|£|usd|eur)\s?\d")
_ELIGIBILITY = re.compile(r"(?i)\beligib\w*|\bopen to\b|\bmust (?:be|have|live|run|operate)\b|\bwho can apply\b|\brequirements?\b|"
                          r"\bcriteria\b|\bapplicants?\b|(?:founders?|entrepreneurs?|startups?|businesses|companies)\s+"
                          r"(?:based|from|in|operating|with|aged)\b|\baged\b|\byears? old\b")
_APPLY = re.compile(r"(?i)\bapply\b|\bapplications?\b|\bregister\b|\bsubmit\b|\bsign up\b")
_CLOSED = re.compile(r"(?i)\bapplications? (?:are |is |have |has )?(?:now |already )?closed\b|\bcall (?:is |has )?closed\b|"
                     r"\bno longer accept\w*\b|\bhas (?:now )?ended\b|\bis now closed\b|\bapplications closed\b")
_EQUITY_NO = re.compile(r"(?i)\bequity[- ]free\b|\bnon-?dilutive\b|\bno equity\b|\bzero equity\b|\bwithout (?:taking |giving up )?equity\b|"
                        r"\bdoes not (?:take|require) (?:any )?equity\b|\bdo not take (?:any )?equity\b|\bno shares\b")
_EQUITY_YES = re.compile(r"(?i)\b(?:takes?|taking|in exchange for|for)\s+(?:a\s+)?(?:\d+(?:\.\d+)?\s?%\s+)?(?:equity|stake)\b|"
                         r"\b\d+(?:\.\d+)?\s?%\s+(?:of\s+)?(?:equity|stake|shares)\b|\bequity (?:stake|investment) of\b")
_PERIOD_SPLIT = re.compile(r"(?<=[.!?])\s+(?=[A-Z0-9$€£])")
_DASH_RANGE = re.compile(r"(?<=[\dkKmM%])\s?[\u2013\u2014]\s?(?=(?:us\$|[$\u20ac\u00a3])?\d)", re.I)
_DASH = re.compile(r"\s?[\u2013\u2014]\s?")


class _Page(HTMLParser):
    """Visible text nodes in reading order, with the title, first headline and site name."""

    _SKIP = {"script", "style", "noscript", "svg", "template", "head", "nav", "footer"}

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.nodes: list[str] = []
        self.title = ""
        self.h1 = ""
        self.site_name = ""
        self.description = ""
        self._skip = 0
        self._in_title = False
        self._in_h1 = False

    def handle_starttag(self, tag: str, attrs: list) -> None:
        a = dict(attrs)
        if tag == "title":
            self._in_title = True
        elif tag == "meta":
            name = (a.get("property") or a.get("name") or "").lower()
            if name == "og:site_name" and a.get("content"):
                self.site_name = a["content"].strip()
            if name in ("og:description", "description") and a.get("content") and not self.description:
                self.description = a["content"].strip()
        elif tag == "h1" and not self.h1:
            self._in_h1 = True
        if tag in self._SKIP and tag != "head":
            self._skip += 1

    def handle_endtag(self, tag: str) -> None:
        if tag == "title":
            self._in_title = False
        elif tag == "h1":
            self._in_h1 = False
        if tag in self._SKIP and tag != "head" and self._skip:
            self._skip -= 1

    def handle_data(self, data: str) -> None:
        text = re.sub(r"\s+", " ", data).strip()
        if not text:
            return
        if self._in_title:
            self.title += (" " if self.title else "") + text
            return
        if self._in_h1:
            self.h1 += (" " if self.h1 else "") + text
        if not self._skip:
            self.nodes.append(text)


def plain(text: str) -> str:
    """Quoted wording with em and en dashes written out (a range becomes "to"), so no dash appears in stored text."""
    return re.sub(r"\s+", " ", _DASH.sub(", ", _DASH_RANGE.sub(" to ", text))).strip()


def _segments(nodes: list[str]) -> list[str]:
    out: list[str] = []
    for node in nodes:
        for part in _PERIOD_SPLIT.split(node):
            part = part.strip()
            if 25 <= len(part) <= 420:
                out.append(part)
    return out


def _pick(segments: list[str], rx: "re.Pattern[str]", limit_chars: int, *, need: Optional["re.Pattern[str]"] = None) -> str:
    chosen: list[str] = []
    total = 0
    for s in segments:
        if rx.search(s) and (need is None or need.search(s)) and s not in chosen:
            if total + len(s) > limit_chars:
                break
            chosen.append(s)
            total += len(s) + 1
            if len(chosen) == 3:
                break
    return " ".join(chosen)


def _kind(title: str, text: str) -> Optional[str]:
    head = f"{title}".lower()
    for kind, rx in (("accelerator", r"accelerat(?:or|ed)|incubat|bootcamp|startupper"), ("fellowship", r"fellowship"),
                     ("competition", r"prize|competition|challenge|award|contest"), ("grant", r"\bgrants?\b"),
                     ("fund", r"\bfund\b")):
        if re.search(rx, head):
            return kind
    low = text.lower()
    counts = {kind: len(re.findall(rx, low)) for kind, rx in (
        ("accelerator", r"accelerator|incubat"), ("fellowship", r"fellowship"), ("competition", r"prize|competition|challenge"),
        ("grant", r"\bgrants?\b"))}
    best = max(counts, key=lambda k: counts[k])
    return best if counts[best] >= 4 else None


_LISTING = re.compile(r"(?i)^\s*\d+\s|\b(?:top|best)\s+\d*\s*\w*\s*(?:funding|grants?|accelerators?|programmes?|programs?|opportunit)|opportunities|"
                      r"\blist of\b|\bgrants?\s+(?:open|in|for)\b.*\b20\d\d\b|\bhow to\b|\bguide\b|\bround-?up\b|\bwhere to\b|"
                      r"\bstartup grants in\b")
LISTING_REASON = "The page reads as a list or an article, not one programme's own page."


def looks_like_listing(name: str) -> bool:
    """A title such as "8 Grants Open for African Entrepreneurs" or "Top Funding Opportunities" names a roundup, not a
    programme. Official programme pages are named after the programme."""
    return bool(_LISTING.search(name or ""))


_GENERIC_WORDS = {"programme", "program", "accelerator", "accelerated", "africa", "african", "africans", "grant", "grants", "fund", "funds",
                  "prize", "prizes", "award", "awards", "fellowship", "fellowships", "startup", "startups", "founder", "founders",
                  "entrepreneur", "entrepreneurs", "entrepreneurship", "foundation", "institute", "trust", "global", "international",
                  "innovation", "business", "women", "youth", "young", "challenge", "competition", "cohort", "application", "applications",
                  "apply", "call", "open", "opens", "ventures", "venture", "capital", "support", "tech", "technology", "digital"}
OFFSITE_REASON = "The page is not on the programme's own site: its address shares no distinctive word with the programme's name."


def on_own_site(name: str, url: str) -> bool:
    """A programme's own page sits on a site named for the programme or its organiser (tonyelumelufoundation.org for the
    Tony Elumelu Foundation programme). A directory or news site reporting on it does not. When no distinctive word
    of the name appears in the address, the page is treated as not official: accuracy over coverage."""
    host = (urlparse(url).hostname or "").removeprefix("www.").lower()
    labels = [lab for lab in re.split(r"[.\-]", host) if len(lab) >= 4]
    words = [w for w in re.findall(r"[a-z0-9]+", plain(name).lower()) if len(w) >= 4 and w not in _GENERIC_WORDS and not w.isdigit()]
    return any(w in host or any(lab in w for lab in labels) for w in words)


def _name(page: _Page, host: str) -> str:
    raw = (page.h1 or page.title).strip()
    first = re.split(r"\s+[|\u2013\u2014]\s+|\s+-\s+", raw)[0].strip() if raw else ""
    if not first and page.title:
        first = re.split(r"\s+[|\u2013\u2014]\s+|\s+-\s+", page.title)[0].strip()
    name = plain(first)
    return name if 4 <= len(name) <= 90 else ""


def read_programme(html: str, url: str, today: str) -> dict:
    """{"ok": True, "entry": {...}} when the page qualifies, else {"ok": False, "reasons": [...]}."""
    page = _Page()
    try:
        page.feed(html or "")
    except Exception:                                    # a malformed page is a page that cannot be read
        return {"ok": False, "reasons": ["The page could not be parsed."]}
    segments = _segments(page.nodes)
    text = " ".join(page.nodes)
    reasons: list[str] = []
    if len(text) < 600:
        reasons.append("The page has too little readable text.")
    host = (urlparse(url).hostname or "").removeprefix("www.")
    name = _name(page, host)
    if not name:
        reasons.append("The page has no usable programme name.")
    elif looks_like_listing(name) or looks_like_listing(page.title):
        reasons.append(LISTING_REASON)
    elif not on_own_site(name, url):
        reasons.append(OFFSITE_REASON)
    africa = len(_AFRICA.findall(f"{page.title} {page.h1} {page.description} {text}"))
    if africa < 3:
        reasons.append("The page does not name Africa clearly.")
    if _CLOSED.search(text):
        reasons.append("The page says applications are closed.")
    offer = plain(_pick(segments, _OFFER, 480))
    eligibility = plain(_pick(segments, _ELIGIBILITY, 480))
    if not offer:
        reasons.append("The page states no offer.")
    if not eligibility:
        reasons.append("The page states no eligibility rule.")
    if not _APPLY.search(text):
        reasons.append("The page shows no way to apply.")
    kind = _kind(f"{page.title} {page.h1}", text)
    if not kind:
        reasons.append("The kind of programme is not clear from the page.")
    if reasons:
        return {"ok": False, "reasons": reasons}
    equity = "no" if _EQUITY_NO.search(text) else "yes" if _EQUITY_YES.search(text) else "not_stated"
    entry = {
        "name": name,
        "kind": kind,
        "run_by": plain(page.site_name) or host,
        "offer_text": offer,
        "equity_taken": equity,
        "who_can_apply": eligibility,
        "route": "programme_application",
        "url": url,
        "note": "Apply through the programme's own page. Check the page for the current call.",
        "sources": [{"label": name[:60], "url": url}],
        "evidence_note": ("Read automatically from the programme's official page. The wording is copied from the page and "
                          "was not reviewed by a person. A field the page does not state is shown as not stated."),
        "checked_on": today,
        "origin": "auto",
    }
    return {"ok": True, "entry": entry}
