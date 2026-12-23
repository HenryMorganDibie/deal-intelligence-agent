"""Investors in a funding round, read from the article rather than the headline.

A headline names one investor at best ("X raises $5m"); the article usually names the lead and the
participants ("led by A, with participation from B and C"). This module resolves a deal's news link to
the publisher's article, reads its text, and extracts the round's investors sentence by sentence. Every
investor it credits keeps the sentence that names it, so each attribution can be checked.

Sentences about other rounds ("previously raised", "in 2022 it raised") are skipped, so earlier backers
are not credited to this round. Names pass through the investor registry's cleaning, which drops places,
amounts and descriptions.
"""
from __future__ import annotations

import json
import logging
import re
import urllib.parse
from datetime import date
from typing import Optional

import httpx

from src.engines import investors as inv

log = logging.getLogger(__name__)

_BROWSER = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124 Safari/537.36"}

# Where a list of names ends: punctuation, or a word that starts another clause.
_LIST_END = (r"(?=[.;:!?()\[\]—]|,\s+(?:the|a|an|which|while)\s|,?\s+(?:to|in|at|for|which|who|that|as|bringing|taking|valuing|according|"
             r"after|while|following|this|its|their|with|alongside|joined|backed|plus|pour|qui|afin|dont|ainsi|avec|permettr\w*)\b|$)")
# An optional description before the names ("pan-African venture capital firm Norrsken22").
# ("pan-African venture capital firm Norrsken22", "Lagos-based VC fund Zrosk", "Old Mutual subsidiary Next176",
# "le sud-africain PIC"). The role word is lower case, so a capitalised "Fund" stays part of a name.
_NAMES = (r"(?:the\s+|(?:existing|new|returning|current)\s+(?:investors?|backers?)\s+|"
          r"(?:le|la|les|l['’]|des|du)\s*(?:[a-zéèêç-]+\s+){0,2}?|[a-zéèêç]+(?:-[a-zéèêç]+)+\s+)?"
          r"(?:(?:a|an|[A-Za-z][\w'’-]*)\s+(?:[\w'’-]+\s+){0,3}?(?:firm|investor|fund\s+manager|fund|VC|investment\s+arm|"
          r"lender|bank|subsidiary|arm),?\s+)?(?P<names>[A-Z0-9][^.;:!?]{1,240}?)")
# "a manufacturer led by its founder" names management, not a round's lead investor.
_LEAD = [re.compile(r"(?<!manufacturer )(?<!company )(?<!firm )(?<!startup )(?<!business )(?<!platform )(?<!group )"
                    r"(?<!operator )(?<!developer )(?<!maker )(?<!producer )(?<!provider )(?<!team )(?<!bank )"
                    r"\b(?:[Cc]o-)?[Ll]ed\s+by\s+(?!(?:[\w-]+\s+){0,2}(?:entrepreneurs?|founders?|co-founders?|CEOs?|chief)\b)"
                    + _NAMES + _LIST_END),
         re.compile(r"(?i:\b(?:men[ée]e?s?|conduite?s?|pilot[ée]e?s?)\s+(?:conjointement\s+)?par)\s+" + _NAMES + _LIST_END),
         re.compile(_NAMES + r"\s+(?:led|co-led|spearheaded|anchored)\s+the\s+(?:round|raise|investment|funding|deal)\b")]
_PARTICIPANT = [
    re.compile(r"\b(?:with\s+)?(?:participation|participating)\s+(?:from|of|by)\s+" + _NAMES + _LIST_END),
    # "sits alongside X in the platform" places X; it does not invest with it.
    re.compile(r"(?<!sits )(?<!sit )(?<!operates )(?<!works )(?<!stands )(?<!listed )\balongside\s+(?:existing\s+|new\s+)?"
               r"(?:investors?\s+)?" + _NAMES + _LIST_END),
    re.compile(r"\b(?:also\s+)?(?:joined|backed)\s+by\s+(?:existing\s+|new\s+)?(?:investors?\s+)?" + _NAMES + _LIST_END),
    re.compile(r"\b(?:investors?|backers|VC\s+firms?)\s+(?:[\w-]+\s+){0,5}?(?:including|include|included|such\s+as|like)\s+"
               r"(?:(?:existing|new)\s+ones\s+(?:such\s+as|like)\s+)?" + _NAMES + _LIST_END),
    # "received financing from Ada VC", "investment from 500 Startups"
    re.compile(r"\b(?:financing|funding|investment|backing|capital\s+injection)\s+from\s+" + _NAMES + _LIST_END),
    # "Local and international investors participated in the round. They include A, B and C."
    re.compile(r"\b(?:They|These)\s+(?:include|included|are|were)\s+" + _NAMES + _LIST_END),
    # "Led by A, the funding round included B and C"
    re.compile(r"\b(?:round|financing|raise|investment)\s+(?:also\s+)?(?:included|includes|drew|attracted)\s+"
               r"(?:participation\s+from\s+|investors?\s+)?" + _NAMES + _LIST_END),
    re.compile(r"(?i:\b(?:avec\s+la\s+participation\s+d[e'’]\s*|auprès\s+d(?:e|u|es)\s+|aux\s+côtés\s+d(?:e|u|es)\s+|"
               r"réunit\s+(?:également\s+)?|soutenue?s?\s+par\s+))" + _NAMES + _LIST_END),
    re.compile(_NAMES + r"\s+(?:also\s+)?(?:participated|joined\s+the\s+round|took\s+part)\b"),
    re.compile(r"\b(?:raised|raises|raising|secured|secures|closed|closes|bagged|lands|landed)\s+(?:a\s+|an\s+)?"
               r"(?:\S+\s+){0,6}?(?:US\$|\$|€|£|₦|N|R|KSh|USD)\s?[\d.,]+\s*(?:million|billion|m|bn|k)?\s+"
               r"(?:\S+\s+){0,4}?from\s+(?:investors?\s+(?:including|such\s+as)\s+)?" + _NAMES + _LIST_END),
]
_ROUND_WORDS = re.compile(r"(?i)\b(round|raise[ds]?|raising|funding|investment|financing|seed|series|backers?|"
                          r"investors?|capital|secured|closes?|closed|tour\s+de\s+table|lev[ée]e?|lève|financement|"
                          r"investissement|investisseurs)\b")
# A headline that names the investor: "MAX Secures Nithio Funding".
_HEADLINE_INVESTOR = re.compile(r"\b(?:[Ss]ecures?|[Gg]ets|[Ll]ands|[Rr]eceives?|[Ww]ins|[Bb]ags)\s+"
                                r"(?P<names>[A-Z][\w&.'’-]*(?:\s+[A-Z][\w&.'’-]*){0,3})\s+(?:[Ff]unding|[Ii]nvestment|[Bb]acking)\b")
_OTHER_ROUND = re.compile(r"(?i)\b(previously|previous|earlier|prior|past|last\s+year|last\s+round|had\s+raised|"
                          r"has\s+raised\s+a\s+total|to\s+date|in\s+total|since\s+(?:its\s+)?(?:launch|founding|inception)|"
                          r"portfolio\s+includes?|follows?\s+an?\b|following\s+an?\b|comes?\s+(?:\S+\s+){0,4}after|"
                          r"after\s+(?:raising|securing|closing)|in\s+which|its\s+seed\s+round|first\s+round)\b")
_STAGE = re.compile(r"(?i)\b(pre-seed|seed|pre-series\s+[a-f]|series\s+[a-f]|bridge|growth|extension)(?:\s+(?:round|funding|extension))?\b")
_NOT_A_NAME = {"however", "also", "meanwhile", "additionally", "moreover", "this", "these", "it", "they", "we",
               "the", "a", "an", "its", "their", "series", "seed", "round", "funding", "investors", "investor", "existing",
               "new", "other", "others", "several", "various", "local", "global", "international", "angel", "angels",
               "ceo", "founder", "founders", "co-founder", "management", "the company", "the startup", "both"}
MAX_NAMES_PER_SENTENCE = 10
# Raised when extraction improves, so rounds left without investors, or with only one or two, are read again.
EXTRACTOR_VERSION = 6
# A round that names fewer investors than this is read further: one article often names only the lead,
# and another report of the same round names the rest of the syndicate. Reading stops once a round has this many.
THIN_ROUND_INVESTORS = 5
MAX_LEADS = 3
# Lowercase role words, or a capitalised title after another word ("Mono CEOs X"); a capitalised first word is
# part of a name ("Founders Factory Africa").
_PERSON_OR_ROLE = re.compile(
    r"^(?:.*?\b(?:angel\s+investors?|investors?|backers?|actors?|actress(?:es)?|musicians?|footballers?|founders?|"
    r"co-founders?|chief\s+executives?|executives?|entrepreneurs?|including|such\s+as|like|firms?|funds?|managers?|"
    r"investment\s+arm|vehicle)|\S+.*?\b(?:CEOs?|CTOs?|"
    r"COOs?|CFOs?|Founders?|Co-founders?))\s+(?=[A-Z0-9])")
_ORG_WORD = re.compile(r"(?i)\b(?:bank|fund|capital|ventures?|partners|group|holdings?|investments?|corporation|"
                       r"company|foundation|trust|authority|agency|council|ministry|institute|association)\b")
_GENERIC_PLURAL = re.compile(r"(?i)\b(?:institutions|investors|backers|lenders|shareholders)$")
# Words that describe a group of investors rather than name a firm ("Other Investors", "Development Finance Institutions").
_GENERIC_WORDS = {"angel", "existing", "new", "other", "others", "several", "various", "local", "global", "international",
                  "institutional", "private", "strategic", "individual", "early", "development", "finance", "financial",
                  "impact", "venture", "regional", "african", "pan-african", "foreign", "domestic", "major", "key",
                  "leading", "current", "prior", "both", "all", "some", "many", "its", "their", "our", "and", "of", "the"}


def _generic_plural(part: str) -> bool:
    """A group description ("other investors", "Development Finance Institutions"), not a firm whose name ends in a
    plural word ("QED Investors"): a firm has a capitalised word before it that is not itself a group word."""
    m = _GENERIC_PLURAL.search(part)
    if not m:
        return False
    if not part[m.start():m.start() + 1].isupper():     # "Silicon Valley investors": lower case is a description
        return True
    brand = [w for w in part[:m.start()].split() if w.lower() not in _GENERIC_WORDS and (w[:1].isupper() or w[:1].isdigit())]
    return not brand
# Names with "and" inside them, which the list splitter would otherwise cut in two.
_AND_NAMES = ("Plug and Play", "Bill and Melinda Gates", "Johnson and Johnson", "Procter and Gamble", "Marks and Spencer")
_ROLE_ONLY = re.compile(r"(?i)\b(?:CEO|CTO|COO|CFO|founder|co-founder|chairman|chairperson|director|partner)s?$")


def resolve_google_news(url: str, client: httpx.Client) -> Optional[str]:
    """The publisher URL behind a news.google.com article link, or None."""
    host = (urllib.parse.urlparse(url).hostname or "").lower()
    if host != "news.google.com":
        return url
    gid = urllib.parse.urlparse(url).path.rstrip("/").rsplit("/", 1)[-1]
    try:
        page = client.get(f"https://news.google.com/rss/articles/{gid}", headers=_BROWSER)
        sig = re.search(r'data-n-a-sg="([^"]+)"', page.text)
        ts = re.search(r'data-n-a-ts="([^"]+)"', page.text)
        if not (sig and ts):
            return None
        inner = ["garturlreq", [["X", "X", ["X", "X"], None, None, 1, 1, "US:en", None, 1, None, None, None, None, None,
                                 0, 1], "X", "X", 1, [1, 1, 1], 1, 1, None, 0, 0, None, 0],
                 gid, int(ts.group(1)), sig.group(1)]
        r = client.post("https://news.google.com/_/DotsSplashUi/data/batchexecute",
                        data={"f.req": json.dumps([[["Fbv4je", json.dumps(inner), None, "generic"]]])},
                        headers={**_BROWSER, "Content-Type": "application/x-www-form-urlencoded;charset=UTF-8"})
        data = json.loads(r.text.split("\n\n", 1)[-1])
        resolved = json.loads(data[0][2])[1]
        return resolved if isinstance(resolved, str) and resolved.startswith("https://") else None
    except Exception as e:                                  # layout changed, throttled: no article this time
        log.info("could not resolve %s: %s", url[:80], e)
        return None


def _sentences(text: str) -> list[str]:
    return [s.strip() for s in re.split(r"(?<=[.!?])\s+(?=[A-Z\"“])|\n+", text or "") if 20 <= len(s.strip()) <= 600]


def _names(fragment: str, target: str) -> list[str]:
    target_key = inv.normalise_name(target or "")
    out = []
    for name in _AND_NAMES:
        fragment = fragment.replace(name, name.replace(" and ", " \x00 "))
    for part in re.split(r",\s*(?:and\s+|et\s+)?|\s+and\s+|\s+et\s+|\s+as\s+well\s+as\s+|\s+ainsi\s+que\s+", fragment):
        part = part.replace(" \x00 ", " and ")
        part = re.sub(r"^(?:the\s+|la\s+|le\s+|les\s+|l['’]|du\s+|des\s+|de\s+la\s+)?(?:existing\s+|new\s+|returning\s+)?(?:investors?\s+|backers?\s+)?", "", part.strip(), flags=re.I)
        # Descriptions before a name: "Angel investors X", "Hollywood actor X", "Silicon Valley investors including X",
        # "Mono CEOs X", "California-based X".
        part = _PERSON_OR_ROLE.sub("", part)
        part = re.sub(r"^(?:[A-Z][\w.]*\s+)?[\w.]+-(?:based|listed|headquartered|focused)\s+", "", part)
        part = re.sub(r"\s*\([^)]*\)$", "", part).strip(" '\"’”")
        # "Jeff Bezos' Bezos Expeditions" is the fund; "Ken Njoroge of PANI" is the person, not the company he runs.
        owned = re.match(r"^([A-Z][\w.-]*(?:\s+[A-Z][\w.-]*){0,2})(?:'s|’s|'|’)\s+(?=[A-Z])(.*)$", part)
        if owned:
            owner, held = owned.groups()
            # A firm's own fund is credited to the firm ("Development Partners International's ADP III fund").
            if re.search(r"\s(?:fund|vehicle|arm)$", held) or _ORG_WORD.search(owner) or inv.registry_entry(owner):
                part = owner
            elif held.split()[0] in ("Africa", "African", "Global", "Impact", "Venture", "Ventures", "Investment"):
                part = f"{owner}'s {held}"              # "Google's Africa Investment Fund" names Google's fund
            else:
                part = held                             # "Jeff Bezos' Bezos Expeditions"
        person_of = re.match(r"^([A-Z][a-z]+\s+[A-Z][a-z]+)\s+of\s+[A-Z]", part)
        if person_of and not _ORG_WORD.search(person_of.group(1)):
            part = person_of.group(1)
        if not part or not (part[0].isupper() or part[0].isdigit()) or len(part.split()) > 6 or part.lower() in _NOT_A_NAME:
            continue
        if _ROLE_ONLY.search(part) or _generic_plural(part) or re.fullmatch(r"[\d.,]+", part):
            continue                                    # "Cowrywise CTO", "Development Finance Institutions", "000"
        # A name has at most one lowercase connector word ("Bank of Industry"); more is a clause
        # ("Kasapreko's impressive financial performance").
        if sum(1 for w in part.split() if w[:1].islower() and w not in ("of", "and", "for", "de", "du", "la", "el", "&")) > 0:
            continue
        for name in inv.split_names(part):
            if name and inv.normalise_name(name) != target_key and name not in out:
                out.append(name)
    return out


def extract(text: str, target: str, deal_year: Optional[int] = None, strict: bool = False) -> dict:
    """{"lead": [...], "participants": [...], "round": str|None, "evidence": [{"name", "role", "sentence"}]}.

    Strict reading (for reports found by search, which may cover several companies) takes a sentence about
    "the round" only when it or one of the two sentences before it names the company."""
    lead: list[str] = []
    participants: list[str] = []
    evidence: list[dict] = []
    stage = None
    target_key = inv.normalise_name(target or "")
    text = re.sub(r"(\w)\[(\w)\]", r"\1\2", text or "")    # "Factor[e] Ventures": a bracket would end the list
    recent: list[bool] = []
    previous = ""
    for sentence in _sentences(text):
        if re.match(r"(?:They|These)\s+(?:include|included|are|were)\b", sentence) and re.search(r"(?i)\binvestors?\b", previous):
            sentence = f"{previous} {sentence}"             # "...investors participated in the round. They include A, B."
        previous = sentence
        named_here = bool(target_key) and target_key.split()[0] in inv.normalise_name(sentence)
        named_before = any(recent[-2:])
        recent.append(named_here)
        if not _ROUND_WORDS.search(sentence) or _OTHER_ROUND.search(sentence):
            continue
        years = {int(y) for y in re.findall(r"\b(20\d{2})\b", sentence)}
        if deal_year and years and deal_year not in years:
            continue                                    # a sentence about another year's round
        mentions_target = named_here
        if strict and not (named_here or named_before):
            continue
        if not mentions_target and not re.search(
                r"(?i)\b(?:the|this|its)\s+(?:\S+\s+){0,3}?(?:round|raise|funding|investment|deal|company|startup|"
                r"series\s+[a-f]|seed|pre-seed|financing)\b|\b(?:le|la|ce|cette|du|au|un|une)\s+(?:\S+\s+){0,2}?(?:tour\s+de\s+table|"
                r"lev[ée]e|financement)\b|^(?:Led|Co-led|Men[ée]e?)\s+(?:by|par)\b", sentence):
            continue
        found: list[tuple[str, str]] = []
        for role, patterns in (("lead", _LEAD), ("participant", _PARTICIPANT)):
            for pattern in patterns:
                for m in pattern.finditer(sentence):
                    found += [(n, role) for n in _names(m.group("names"), target)]
        if not found or len({n for n, _ in found}) > MAX_NAMES_PER_SENTENCE:
            continue
        stage = stage or (m.group(1).lower() if (m := _STAGE.search(sentence)) else None)
        for name, role in found:
            if role == "lead" and name not in lead:
                lead.append(name)
            elif role == "participant" and name not in participants and name not in lead:
                participants.append(name)
            if not any(e["name"] == name for e in evidence):
                evidence.append({"name": name, "role": role, "sentence": sentence[:400]})
    if len(lead) > MAX_LEADS:                           # a list this long was misread as the lead; no lead is claimed
        participants, lead = lead + participants, []
        evidence = [{**e, "role": "participant"} for e in evidence]
    participants = [p for p in participants if p not in lead]
    return {"lead": lead, "participants": participants, "round": stage, "evidence": evidence}


MODEL_READ_CHARS = 7000
# A loan, grant or guarantee is not an equity investor: "a $380m loan from the EIB and a $90m grant from the European
# Commission" names lenders and funders, not investors in the round.
DEBT_SENTENCE = re.compile(r"(?i)\b(?:loans?|credit\s+(?:facility|line)|grants?|overdraft|lend(?:s|ing|ers?)|debt|"
                           r"bonds?|guarantees?|securiti[sz]ation|facilit(?:y|ies)|working\s+capital|financiers?|"
                           r"(?:financing|funding)\s+(?:was|is|will\s+be)\s+provided|providing\s+up\s+to)\b")
# An adviser is not an investor: "partnered with Epic Edges, an international advisory firm", "du cabinet Chazai Wamba".
ADVISER_NEAR = re.compile(r"(?i)\b(?:advis(?:ory|er|or|ors|ers)|law\s+firm|cabinet|counsel|consultancy)\b")
_MODEL_SYSTEM = (
    "You read one news article about a company's funding round and list the investors that took part in THAT round "
    "(the round the headline reports). For each investor give its name, its role (\"lead\" or \"participant\") and "
    "the exact sentence from the article that names it, copied word for word. Do not list investors of earlier or "
    "later rounds, investors only described as previous backers, people who are not firms or funds, or lenders of "
    "debt unless the article calls them investors in this round, lenders of a facility, advisers and law firms, funders of a fund's first close (limited partners), and companies that only supply or partner with the company. If the article names no investor in this round, "
    "reply []. Reply with a JSON array of {\"name\", \"role\", \"sentence\"} objects and nothing else.")


def _default_model_call(system: str, user: str) -> str:
    from src.agents.signal_agent import _call_llm, _get_llm_client
    client, provider = _get_llm_client()
    return _call_llm(client, provider, system, user, max_tokens=1500)


def read_with_model(text: str, target: str, deal_year: Optional[int] = None, headline: str = "",
                    strict: bool = False, call=None) -> dict:
    """Investors read from an article by a language model, in the same shape as extract(). The model is a reader
    only: an investor is kept only when the sentence it quotes is a real sentence of the article, names the
    investor, is about a round (not an earlier one), and, for a report found by search, names the company. Every
    kept investor carries that sentence and method "model", so each attribution can be checked against the page."""
    empty: dict = {"lead": [], "participants": [], "round": None, "evidence": []}
    body = re.sub(r"\s+", " ", text or "").strip()[:MODEL_READ_CHARS]
    if not body or not target:
        return empty
    try:
        reply = (call or _default_model_call)(_MODEL_SYSTEM, f"Company: {target}\nHeadline: {headline}\n\nArticle:\n{body}")
        start, end = reply.find("["), reply.rfind("]")
        items = json.loads(reply[start:end + 1]) if start >= 0 and end > start else None
    except Exception as e:                              # no key, provider down, unreadable reply
        log.info("model reading unavailable: %r", e)
        return empty
    if not isinstance(items, list):
        return empty
    sentences = _sentences(body)
    first_word = (inv.normalise_name(target).split() or [""])[0]
    lead: list[str] = []
    participants: list[str] = []
    evidence: list[dict] = []
    for item in items[:20]:
        if not isinstance(item, dict) or not isinstance(item.get("name"), str) or not isinstance(item.get("sentence"), str):
            continue
        quoted = re.sub(r"\s+", " ", item["sentence"]).strip()
        host = next((x for x in sentences if quoted and quoted in x), None)
        if host is None or item["name"].strip().lower() not in host.lower():
            continue                                    # not a sentence of the article, or it does not name the investor
        if not _ROUND_WORDS.search(host) or _OTHER_ROUND.search(host):
            continue
        if DEBT_SENTENCE.search(host) and not re.search(r"(?i)\bequity\b", host):
            continue                                    # a lender or grant-maker, not an investor in the round
        years = {int(y) for y in re.findall(r"\b(20\d{2})\b", host)}
        if deal_year and years and deal_year not in years:
            continue
        if strict and first_word and first_word not in inv.normalise_name(host):
            continue                                    # a report found by search may be about another company
        role = "lead" if str(item.get("role")).lower() == "lead" else "participant"
        name = item["name"].strip(" ,.;:")
        # One name per item, as the model gives it: splitting on "and" cuts "European Bank for Reconstruction and
        # Development" in two. A name the sentence continues ("Nyle Investment" in "Nyle Investment Group") is cut short.
        if not name or len(name.split()) > 7 or not name[0].isupper() or name == target:
            continue
        at = host.lower().find(name.lower())
        if re.match(r"\s+[A-Z]", host[at + len(name):]):
            continue
        if ADVISER_NEAR.search(host[max(0, at - 20):at]) or ADVISER_NEAR.search(host[at + len(name):at + len(name) + 35]):
            continue
        if name in lead or name in participants:
            continue
        (lead if role == "lead" else participants).append(name)
        evidence.append({"name": name, "role": role, "sentence": host[:400], "method": "model"})
    if len(lead) > MAX_LEADS:
        participants, lead = lead + participants, []
        evidence = [{**e, "role": "participant"} for e in evidence]
    return {"lead": lead, "participants": participants, "round": None, "evidence": evidence}


_ARTICLE_CLIENT: Optional[httpx.Client] = None


# Publishers whose round reports are usually readable and name the investors; tried first.
_READABLE_PUBLISHERS = ("techcabal.com", "techcrunch.com", "disrupt-africa.com", "weetracker.com", "techpoint.africa",
                        "techmoran.com", "condia.com", "launchbaseafrica.com", "wamda.com", "businessday.ng",
                        "techeconomy.ng", "itnewsafrica.com", "ventureburn.com", "africabusinesscommunities.com",
                        "thebigdeal.substack.com", "techafricanews.com", "benjamindada.com", "innovation-village.com")
# A digest headline covers several companies ("Kuda's Series B, Catalyst Fund's programme, MTN's new execs").
_ROUNDUP = re.compile(r"(?i)\b(?:round-?up|weekly|this\s+week|week\s+in|newsletter|digest|funding\s+tracker|"
                      r"startups?\s+that\s+raised)\b|,[^,]+,[^,]+")
COVERAGE_WINDOW_DAYS = 45
MAX_COVERAGE = 4


def other_coverage(deal: dict, client: httpx.Client, tried: set[str]) -> list[dict]:
    """Other reports of the same round: a news search for the company's name with funding words, kept only when
    the headline names the company and a round, and it was published within six weeks of the deal."""
    from datetime import timedelta
    from email.utils import parsedate_to_datetime
    from xml.etree import ElementTree
    target = (deal.get("target") or "").strip()
    if len(target) < 3 or not deal.get("announced") or re.match(r"(?i)(?:undisclosed|unnamed)\b", target):
        return []                                   # an unnamed company cannot be searched for
    day = date.fromisoformat(deal["announced"][:10])
    window = timedelta(days=COVERAGE_WINDOW_DAYS)
    query = (f'"{target}" (raises OR raised OR funding OR round OR investment OR secures) '
             f"after:{(day - window).isoformat()} before:{(day + window).isoformat()}")
    try:
        resp = client.get("https://news.google.com/rss/search?q=" + urllib.parse.quote(query) +
                          "&hl=en-US&gl=US&ceid=US:en", headers=_BROWSER, timeout=10)
        resp.raise_for_status()
        root = ElementTree.fromstring(resp.content)
    except Exception as e:                              # noqa: BLE001 - the search is a best effort
        log.info("coverage search failed for %s: %s", target, e)
        return []
    name = re.compile(r"(?i)(?<![\w])" + re.escape(target) + r"(?![\w])")
    found = []
    for item in root.iter("item"):
        title = (item.findtext("title") or "").strip()
        link = (item.findtext("link") or "").strip()
        source = item.find("source")
        publisher = (source.get("url") if source is not None else "") or ""
        if not link or link in tried or not name.search(title) or not _ROUND_WORDS.search(title) or _ROUNDUP.search(title):
            continue
        try:
            published = parsedate_to_datetime(item.findtext("pubDate") or "").date()
        except (TypeError, ValueError):
            continue
        if abs((published - day).days) > COVERAGE_WINDOW_DAYS:
            continue
        host = urllib.parse.urlparse(publisher).hostname or ""
        rank = 0 if any(host.endswith(p) for p in _READABLE_PUBLISHERS) else 1
        found.append((rank, abs((published - day).days), {"url": link, "title": title, "publisher": host}))
    found.sort(key=lambda r: (r[0], r[1]))
    hosts, out = set(), []
    for _, _, item in found:                            # one report per publisher
        if item["publisher"] not in hosts:
            hosts.add(item["publisher"])
            out.append(item)
    return out[:MAX_COVERAGE]


def _article_client() -> httpx.Client:
    """The research fetcher's safety checks apply; this client adds a browser identity and a longer wait,
    since many publishers refuse or time out on a bot agent with a 4-second limit."""
    global _ARTICLE_CLIENT
    if _ARTICLE_CLIENT is None:
        _ARTICLE_CLIENT = httpx.Client(timeout=12, follow_redirects=False, headers=_BROWSER)
    return _ARTICLE_CLIENT


def enrich(deal: dict, client: httpx.Client, fetch=None, search=None, read=None) -> tuple[dict, str]:
    """The deal with investors read from its articles, and a status. The deal's own sources (up to two) are read
    first; when none is readable or names an investor, other reports of the same round are read. `read`, when given
    (text, target, year, headline, strict), reads an article the pattern extractor found no investor in."""
    from src.engines.research import _fetch_article_content
    if fetch is None:
        def fetch(item: dict) -> dict:                  # noqa: E306
            return _fetch_article_content(item, client=_article_client())
    if search is None:
        search = other_coverage
    year = int(deal["announced"][:4]) if deal.get("announced") else None
    status = "no_article"
    headline = deal.get("headline") or ""
    from_headline = extract(headline, deal.get("target") or "", year)
    named = [_names(m.group("names"), deal.get("target") or "") for m in _HEADLINE_INVESTOR.finditer(headline)]
    from_headline["participants"] += [n for ns in named for n in ns if n not in from_headline["participants"]]
    from_headline["evidence"] += [{"name": n, "role": "participant", "sentence": headline[:400]} for ns in named for n in ns]
    own = [{"url": s.get("url") or "", "title": s.get("title")} for s in (deal.get("sources") or [])[:2]]
    tried = {s["url"] for s in own}
    queue, searched = list(own), False
    acc: dict = {"lead": [], "names": [], "evidence": list(deal.get("investor_evidence") or []), "round": None,
                 "articles": 0, "other": False, "model": False}   # earlier evidence is kept; a re-read adds to it

    def enough() -> bool:
        """The round names a full syndicate, so no further report needs reading."""
        named = inv.parties({"deal_type": "equity_funding", "investors": (deal.get("investors") or []) + acc["names"]})
        return len(named) >= THIN_ROUND_INVESTORS

    def finish() -> tuple[dict, str]:
        out = dict(deal)
        names = [n for n in acc["names"] if not any(o != n and o.startswith(n + " ") for o in acc["names"])]   # "A15" in "A15 Ventures"
        out["investors"] = list(dict.fromkeys((deal.get("investors") or []) + names))[:12]
        out["lead_investors"] = acc["lead"] or from_headline["lead"] or (deal.get("lead_investors") or [])
        out["investor_evidence"] = list(acc["evidence"])
        if not acc["lead"] and from_headline["lead"]:
            out["investors"] = list(dict.fromkeys(from_headline["lead"] + out["investors"]))[:12]
            out["investor_evidence"] += from_headline["evidence"]
        if acc["round"] and not deal.get("round"):
            out["round"] = acc["round"]
        checked = {"on": date.today().isoformat(), "v": EXTRACTOR_VERSION, "status": "investors_found"}
        if acc["other"]:
            checked["via"] = "other_coverage"
        if acc["articles"] > 1:
            checked["articles"] = acc["articles"]
        if acc["model"]:
            checked["model_read"] = True
        out["parties_checked"] = checked
        return out, "investors_found"

    while queue or not searched:
        if not queue:
            searched = True
            queue = search(deal, client, tried)
            tried |= {s["url"] for s in queue}
            continue
        source = queue.pop(0)
        url = resolve_google_news(source["url"], client)
        if not url:
            continue
        page = fetch({"url": url, "title": source.get("title")})
        if page.get("content_status") != "article_text_retrieved":
            status = "article_unreadable" if status != "no_investors_named" else status
            continue
        found = extract(page.get("content_text") or "", deal.get("target") or "", year, strict=searched)
        if read is not None and not (found["lead"] or found["participants"]):
            found = read(page.get("content_text") or "", deal.get("target") or "", year, headline, searched)
            acc["model"] = acc["model"] or bool(found["lead"] or found["participants"])
        if not (found["lead"] or found["participants"]):
            status = "no_investors_named"
            continue
        # Each report adds to what earlier ones named; every name keeps the sentence and link it came from.
        acc["articles"] += 1
        acc["other"] = acc["other"] or searched
        acc["lead"] = acc["lead"] or found["lead"]
        acc["names"] = list(dict.fromkeys(acc["names"] + found["lead"] + found["participants"]))
        seen = {(e["name"], e.get("role")) for e in acc["evidence"]}
        acc["evidence"] += [{**e, "url": page.get("content_url") or url} for e in found["evidence"]
                            if (e["name"], e.get("role")) not in seen]
        acc["round"] = acc["round"] or found["round"]
        if enough():
            return finish()
    if acc["articles"]:                                 # every readable report is read; the round stays as thin as they leave it
        return finish()
    if from_headline["lead"] or from_headline["participants"]:     # the headline names them; no article added any
        out = dict(deal)
        names = from_headline["lead"] + from_headline["participants"]
        out["investors"] = list(dict.fromkeys((deal.get("investors") or []) + names))[:12]
        out["lead_investors"] = from_headline["lead"]
        out["investor_evidence"] = from_headline["evidence"]
        out["parties_checked"] = {"on": date.today().isoformat(), "v": EXTRACTOR_VERSION, "status": "investors_found", "via": "headline"}
        return out, "investors_found"
    return {**deal, "parties_checked": {"on": date.today().isoformat(), "v": EXTRACTOR_VERSION, "status": status, "searched": True}}, status
