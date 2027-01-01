"""
African deals database: private and public transactions extracted from news.

Each headline (with its snippet) that reports a transaction becomes a structured
deal: type, parties, amount (original currency and US dollars), stake, implied
valuation, round, stage, sector and country. Extraction is rule-based, so the
same headline always gives the same record and every field can be traced to the
words it came from. Reports of the same deal from several publishers merge into
one record that lists every source.

Coverage is what public reporting covers: undisclosed private deals that no one
reports cannot appear, and amounts are as reported.
"""
from __future__ import annotations

import hashlib
import json
import re
import statistics
import unicodedata
from datetime import date
from functools import lru_cache
from pathlib import Path
from typing import Callable, Iterable, Optional

from src.data import elections_ng_2027 as ng_elections
from src.data.africa_countries import COUNTRIES, countries_in_text, get as get_country
from src.utils.paths import DATA_DIR
from src.utils.storage import load_json, save_json

DEALS_PATH = DATA_DIR / "deals.json"

DEAL_TYPES = ("acquisition", "merger", "equity_funding", "debt_financing", "fund_raise",
              "exit", "ipo", "joint_venture")

# ── Amounts ───────────────────────────────────────────────────────────────────

_CURRENCY_SYMBOLS = {
    "us$": "USD", "usd": "USD", "$": "USD",
    "ca$": "CAD", "c$": "CAD", "cad": "CAD", "canadian dollar": "CAD", "canadian dollars": "CAD",
    "au$": "AUD", "a$": "AUD", "aud": "AUD", "australian dollar": "AUD", "australian dollars": "AUD",
    "nz$": "NZD", "new zealand dollar": "NZD", "new zealand dollars": "NZD", "hk$": "HKD", "hong kong dollar": "HKD",
    "hong kong dollars": "HKD", "s$": "SGD", "singapore dollar": "SGD", "singapore dollars": "SGD", "€": "EUR", "eur": "EUR", "£": "GBP", "gbp": "GBP",
    "₦": "NGN", "n": "NGN", "ngn": "NGN", "naira": "NGN",
    "ksh": "KES", "kshs": "KES", "kes": "KES", "sh": "KES",
    "r": "ZAR", "zar": "ZAR", "rand": "ZAR",
    "ghs": "GHS", "gh₵": "GHS", "ghc": "GHS", "ghȼ": "GHS", "cedis": "GHS",
    "egp": "EGP", "le": "EGP", "e£": "EGP", "egyptian pounds": "EGP",
    "mad": "MAD", "dh": "MAD", "dhs": "MAD", "dirhams": "MAD",
    "cfa": "XOF", "fcfa": "XOF", "xof": "XOF", "xaf": "XAF",
    "tzs": "TZS", "ugx": "UGX", "rwf": "RWF", "etb": "ETB", "birr": "ETB",
    "zmw": "ZMW", "kwacha": "ZMW", "bwp": "BWP", "pula": "BWP", "mur": "MUR",
    "aoa": "AOA", "kz": "AOA", "kwanza": "AOA", "mzn": "MZN", "mt": "MZN", "meticais": "MZN",
    "tnd": "TND", "dzd": "DZD", "nad": "NAD", "n$": "NAD",
}
_MULTIPLIERS = {
    "k": 1e3, "thousand": 1e3,
    "m": 1e6, "mn": 1e6, "mln": 1e6, "million": 1e6, "millions": 1e6, "milhões": 1e6, "milhoes": 1e6,
    "bn": 1e9, "bln": 1e9, "b": 1e9, "billion": 1e9, "billions": 1e9, "milliard": 1e9, "milliards": 1e9,
    "mil milhões": 1e9, "trillion": 1e12, "tn": 1e12,
}
_PREFIX_CUR = r"(?P<pc>US\$|CA\$|C\$|AU\$|A\$|NZ\$|HK\$|S\$|CAD|AUD|USD|\$|€|EUR|£|GBP|₦|N\$|N(?=\d)|NGN|KSh?s?|KES|R(?=\s?\d)|ZAR|GH₵|GHS|GHC|EGP|E£|LE|MAD|CFA|FCFA|XOF|XAF|TZS|UGX|RWF|ETB|ZMW|BWP|MUR|AOA|Kz|MZN|TND|DZD|NAD)"
_NUMBER = r"(?P<num>\d{1,3}(?:[,\s]\d{3})+(?:\.\d+)?|\d+(?:[.,]\d+)?)"
_MULT = r"(?P<mult>trillion|billions?|millions?|milliards?|mil\s+milhões|milhões|milhoes|thousand|bn|bln|mln|mn|tn|[mbk])\b"
_SUFFIX_CUR = r"(?P<sc>(?:canadian|australian|new\s+zealand|hong\s+kong|singapore)\s+dollars?|CAD|AUD|naira|rand|cedis|dirhams|egyptian\s+pounds|birr|kwacha|pula|kwanza|meticais|FCFA|CFA|USD|EUR|dollars?|euros?|\$)"
_AMOUNT_PREFIXED = re.compile(rf"(?<![\w.]){_PREFIX_CUR}\s?{_NUMBER}[\s-]?(?:{_MULT})?", re.IGNORECASE)
_AMOUNT_SUFFIXED = re.compile(rf"{_NUMBER}\s?{_MULT}\s*(?:de\s+|d['’]\s*)?{_SUFFIX_CUR}", re.IGNORECASE)


def _to_float(num: str) -> Optional[float]:
    n = num.replace(" ", "")
    if re.fullmatch(r"\d{1,3}(,\d{3})+(\.\d+)?", n):
        n = n.replace(",", "")
    elif "," in n and "." not in n:
        n = n.replace(",", ".")       # European decimal comma: "1,5 milliard"
    try:
        return float(n)
    except ValueError:
        return None


_FRENCH_CONTEXT = re.compile(r"(?i)\b(milliards?|millions?\s+de|milliards?\s+de)\b|FCFA|CFA|\bd['’]euros\b|\bde\s+dollars\b")


_INSTRUMENT_AFTER = re.compile(r"(?i)^\W{0,3}(?:\S+\s+){0,2}?(loan|facility|financing|funding|round|investment|equity|"
                               r"stake|deal|bond|notes|raise|seed|series|debt|credit|acquisition|buyout|fund|prêt|financement)\b")
# "Tingo moves to raise $500 million, market cap soars above $7.6 billion": a valuation is not the amount raised.
_VALUATION_BEFORE = re.compile(r"(?i)\b(?:market\s+(?:cap|capitali[sz]ation)|valuation|valued\s+at|worth)\b[^.$]{0,30}$")
_PLEDGE_BEFORE = re.compile(r"(?i)\b(promet|promises?|pledges?|vows?|plans?\s+to\s+invest|to\s+invest|commits?\s+to\s+invest)"
                            r"\s+(?:\S+\s+){0,2}$")
# "After channelling $397 million to 40,000 businesses, Yoco secures $100 million": money already lent or paid out
# by the company, or a figure in a leading "After ..." clause, describes its history, not the deal.
_DEPLOYED_BEFORE = re.compile(r"(?i)\b(?:channel+(?:ing|ed)|disburs(?:ing|ed)|lent|lending|deploy(?:ing|ed)|"
                              r"pa(?:id|ying)\s+out|process(?:ing|ed)|transact(?:ing|ed))\s+(?:\S+\s+){0,2}$")
_LEADING_CLAUSE = re.compile(r"(?i)^\s*(?:after|having|since|with\s+over|with\s+more\s+than)\b[^,]{0,120},")
# "$7 billion fertiliser expansion": the cost of a project, not the deal.
_PROJECT_AFTER = re.compile(r"(?i)^\W{0,3}(?:\S+\s+){0,2}?(expansion|project|programme|plan|refinery|port|airport|plant|"
                            r"factory|complex|corridor|pipeline|railway)\b")
# "Africa's $1.7 trillion trade market", "$55 billion financing gap": a market size or a need, never a deal.
_MARKET_AFTER = re.compile(r"(?i)^(?![,;])\W{0,3}(?:\S+\s+){0,2}?(market|economy|industry|sector|opportunity|gap|deficit|"
                           r"shortfall|needs?)\b")
# Larger than any transaction in the region; a figure above it is a misread market size or programme.
_MAX_DEAL_USD = 20e9


_CUMULATIVE_BEFORE = re.compile(r"(?i)\b(?:closing|closes|closed|completing|completes|bringing(?:\s+(?:its|the))?(?:\s+total)?(?:\s+to)?|"
                                r"taking(?:\s+(?:its|the))?(?:\s+total)?(?:\s+to)?|total(?:l?ing)?(?:\s+to)?)\s+(?:its|the|a|an|total)?\s*(?:total\s+)?[^\w$€£]*$")


_RUNNING_TOTAL = re.compile(r"(?i)\b(?:boosts?|tops?\s+up|increases?|raises?|lifts?|ups)\s+(?:\S+\s+){1,5}?"
                            r"(?:funding|capital(?:\s+base)?|investment|commitment)\s+to\b")


# Botswana press writes pula as "P2bn" or "P2 billion". A bare "P" before a digit is read as pula only when the text
# itself is about Botswana, so "P2P" or a product code elsewhere is never taken for money.
_BOTSWANA_TEXT = re.compile(r"(?i)\b(?:botswana|gaborone|pula|BSE)\b")
_BARE_PULA = re.compile(r"(?<![\w$.])P(?=\d)")


def _pula_prefix(text: str) -> str:
    """Write a bare "P" amount as "BWP" when the text is about Botswana; any other text is returned unchanged."""
    if text and _BOTSWANA_TEXT.search(text):
        return _BARE_PULA.sub("BWP", text)
    return text


def deal_amount(text: str) -> Optional[tuple[float, str]]:
    """The transaction's amount when a headline has several: the one tied to an instrument word
    ("with $600m loan"), never a pledge or a project's total cost."""
    text = _pula_prefix(text)
    found = []
    for m in sorted([*_AMOUNT_PREFIXED.finditer(text), *_AMOUNT_SUFFIXED.finditer(text)], key=lambda m: m.start()):
        parsed = parse_amounts(text[m.start(): m.end() + 12])
        if not parsed:
            continue
        found.append((m, parsed[0]))
    if not found:
        return None
    lead = _LEADING_CLAUSE.match(text)
    if len(found) > 1:
        rest = [(m, a) for m, a in found if not _DEPLOYED_BEFORE.search(text[max(0, m.start() - 40): m.start()])
                and not (lead and m.start() < lead.end())]
        found = rest or found
    if len(found) > 1:       # "raises $18M, closing its $52 million seed round": the second figure is the running total
        fresh = [(m, a) for m, a in found if not _CUMULATIVE_BEFORE.search(text[max(0, m.start() - 40): m.start()])]
        found = fresh or found
    usable = [(m, a) for m, a in found if not _PLEDGE_BEFORE.search(text[max(0, m.start() - 40): m.start()])
              and not (len(found) > 1 and _VALUATION_BEFORE.search(text[max(0, m.start() - 45): m.start()]))
              and not _MARKET_AFTER.match(text[m.end():])
              and not (len(found) > 1 and _PROJECT_AFTER.match(text[m.end():]))]
    tied = [(m, a) for m, a in usable if _INSTRUMENT_AFTER.match(text[m.end():])]
    pick = (tied or usable or [None])[0]
    return pick[1] if pick else None


def currency_country(text: str) -> Optional[str]:
    """The one African country whose own currency an amount in the text is in ("GHS1.65bn": Ghana). None for the
    dollar, euro or pound, and for a currency that several countries share."""
    owners: dict[str, list[str]] = {}
    for c in COUNTRIES:
        owners.setdefault(c.currency, []).append(c.iso2)
    for _, cur in parse_amounts(text or ""):
        if cur not in ("USD", "EUR", "GBP") and len(owners.get(cur, [])) == 1:
            return owners[cur][0]
    return None


def parse_amounts(text: str) -> list[tuple[float, str]]:
    """Every money amount in the text as (value, ISO currency), in order."""
    out = []
    text = _pula_prefix(text)
    matches = sorted([*_AMOUNT_PREFIXED.finditer(text), *_AMOUNT_SUFFIXED.finditer(text)], key=lambda m: m.start())
    last_end = -1
    for m in matches:
        if m.start() < last_end:
            continue
        last_end = m.end()
        g = m.groupdict()
        raw_num = g["num"] or ""
        # "454,205 milliards de FCFA" is 454.205 billion: a comma before a French multiplier is a decimal mark.
        if "," in raw_num and "." not in raw_num and _FRENCH_CONTEXT.search(text[m.start(): m.end() + 12]):
            raw_num = raw_num.replace(" ", "").replace(",", ".")
        value = _to_float(raw_num)
        if value is None:
            continue
        mult = (g.get("mult") or "").lower()
        value *= _MULTIPLIERS.get(re.sub(r"\s+", " ", mult), 1)
        cur_raw = (g.get("pc") or g.get("sc") or "").lower()
        if cur_raw in ("dollar", "dollars"):
            cur = "USD"
        elif cur_raw in ("euro", "euros"):
            cur = "EUR"
        else:
            cur = _CURRENCY_SYMBOLS.get(re.sub(r"\s+", " ", cur_raw))
        if not cur:
            continue
        if cur == "USD":
            cur = _other_dollar(text, m.start(), m.end()) or cur
        # A bare number with no multiplier is a price or a count, not a deal size.
        if not mult and value < 100_000:
            continue
        out.append((value, cur))
    return out


# "$16.7 million CAD", "C$2m", "A$54m", "20 million Australian dollars": a dollar that is not the US dollar.
_OTHER_DOLLAR_AFTER = re.compile(r"(?i)^\s*(?:\(|\s)?(CAD|AUD|NZD|HKD|SGD|Canadian\s+dollars?|Australian\s+dollars?|"
                                 r"New\s+Zealand\s+dollars?|Hong\s+Kong\s+dollars?|Singapore\s+dollars?)\b")
_OTHER_DOLLAR_BEFORE = re.compile(r"(?:\b(?:CA?|C|A|AU|NZ|HK|S))$")
_OTHER_DOLLAR_CODES = {"cad": "CAD", "canadian": "CAD", "aud": "AUD", "australian": "AUD", "nzd": "NZD", "new": "NZD",
                       "hkd": "HKD", "hong": "HKD", "sgd": "SGD", "singapore": "SGD"}
_DOLLAR_PREFIX_CODES = {"C": "CAD", "CA": "CAD", "A": "AUD", "AU": "AUD", "NZ": "NZD", "HK": "HKD", "S": "SGD"}


def _other_dollar(text: str, start: int, end: int) -> Optional[str]:
    after = _OTHER_DOLLAR_AFTER.match(text[end:end + 30])
    if after:
        return _OTHER_DOLLAR_CODES[after.group(1).split()[0].lower()]
    if text[start:start + 1] == "$":
        before = _OTHER_DOLLAR_BEFORE.search(text[max(0, start - 3):start])
        if before:
            return _DOLLAR_PREFIX_CODES.get(before.group(0))
    return None


_CURRENCY_CODES = set(_CURRENCY_SYMBOLS.values()) | {"CFA", "FCFA"}

# Fallback USD rates (units per USD) when no live or annual rate is supplied.
_FALLBACK_PER_USD = {"USD": 1.0, "EUR": 0.92, "GBP": 0.78, "XOF": 600.0, "XAF": 600.0, "CAD": 1.36, "AUD": 1.52,
                     "NZD": 1.65, "HKD": 7.8, "SGD": 1.35}
# Annual average units per US dollar for the non-African dollars (central-bank averages, rounded).
_OTHER_DOLLAR_PER_USD = {
    "CAD": {2015: 1.28, 2016: 1.33, 2017: 1.30, 2018: 1.30, 2019: 1.33, 2020: 1.34, 2021: 1.25, 2022: 1.30,
            2023: 1.35, 2024: 1.37, 2025: 1.40, 2026: 1.38},
    "AUD": {2015: 1.33, 2016: 1.35, 2017: 1.30, 2018: 1.34, 2019: 1.44, 2020: 1.45, 2021: 1.33, 2022: 1.44,
            2023: 1.51, 2024: 1.52, 2025: 1.56, 2026: 1.53},
}


def to_usd(value: float, currency: str, year: Optional[int] = None,
           rates: Optional[Callable[[str, Optional[int]], Optional[float]]] = None) -> Optional[float]:
    """Convert at the deal year's average official rate (World Bank), else the given rate source."""
    if currency == "USD":
        return value
    per_usd = rates(currency, year) if rates else None
    if per_usd is None and currency in _OTHER_DOLLAR_PER_USD:
        table = _OTHER_DOLLAR_PER_USD[currency]
        per_usd = table.get(year) if year in table else table[max(table)] if year and year > max(table) else None
    if per_usd is None:
        per_usd = _annual_rate(currency, year)
    if per_usd is None:
        per_usd = _FALLBACK_PER_USD.get(currency)
    return round(value / per_usd, 0) if per_usd else None


def _annual_rate(currency: str, year: Optional[int]) -> Optional[float]:
    """LCU per USD for the year (or the latest year) from the committed World Bank snapshot."""
    from src.engines.country_risk import load_snapshot
    country = next((c for c in COUNTRIES if c.currency == currency), None)
    if country is None:
        return None
    series = (load_snapshot().get("series", {}).get("PA.NUS.FCRF") or {}).get(country.iso3) or {}
    if not series:
        return None
    key = str(year) if year and str(year) in series else max(series)
    return series[key]


# ── Parties ───────────────────────────────────────────────────────────────────

_TOKEN = (r"(?<![\w.$€£₦])(?!(?:R|N|Sh|KSh|Ksh|E|GH|US|K|CFA|FCFA|USD|EUR|NGN|KES|ZAR|EGP)[\d$£₵])(?!\d+(?:st|nd|rd|th)\b)"
          r"(?:[A-Z][\w&.'’+\-]*|\d+[A-Za-z][\w&.'’+\-]*)")
_CONNECTOR = r"(?:of|and|&|de|du|des|la|le|the|da|do|dos|pour|et)"
NAME = rf"{_TOKEN}(?:\s+(?:{_CONNECTOR}\s+)?{_TOKEN}|\s+(?:{_CONNECTOR}\s+)?[dl]['’]{_TOKEN}){{0,6}}"

_ROUND = re.compile(r"\b(pre[-\s]seed|seed|pre[-\s]series\s+[a-h]|series\s+[a-h]\d?|venture\s+debt|pre[-\s]ipo|"
                    r"(?:bridge|growth|extension)(?=\s+(?:round|funding|equity|capital|financing)))\b"
                    r"(?:\s+(?:round|funding|financing|extension))?", re.IGNORECASE)
_STAKE = re.compile(r"(\d{1,3}(?:[.,]\d+)?)\s?(?:%|per\s?cent|percent|pour\s?cent)\s+(?:equity\s+)?(?:stake|interest|shareholding|of|participation|da|du|de)",
                    re.IGNORECASE)
_MAJORITY = re.compile(r"\b(majority|controlling|minority)\s+(stake|interest|shareholding)\b", re.IGNORECASE)

# Leading words that describe rather than name a company.
_DESCRIPTOR_WORDS = {
    "the", "a", "an", "startup", "start-up", "fintech", "firm", "company", "group", "lender", "bank", "insurer",
    "telco", "operator", "giant", "conglomerate", "platform", "provider", "investor", "fund", "manager", "maker",
    "retailer", "miner", "producer", "developer", "app", "unicorn", "agritech", "healthtech", "edtech",
    "logistics", "e-commerce", "proptech", "insurtech", "cleantech", "energy", "solar", "mobility",
    "b2b", "b2c", "e-health", "health", "prop-tech", "ed-tech", "agri-tech", "software", "ai", "tech", "payments",
    "payment", "digital", "online", "electric", "ev", "lending", "credit", "telecoms", "infrastructure", "pharmaceutical",
    "healthcare", "mining", "oil", "gas", "food", "agribusiness", "retail", "real", "estate", "property",
    "insurance", "broker", "brokerage", "bottler", "brewer", "carrier", "airline", "distributor",
    "classifieds", "outlet",
}
_STOP_TAIL = re.compile(r"\s+(?:Ltd|Limited|Plc|PLC|Inc|SA|S\.A\.|Holdings?|Group)\.?$")
_GENERIC = {"africa", "african", "african startups", "startups", "firm", "abu dhabi firm", "consortium", "ipo", "listing",
            "sector", "industry", "economy",
            "government", "federal government", "fg", "house", "senate", "court", "parliament", "cabinet", "ministry",
            "police", "state", "shareholders", "residents", "students", "fans", "president", "governor", "accord",
            "world bank", "imf", "treasury", "central bank", "board", "union", "unions", "pdp", "apc", "anc",
            "fitch", "moody's", "moodys", "s&p global ratings", "gcr", "agusto", "now", "today", "trésor", "tresor",
            "groundbreaking", "landmark", "historic", "record", "major", "massive", "huge", "new", "exclusive",
            "trésor public", "ministry of finance", "debt management office", "dmo", "dgtcp", "dgtcp du mali", "etat",
            # African capitals: a city "raising" money is a sovereign issue
            "brazzaville", "kinshasa", "abuja", "nairobi", "dakar", "abidjan", "accra", "pretoria", "cairo", "rabat",
            "tunis", "algiers", "alger", "addis ababa", "kampala", "kigali", "dar es salaam", "dodoma", "lusaka", "harare",
            "maputo", "luanda", "yaoundé", "yaounde", "libreville", "niamey", "bamako", "ouagadougou", "lomé", "lome",
            "cotonou", "conakry", "freetown", "monrovia", "banjul", "bissau", "nouakchott", "windhoek", "gaborone",
            "maseru", "mbabane", "lilongwe", "antananarivo", "port louis", "moroni", "asmara", "mogadishu", "khartoum",
            "juba", "n'djamena", "ndjamena", "bangui", "malabo", "praia", "tripoli", "bujumbura",
            "banque centrale", "reserve bank",
            "l'etat", "l’etat", "state government", "nigeria", "kenya", "egypt", "ghana", "startup", "report", "breaking", "update", "news", "deal", "deals", "how", "why", "what", "watch", "opinion", "analysis",
            "weekly", "the big deal", "funding", "investors", "series", "seed", "ceo", "it", "this",
            "world bank group", "scale",
            # Public office-holders receive allocations, not investment.
            "senators", "senator", "lawmakers", "lawmaker", "legislators", "governors", "ministers", "mps",
            "councillors", "councilors", "lawmakers'", "assembly members", "reps", "house of reps"}


_CORPORATE_WORDS = {"industries", "group", "holdings", "holding", "bank", "capital", "partners", "ventures", "energy",
                    "power", "limited", "plc", "fund", "technologies", "motors", "resources", "investments",
                    "insurance", "telecom", "mining", "foods", "brands", "networks", "systems", "solutions"}
_BACKED = re.compile(r"^((?:[A-Z][\w&.]*[\s-]?){1,4})-backed\s+", re.IGNORECASE)


def _is_place(words: str) -> bool:
    found = countries_in_text(words)
    return bool(found) and normalise_name(words) in {normalise_name(n) for c in found for n in (c.name, *c.aliases)}


_GENERIC_TAIL = re.compile(r"\b(firms?|company|companies|startups?|producer|agency|lender|business(es)?|operator|"
                           r"manufacturer|platform|provider|investors?|billionaires|agreement|deal|projects?|"
                           r"licen[cs]e|subsidiary|unit|assets?|portfolio|stake|schools?|communities|programme|program|youth|"
                           r"farmers|smes|women|deadline|offer|forecast|target|bank|lender|insurer|telco|miner|bottler|brewer|"
                           r"retailer|distributor|carrier|airline|maker)$", re.IGNORECASE)
_ALWAYS_GENERIC_TAIL = re.compile(r"\b(plan|machinery|youths|maserati|schools?|communities|students|scholarships?|scheme|programmes?|programs?|youth|farming|agriculture|agribusiness|economy|"
                                  r"farmers|women|summit|conference|forum|awards?|event|week|plant|factory|now|today|campus|hostel|game|"
                                  r"etfs?|etns?|aircraft|jets?|king|giant|leader|champion|rights?|licen[cs]es?|title|tour|datacent(?:er|re)s?|data\s+cent(?:er|re)s?|"
                                  r"facilities|infrastructure|hospitals|roads?|devices|r&d|research|screening|testing)$",
                                  re.IGNORECASE)
_GENERIC_RE = re.compile(r"^(?:(?:east|west|north|south|southern|central|sub-saharan)\s+)?africa(n)?$|"
                         r"^(?:north|south|latin|central)\s+americ(a|an)$|"
                         r"^(?:us|u\.s\.|uk|u\.k\.|usa|china|india|uae|france|europe|asia|gulf|global|local|"
                         r"foreign|international|chinese|indian|american|british|french|emirati|saudi)$", re.IGNORECASE)


def _is_lender(name: Optional[str]) -> bool:
    """A known lender: a registry DFI, multilateral or bank, or a name that says bank, fund or finance."""
    if not name:
        return False
    from src.engines.investors import registry_entry
    entry = registry_entry(name)
    return bool(entry and entry.kind in ("dfi", "multilateral", "bank", "pension", "sovereign")) or bool(
        re.search(r"(?i)\b(bank|banque|finance|financial|capital|fund|credit|exim|afc|eib|ebrd)\b", name))


def _is_descriptor(word: str) -> bool:
    w = word.lower()
    return w in _DESCRIPTOR_WORDS or bool(re.fullmatch(r"[\w]+-tech|e-\w+", w))


_FOREIGN_DEMONYMS = {"african", "pan-african", "chinese", "indian", "american", "british", "french", "emirati", "saudi",
                     "qatari", "turkish", "japanese", "german", "dutch", "swiss", "italian", "spanish", "portuguese",
                     "canadian", "australian", "russian", "korean", "brazilian", "israeli", "global", "international",
                     "us", "u.s.", "uk", "u.k.", "uae", "gulf", "european", "asian", "middle", "eastern"}
_OWNED_GENERIC = re.compile(r"(?i)\b(purchase|acquisition|expansion|project|operations?|unit|business|assets?|plant|"
                            r"factory|refinery|subsidiary|arm|division|fleet|network|programme|plan|growth|ipo|listing)$")
_FILLER = {"ratings", "rating", "three", "two", "four", "five", "six", "several", "local", "foreign", "its", "new",
           "major", "leading", "top", "big", "small", "global", "state", "private", "public", "owned", "listed",
           "investment", "consumer", "core", "banking", "insurance", "fashion", "travel", "technology", "telecom",
           "power", "energy", "brand", "brands", "school", "regional", "unnamed", "undisclosed"}


def _is_filler(word: str) -> bool:
    w = word.lower().strip(",")
    return (_is_descriptor(word) or _is_place(word) or w in _FILLER or w.isdigit() or w.endswith("est")
            or (word.isupper() and len(word) <= 4))


_FRENCH_NATIONAL_NAME = re.compile(
    r"^(?:La|Le|Les)\s+(?:Marocaine?s?|Tunisienne?s?|Ivoirienne?s?|S[ée]n[ée]galaise?s?|Africaine?s?|Camerounaise?s?|"
    r"Gabonaise?s?|Malienne?s?|Alg[ée]rienne?s?|Congolaise?s?|B[ée]ninoise?s?|Nig[ée]rienne?s?|Togolaise?s?|"
    r"Mauritanienne?s?|Guin[ée]enne?s?|Burkinab[èe]|Fran[çc]aise?s?)\s+\S")


# A target that is a clause or a programme, not a company: "After It Faced Cash Shortage", "Empowering Nigerian
# Entrepreneurs", "Ghanaian Entrepreneurs Through Business Pitch Competition".
_CLAUSE_TARGET = re.compile(r"^(?:After|Before|Following|Amid|Despite|Through|Empowering|Supporting|Helping|Boosting|Enabling|"
                            r"Strengthening|Promoting)\b|\sThrough\s")
# A deal verb inside the target means the name was read from the middle of the headline: "Gas Acquires Liberia Deepwater
# Prospect" (the buyer was "Bounty Oil & Gas"), "Kavango Resources Completes Nara Gold Project". The asset is what follows.
_VERB_IN_TARGET = re.compile(r"^.+?\s+(?:Acquires?|Acquired|Completes?|Completed|Buys?|Bought|Sells?|Sold|Purchases?|Takes\s+Over)\s+(?=[A-Z])")
_SPA = re.compile(r"\bS\.P\.a\b")


# "Nearly", "Remaining Shares", "Other Investors": words that quantify or describe a holding name no company. A target
# made only of these (plus share, stake or fund words) is a parsing slip, whatever the headline goes on to say.
_QUANTIFIER_WORDS = {"nearly", "almost", "about", "around", "approximately", "roughly", "over", "under", "more", "less",
                     "some", "several", "many", "most", "other", "others", "another", "all", "both", "each", "remaining",
                     "outstanding", "residual", "additional", "existing", "certain", "various", "only", "just", "further",
                     "balance", "rest", "up", "to", "of", "the", "its", "his", "their", "a", "an", "and"}
_HOLDING_WORDS = {"shares", "share", "stake", "stakes", "equity", "interest", "interests", "holding", "holdings", "units",
                  "investors", "shareholders", "stock", "capital"}


def quantifier_target(target: Optional[str]) -> bool:
    """Whether a target is only quantifier and share words ("Nearly", "Remaining Shares"), which name no company."""
    words = [w for w in re.findall(r"[a-z]+", (target or "").lower()) if w]
    if not words or not any(w in _QUANTIFIER_WORDS for w in words):
        return False
    return all(w in _QUANTIFIER_WORDS or w in _HOLDING_WORDS for w in words)


def _share_object(headline: str) -> Optional[str]:
    """The company whose shares a headline buys: "acquires another 2.17B Units In Transcorp" is Transcorp, "acquires
    Another 3 million Zenith Bank Shares" is Zenith Bank."""
    h = headline or ""
    m = re.search(rf"(?i:\b(?:shares|units|stake|equity|interest)\s+(?:in|of)\s+)(?P<n>{NAME})", h) \
        or re.search(rf"(?i:\banother\s+[\d.,]+\s?(?:[mb]n?|million|billion|thousand)?\s*)(?P<n>{NAME})\s+(?i:shares|units)\b", h)
    name = _clean_name(m.group("n")) if m else None
    return name if name and is_company_name(name) and not quantifier_target(name) else None


def fix_target(target: Optional[str]) -> tuple[Optional[str], bool]:
    """(the target as it should be recorded, True when it names no company and the record should not stand)."""
    if not isinstance(target, str) or not target.strip():
        return target, False
    t = _SPA.sub("S.P.A", target.strip())
    if _CLAUSE_TARGET.search(t):
        return None, True
    m = _VERB_IN_TARGET.match(t)
    if m:
        rest = t[m.end():].strip()
        return (rest, False) if rest else (None, True)
    return t, False


def _clean_name(name: Optional[str]) -> Optional[str]:
    if not name:
        return None
    n = name.strip(" ,.;:'’\"-")
    n = _SPA.sub("S.P.A", n)
    n = _BACKED.sub("", n)
    n = re.sub(r"(?i)^(?:[A-Z][\w.]*[\s-]){0,2}?[A-Za-z]+-(?:based|founded|first|focus+ed|headquartered|owned|listed)\s+", "", n)
    n = re.sub(r"^.*?-managed\s+", "", n)
    n = re.split(r"\s+(?:That|Which|Who|Behind|After|Before|As|With)\b", n)[0]
    n = n.strip("'\"‘’“” ")
    n = re.sub(r"^(?:Why|How|When|Where)\s+(?=[A-Z])", "", n)       # "Why TGI Sold Chivita": the seller is TGI
    # The article belongs to French names built on a nationality ("La Marocaine Vie", "La Tunisienne des
    # Assurances"); elsewhere it is grammar ("Le Maroc", "La BAD").
    if not _FRENCH_NATIONAL_NAME.match(n):
        n = re.sub(r"^(?:Le|La|Les|L['’]|O|A|Os|As)\s+(?=[A-Z])", "", n)
    n = re.sub(r"^L['’][a-zéèêàç]+\s+", "", n)                       # "L'indien A2MP"
    n = re.sub(r"^[LD]['’](?=[A-ZÀ-Ý])", "", n)                       # "L’Égypte" is Égypte
    n = re.sub(r"^(.+?)-led\s+(?:consortium|group|syndicate|investors)$", r"\1", n, flags=re.IGNORECASE)
    # "Nigeria's Moniepoint", "Tony Elumelu's United Capital" -> the company after the possessive.
    if re.search(r"(?:'s|’s)\s+\S", n):
        owner, owned = re.split(r"(?:'s|’s)\s+", n, maxsplit=1)
        # "Air Côte d'Ivoire's Airbus Purchase": the owner is the party; "Nigeria's Moniepoint": the owned is.
        n = owner if _OWNED_GENERIC.search(owned) and not _is_place(owner) else owned
    n = re.sub(r"(?:'s|’s)$", "", n)
    words = n.split()
    # Strip a leading run of place and descriptor words ("Egyptian E-Health Startup Reme-D") only when
    # it contains a descriptor and leaves a name: "Nigerian Breweries" and "Solar Industries" stay whole.
    run = 0
    while run < len(words) - 1 and (_is_descriptor(words[run]) or _is_place(words[run])
                                    or words[run].lower() in _FOREIGN_DEMONYMS):
        run += 1
    # A demonym can be incorrectly attached to a short company ticker/name
    # when the headline says e.g. "Australian gold miner TCMG".
    if run and words[0].lower() in _FOREIGN_DEMONYMS and words[-1].isupper() and len(words[-1]) >= 2:
        words = words[run:]
        run = 0
    if run and any(_is_descriptor(w) for w in words[:run]) and words[run].lower() not in _CORPORATE_WORDS \
            and not re.fullmatch(r"of|de|du|des|and|&|for|da|do", words[run].lower()):
        words = words[run:]
    n = " ".join(words).strip()
    if n.upper() in _CURRENCY_CODES or re.fullmatch(r"(?i)africa(?:n)?\s+\w+", n) and not re.search(r"\d", n):
        return None
    if (not n or _ALWAYS_GENERIC_TAIL.search(n) or n.lower() in _GENERIC or len(n) < 2 or n.isdigit() or _is_place(n) or _GENERIC_RE.match(n)
            or (_GENERIC_TAIL.search(n) and all(_is_filler(w) for w in n.split()[:-1]))):
        return None
    return n


_DEMONYM_WORDS = {"african", "south", "pan-african", "nigerian", "kenyan", "ghanaian", "egyptian", "moroccan", "ethiopian",
                  "ugandan", "tanzanian", "rwandan", "zambian", "zimbabwean", "senegalese", "ivorian", "tunisian",
                  "cameroonian", "malawian", "namibian", "mozambican", "algerian", "angolan", "congolese", "somali",
                  "sudanese", "liberian", "gambian", "mauritian", "australian", "canadian", "american", "british",
                  "chinese", "indian", "french", "german", "u.s", "u.s.", "us", "uk", "london", "lagos", "nairobi"}
# Words that describe a company without naming it ("Kenyan Private Equity Firm", "Mobile Payments Platform").
_SECTOR_WORDS = {"private", "equity", "venture", "capital", "supply", "chain", "outsourcing", "education", "manufacturing",
                 "construction", "materials", "cement", "dairy", "minting", "rig", "design", "production", "tyre",
                 "distribution", "consumer", "goods", "data", "centre", "center", "motorbike", "microfinance",
                 "football", "consultancy", "tour", "travel", "mobile", "network", "money", "transfer", "cross-border",
                 "shea", "natural", "cosmetic", "social", "enterprise", "biocontrols", "macadamia", "nut", "mini-grid",
                 "cloud", "computing", "space", "technology", "delivery", "crypto", "ecommerce", "parent", "high-growth",
                 "flower", "security", "biotech", "medtech", "climate", "agri", "farming", "media", "entertainment",
                 "hospitality", "hotel", "water", "waste", "recycling", "housing", "transport", "shipping", "freight",
                 "flour", "milling", "grain", "sugar", "cocoa", "coffee", "tea", "poultry", "feed", "edible", "oil"}
_ROLE_WORDS = {"startup", "start-up", "startups", "firm", "firms", "company", "companies", "platform", "fintech",
               "lender", "entrepreneur", "founder", "operator", "businessman", "businesswoman", "billionaire",
               "insurer", "agritech", "healthtech", "edtech", "insurtech", "proptech", "unicorn", "manufacturer",
               "provider", "developer", "producer", "retailer", "distributor", "miller", "millers", "processor",
               "bottler", "brewer", "refiner", "maker"}
_LEAD_WORDS = {"this", "that", "a", "an", "another", "the", "rare", "solo", "best", "oldest", "local", "new",
               "undisclosed", "unnamed", "leading", "women-led", "female-led"}
_STAKE_PREFIX = re.compile(r"(?i)^(?:a\s+)?(?:(?:\d+(?:[.,]\d+)?\s*(?:%|per\s?cent|percent)|majority|minority|controlling)\s+)?"
                           r"(?:equity\s+)?stake\s+in\s+")
_MODIFIER = r"\S+-(?i:born|based|backed|led|owner|owned|founded|focused|headquartered|listed|managed)"
_MODIFIER_PREFIX = re.compile(r"^(?:\S+\s+){0,3}?" + _MODIFIER + r"\s+(?=\S)")
_HEADLINE_STOP = {"raises", "raised", "secures", "secured", "lands", "landed", "gets", "nets", "bags", "closes", "acquires",
                  "acquired", "buys", "sells", "in", "for", "to", "with", "from", "now", "valued", "has", "is", "and", "as",
                  "at", "by", "on", "of", "after", "receives", "launches", "expands", "invests", "just", "the", "a", "an",
                  "seed", "series", "round", "funding", "million", "billion", "rethink", "help", "turn", "build", "scale",
                  "behind", "raise", "secure", "make", "makes", "takes", "will", "says", "leads", "lead", "led",
                  "backs", "plans", "weighs", "purchases", "invest", "buy", "acquire", "take", "over", "move", "bid"}
_NAME_TOKEN = r"(?:[A-Z][\w.&'’-]*|[a-z][a-z0-9]*\.[a-z]{2,4})"


def _is_description_word(word: str) -> bool:
    w = word.lower().strip(",.:")
    return w in _DEMONYM_WORDS or w in _SECTOR_WORDS or w in _ROLE_WORDS or w in _LEAD_WORDS or _is_descriptor(word)


def _name_after(text: str) -> Optional[str]:
    """The proper name at the start of text ("OPay, Now Valued..." -> "OPay"), stopping at a verb or a function word."""
    words = []
    for token in re.findall(r"\S+", text):
        bare = token.strip(",.:;!?\"'’“”()")
        if not bare or bare.lower() in _HEADLINE_STOP or not re.fullmatch(_NAME_TOKEN, bare) or len(words) == 4:
            break
        words.append(bare)
        if token != bare and not token.endswith(("'s", "’s")):
            break                                    # a comma or colon ends the name
    name = " ".join(words)
    return name if name and not all(_is_description_word(w) for w in words) else None


def repair_target(target: Optional[str], headline: str) -> Optional[str]:
    """A target that is a description rather than a name, repaired from the headline.

    "South African Fintech Tyme Bank" -> "Tyme Bank"; "Egypt-born DXwand" -> "DXwand"; "majority stake in
    DRC-based lender Trust Merchant Bank" -> "Trust Merchant Bank". A description alone ("Kenyan FinTech") takes
    the name the headline gives it ("Paylend, a Kenyan FinTech raises..."), else becomes "Undisclosed kenyan
    fintech" so it is never shown as a company. Names that only contain such words ("African Gold Group",
    "Kenya Pipeline Company") are kept."""
    if not target or re.match(r"(?i)(?:undisclosed|unnamed)\b", target) or "(unnamed)" in target:
        return target
    t = target.strip()
    after = re.split(r"(?<=[a-z]{3})\.\s+(?=(?:This|That|A|An|Another)\s)", t)
    t = after[-1]                                    # "Trouble. This Startup Just" (a headline's previous sentence)
    t = re.split(r"\s+to\s+[a-z]", t)[0]               # "ecommerce firm to expand frontier"
    t = re.split(r"\s+With\s+", t)[0]                 # "Africa50 With $20 Million"
    t = described = _STAKE_PREFIX.sub("", t)
    while _MODIFIER_PREFIX.match(t):
        t = _MODIFIER_PREFIX.sub("", t, count=1)
    words = t.split()
    while words and words[-1].lower() in _HEADLINE_STOP:   # "South African Fintech Just" (Raised...)
        words.pop()
    t = " ".join(words)
    run = 0
    while run < len(words) and _is_description_word(words[run]):
        run += 1
    stripped_role = any(w.lower().strip(",.") in _ROLE_WORDS for w in words[:run])
    rest = words[run:]
    if rest and stripped_role and rest[0][:1].isupper() and rest[0].lower() not in _HEADLINE_STOP:
        return " ".join(rest)
    if rest and t[:1].islower():
        rest = []                                    # "rooftop solar firm": a description in lower case
        words = t.split()
    elif rest:
        return t if run == 0 else target.strip()
    # Only a description. Is the company named next to it in the headline?
    if not any(w.lower().strip(",.") in _ROLE_WORDS for w in words):
        return target.strip()
    head = headline or ""
    desc = re.escape(t).replace(r"\ ", r"\s+")
    lead = re.match(rf"^\s*({_NAME_TOKEN}(?:\s+{_NAME_TOKEN}){{0,3}}),\s+(?:a|an|the)?\s*(?:(?:\S+\s+)?\S+['’]s\s+)?{desc}", head, re.I)
    if lead and _name_after(lead.group(1)):
        return _name_after(lead.group(1))
    before = re.search(rf"((?:{_NAME_TOKEN}\s+){{1,3}}){desc}\b", head)
    if before:                                       # "Tanzania Electric Supply Company" cut to "Supply Company"
        prefix = [w for w in before.group(1).split() if w.lower() not in _HEADLINE_STOP
                  and not re.fullmatch(_MODIFIER, w) and not w.endswith(("'s", "’s"))]
        if prefix and len(prefix) == len(before.group(1).split()) and not all(_is_description_word(w) for w in prefix):
            return f"{' '.join(prefix)} {t}"
    for m in re.finditer(rf"{desc}\b[,:]?\s+", head, re.I):
        name = _name_after(head[m.end():])
        if name:
            return name
    for m in re.finditer(r"(?i)\b(?:startup|start-up|firm|company|platform|fintech|behind)\b[,:]?\s+", head):
        name = _name_after(head[m.end():])
        if name:
            return name
    words = [w for w in described.split() if w.lower() not in _HEADLINE_STOP or w.lower() in ("a", "an", "the", "and")]
    words = [w if w.lower() in _DEMONYM_WORDS or not _is_description_word(w) else w.lower()
             for w in words if w.lower() not in _LEAD_WORDS]
    return "Undisclosed " + " ".join(words) if words else None


# A development finance institution raising its own funding (bonds, credit lines, replenishments) is
# institutional finance, not a company deal: "AfDB raises $2.5 billion", "la BAD lève 2,5 milliards USD sur
# les marchés", "BoI secures €2.22bn funding".
_DFI_OWN_FUNDING = re.compile(
    r"(?i)^(?:[\w' ]{2,30}\s?:\s+)?(?:la |le |the )?(?:afdb|bad|african development bank|banque africaine de "
    r"d[ée]veloppement|afreximbank|boi|bank of industry|bdeac|boad|ebid|tdb(?: group)?|trade and development bank|"
    r"shelter afrique|africa finance corporation|afc|development bank of [a-z]+|dbsa|dbn|ida|ifc)\b.{0,25}?\b"
    r"(?:raises?|secures?|l[eè]ve|obtains?|mobili[sz]es?|borrows?|issues?)\b")

# Raises reported like a funding round that are something else: debt securities and bank loans, listings,
# fund closes, and public finance. Checked in this order; "public" means not a company transaction.
_NOT_A_ROUND = (
    ("public", _DFI_OWN_FUNDING),
    ("debt_financing", re.compile(r"(?i)\bl[eè]ve\b.{0,50}\bsur les march[ée]s\b|\b(bonds?|eurobond|sukuk|commercial paper|obligat\w*|emprunt|notes? issu\w*|"
                                  r"securiti[sz]ation|loan|credit (?:facility|line)|term facility|debt (?:financing|capital|"
                                  r"facility|funding)|private debt|non-recourse financing|project finance|auprès de (?:\w+ )?banques)\b"
                                  # "Allied Chemicals secures US$17M financing": a company that secures or gets
                                  # financing borrows it; a round is named as equity, seed, growth or series.
                                  r"|\b(?:via|through|from|on)\s+(?:its\s+|a\s+|an\s+)?(?:\w+\s+)?(?:(?-i:CP(?![\s\w]*[A-Z]\w*\b(?<!CP)))|commercial\s+paper)\b(?:\s+(?:issu\w+|programme|program|offer\w*|note\w*))?"
                                  r"|\b(?:secures?|raises?|gets?|lands?|obtains?|receives?|closes?)\b[^.;:]{0,60}?\bin (?:fresh |new )?(?:credit|loans?|debt)\b(?!\s+(?:scor|bureau|card|rating|infra|platform|market|app|start|tech))"
                                  r"|\b(?:secures?|gets?|lands?|obtains?|receives?)\b[^.;:]{0,50}?"
                                  r"(?<!equity )(?<!seed )(?<!growth )(?<!venture )(?<!series )(?<!pre-seed )\bfinancing\b(?!\s+round)")),
    ("public", re.compile(r"(?i)\b(tr[ée]sor public|treasury bills?|t-bills?|government of|republic of|ministry|"
                          r"march[ée] financier de l['’]?(?:umoa|uemoa)|l['’][ée]tat du|world bank invests .{0,60}\b(?:project|"
                          r"intervention|programme|program)|unicef|rotary|charity|donat(?:es|ion)|grant funding|"
                          r"raises? .{0,40}\bfor (?:badly needed )?hospital|raises? .{0,40}\bfor (?:the )?(?:gerd|grand ethiopian renaissance dam))\b")),
    ("ipo", re.compile(r"(?i)(?<!ahead of )(?<!prepare for )(?<!before )(?<!plans )(?<!plans for )(?<!toward )"
                       r"\b(ipo|initial public offering|introduction en bourse|lists? on the|debuts? on the)\b(?! plans)")),
    ("fund_raise", re.compile(r"(?i)(?<!to )(?<!from )\b(first close|final close|(?:debut|maiden|nature-impact|clean infrastructure|"
                              r"private equity|venture capital)\s+fund\b|to invest in (?:african |early-stage |climate )?"
                              r"(?:startups|companies|smes|businesses))")),
)
_PRE_IPO = re.compile(r"(?i)\b(?:ahead of|before|prepare for|plans? for)\b.{0,40}\bipo\b")


# Reports that are not a transaction even though they read like one: market roundups ("Logistics attracts
# $780 million, overtaking fintech"), backing for a whole industry, and an amount or a continent captured as the
# target ("Dangote, Djibouti and Ethiopia commit USD 660m to...", "MIDYAN invests EGP 12bn across three sectors").
_ROUNDUP = re.compile(r"(?i)\b(?:overtak\w+|lead(?:s|ing)? africa with|continent raises|startups? (?:raised|attracted|"
                      r"funding (?:in|for) (?:q[1-4]|h[12]|20\d\d))|african startup funding|funding tally|"
                      r"across (?:\w+ )?sectors|leads? african start-?up funding|"
                      r"\d+\s+(?:ventures|start-?ups|companies|deals)\s+(?:raise|raised|secure|secured)\b)")
_GENERIC_TARGET = re.compile(
    r"(?i)^(?!undisclosed\b)(?:(?:african|nigerian|kenyan|ghanaian|egyptian|south african|moroccan|local)\s+)?"
    r"(?:[\w-]+\s+)?(?:industry|sector|ecosystem|value chain|continent|startups)$"
    # "Takes Over Nigerian Showbiz": a nationality and a scene. Company names ending in these words ("Boomplay
    # Music", "Kwesé Sports") have no nationality in front, so they are not caught.
    r"|^(?:african|nigerian|kenyan|ghanaian|egyptian|south african|moroccan|ugandan|tanzanian|rwandan|ethiopian|"
    r"senegalese|ivorian|cameroonian|zambian|zimbabwean)\s+(?:showbiz|entertainment|music|film|fashion|sports?|"
    r"football|boxing|scene|airwaves|streets|social media|internet)$")
# An amount captured as the target of a "round" is spending or a pledge ("Vodacom Lesotho invests USD 40M",
# "Lesieur Cristal investit 65MDH dans une nouvelle savonnerie"); names that start with a digit (54Gene, 9mobile,
# 10X Investments) are not amounts.
_AMOUNT_TARGET = re.compile(r"(?i)^(?:(?:usd|us\$|\$|€|£|egp|ngn|kes|ksh|zar|ghs|xof|cfa|mad)\s?\d[\d.,]*\s?\w*|"
                            r"\d[\d.,]*\s?(?:m|mn|bn|b|k|million|billion|me|mdh|m\$))$")


_EQUIPMENT_MAKERS = {"cessna", "boeing", "airbus", "embraer", "atr", "bombardier", "dash", "beechcraft", "pilatus",
                     "gulfstream", "learjet", "antonov", "sikorsky", "bell", "agustawestland", "caterpillar", "komatsu"}
_EQUIPMENT_MODEL = re.compile(r"\b(?:" + "|".join(sorted(_EQUIPMENT_MAKERS)) + r")\s+[A-Z]?\d{2,4}", re.IGNORECASE)
_FLEET_WORDS = re.compile(r"(?i)\b(?:fleet|aircraft|plane|jet|helicopter|vessel|ship|trucks?|locomotives?|buses)\b")


# A government, a state or a country as the "target": public finance ("Tinubu Govt secures $500m loan from World
# Bank", "AfDB approves $115m loan to Abia State", "Ethiopia, Italy sign €70 million loan"), or a company's spending
# placed where it happens ("Hayat Kimya invests $100 million in factory in Ogun State"). Funds named after a
# government ("Government Employees Pension Fund") are investors, not targets, and are left alone.
_GOVERNMENT_TARGET = re.compile(
    r"(?i)\b(?:govt|government|federal\s+government|presidency|ministry|state\s+government)\b|^(?:the\s+)?fg$"
    r"(?!\s+(?:employees|pension|securities|bonds?))")
# A head of state, a minister or a sovereign is not a company: "Ruto" and "Musawa" were captured from headlines about
# public borrowing, and "Eurobond" is an instrument, not a borrower.
_SOVEREIGN_TARGET = re.compile(
    r"(?i)^(?:the\s+)?(?:(?:arab\s+|federal\s+|democratic\s+)?republic\s+of\b|kingdom\s+of\b|[ée]tat\s+d[eu]\b|"
    r"(?:william\s+)?ruto$|(?:hannatu\s+)?musawa$|tinubu$|ramaphosa$|mahama$|ouattara$|museveni$|kagame$|"
    r"(?:abdel\s+fattah\s+(?:el[- ])?)?sisi$|tshisekedi$|akufo-addo$|mnangagwa$|hichilema$)")
_INSTRUMENT_TARGET = re.compile(
    r"(?i)^(?:(?:\d{4}\s+)?(?:eurobonds?|bonds?|sukuk|treasury\s+bills?|t-bills?|notes?|bills?)|"
    r"pourquoi\b.*)$")
# A foreign state or a regional bloc named as the "target" is public finance, not a borrowing company. A lender named as
# the target is NOT excluded: the extractor often captures the lender where the borrower belongs ("UBA gets $150m
# facility from Afreximbank"), and Africa Finance Corporation is itself a genuine borrower; those need a retarget, not a drop.
_BLOC_TARGET = {"caricom", "caribbean", "guyana", "jamaica", "barbados", "bahamas", "haiti", "trinidad and tobago",
                "suriname", "belize", "ecowas", "comesa", "sadc", "eac", "uemoa", "waemu", "afcfta", "african union"}
_STATE_TARGET = re.compile(r"^(?:" + "|".join(re.escape(s) for s in ng_elections.STATES if s != "FCT") + r")\s+State$")
_WORLD_COUNTRIES = {"italy", "france", "germany", "spain", "portugal", "united kingdom", "uk", "britain", "united states",
                    "usa", "us", "china", "japan", "india", "turkey", "saudi arabia", "uae", "united arab emirates",
                    "qatar", "russia", "brazil", "canada", "netherlands", "belgium", "korea", "south korea", "israel"}

# Headlines that read like a transaction but report something else.
_NOT_TRANSACTION_HEADLINE = (
    # law enforcement and asset freezes ("Emefiele used associates to acquire properties – EFCC investigator",
    # "Danpullo gets $239 million MTN freeze restored by top court"); a court approving a deal is still a deal
    ("a court case or an investigation, not a transaction",
     re.compile(r"(?i)\b(?:EFCC|ICPC|investigators?|prosecut\w*|arraign\w*|charged\s+with|allegedly|"
                r"(?:asset|account|share)?\s*freeze\s+(?:restored|lifted|order)|freeze\s+restored|forfeit\w*)\b")),
    # prices ("Petrol price relief on the cards for December")
    ("a price story, not a transaction",
     re.compile(r"(?i)\b(?:petrol|diesel|fuel|pump|gas|bread|food|electricity|tariff)\s+prices?\b|"
                r"\bprices?\s+(?:relief|hikes?|increases?|cuts?|rise|rises|fall|falls|drop|drops)\b")),
    # welfare paid to people ("250 elderly persons in Kano North receive N150m Renewed Hope support"): a social
    # transfer to individuals, not capital raised by or invested in a company. A count of individuals is required, so
    # "Women-led startup receives $2m grant" is untouched.
    ("a welfare or social support payment to individuals, not a company transaction",
     re.compile(r"(?i)\b\d[\d,]*\s+(?:\w+\s+){0,2}?(?:persons?|people|households?|pensioners?|widows?|orphans?|"
                r"beneficiar\w+|residents?|elderly|vulnerable|indigent)\b.{0,80}\b(?:receives?|gets?|benefit\w*|to\s+receive)\b|"
                r"\b(?:renewed\s+hope\s+(?:support|cash|conditional|initiative)|conditional\s+cash\s+transfers?|"
                r"cash\s+transfers?\s+to\s+(?:households|persons|people)|palliatives?)\b")),
    # football transfers ("Villarreal Sporting Director Confirms Plans to Sell Akhomach in January"): a player is not a
    # company, whatever deal verb the headline uses
    ("a sports transfer of a player, not a company transaction",
     re.compile(r"(?i)\bsporting\s+director\b|\btransfer\s+(?:window|fee|market|target|saga|deadline)\b|"
                r"\b(?:Manchester\s+(?:United|City)|Liverpool|Arsenal|Chelsea|Tottenham|Real\s+Madrid|Barcelona|"
                r"Villarreal|Juventus|Bayern|PSG|Paris\s+Saint-Germain)\b.{0,60}\b(?:sell(?:s|ing)?|buy(?:s|ing)?|"
                r"sign(?:s|ing)?|loan(?:s|ed)?)\b")),
    # guides and explainers ("2025 Guide: How Diasporas and Foreigners Can Legally Buy Property in Ethiopia")
    ("a guide or explainer, not a transaction",
     re.compile(r"(?i)^(?:\d{4}\s+)?guide\s*:|\bhow\s+(?:to|you\s+can|\w+\s+can)\s+(?:legally\s+)?(?:buy|invest|apply)\b|"
                r"\bexplainer\b|\bstep[- ]by[- ]step\b")),
)
# Assets and places taken for the company ("Properties", "Land Corridor", "Chagos Islands", "Petrol").
_ASSET_OR_PLACE_TARGET = re.compile(
    r"(?i)^(?:petrol|diesel|fuel|crude|oil|gold|electricity|power|property|properties|real\s+estate|houses?|homes?|"
    r"plots?|buildings?|cars?|vehicles?|shares?|stakes?|assets?|(?:compulsory\s+)?land(?:s|\s+\w+)?)$"
    r"|\b(?:islands?|territory|archipelago)$")


_MULTILATERAL_COMMITS_TO_COUNTRY = re.compile(
    r"(?i)\b(?:world\s+bank|imf|afdb|african\s+development\s+bank|ida|islamic\s+development\s+bank|isdb|eib|"
    r"european\s+investment\s+bank|afreximbank|ebrd|adb|asian\s+development\s+bank|ifc)\s+"
    r"(?:commits?|committed|pledges?|pledged|earmarks?|mobili[sz]es?|allocates?|allocated)\s+"
    r"(?:(?:nearly|almost|about|around|over|more\s+than|up\s+to|some)\s+)?"
    r"(?:us\s?\$|\$|€|£|usd\s?|eur\s?)\s?\d[\d.,]*\s?(?:m|bn|b|mn|million|billion)?\s+(?:to|for|in)\s+(?:" +
    "|".join(re.escape(c.name) for c in COUNTRIES) + r")\b(?!\s+(?:'s\s+)?(?:\w+\s+){0,2}(?:bank|company|ltd|plc|fund|group|holdings?)\b)")
_MULTILATERAL_TO_COUNTRY = re.compile(
    r"(?i)\b(?:world\s+bank|imf|afdb|african\s+development\s+bank|ida|islamic\s+development\s+bank|isdb|eib|"
    r"european\s+investment\s+bank)\s+(?:approves?|grants?|extends?|disburses?|releases?|okays?)\s+"
    r"(?:a\s+)?(?:us\s?\$|\$|€|£|usd\s?)\s?\d[\d.,]*\s?(?:m|bn|b|mn|million|billion)?\s+"
    r"(?:" + "|".join(re.escape(c.name) for c in COUNTRIES) + r")(?:'s|’s|n)?\s+(?:loan|credit|financing|grant)\b")
_PUBLIC_OFFICIAL = re.compile(r"(?i)\b(?:president|governor|government|govt|minister|tinubu)\b")
_PUBLIC_CAPEX_COMMITMENT = re.compile(
    r"(?i)\bcommitt\w*\b.{0,80}\bto\s+(?:revive|rehabilitate|renovate|restore|upgrade|rebuild|reconstruct)\b")
_PUBLIC_ASSET = re.compile(r"(?i)\b(?:resort|hotel|airport|road|bridge|hospital|stadium|railway|school|port|dam)\b")


# "among 211 associations set to receive", "to 54 federations receive": a headcount of associations, federations,
# leagues or similar bodies as the recipients of one payout.
_MEMBER_BODIES_RECEIVE = re.compile(
    r"(?i)\b(?:among|to|for|across)\s+\d[\d,]*\s+(?:\w+\s+){0,2}(?:associations|federations|leagues)\b.{0,60}"
    r"\b(?:receive|receiving|share|sharing|benefit|get)\b"
    r"|\b\d[\d,]*\s+(?:\w+\s+){0,2}(?:associations|federations|leagues)\b.{0,40}\b(?:set\s+to\s+|to\s+|will\s+)receive\b")


_ABSTRACT_TARGET = re.compile(r"(?i)^(?:the\s+)?(?:know-?how|expertise|skills?|talent|knowledge|innovation|intellectual\s+property)$")


def not_a_deal(headline: str, target: Optional[str], deal_type: Optional[str] = None) -> Optional[str]:
    """Why a headline the deal patterns matched is not a company transaction, or None."""
    h = headline or ""
    if _ROUNDUP.search(h):
        return "market roundup, not a transaction"
    if isinstance(target, str) and _ABSTRACT_TARGET.match(target.strip()):
        return "the subject is an abstract noun, not a company"
    for reason, pattern in _NOT_TRANSACTION_HEADLINE:
        if pattern.search(h):
            return reason
    # Public aid allocations and budget lines are not private fund closes, even when the headline
    # calls the recipient an "aid fund".
    if re.search(r"(?i)\b(?:aid\s+fund|development\s+aid|budget\s+support|eu\s+20\d{2}\s+budget)\b", h):
        return "public aid or budget allocation, not a transaction"
    if _PUBLIC_OFFICIAL.search(h) and _PUBLIC_CAPEX_COMMITMENT.search(h) and _PUBLIC_ASSET.search(h):
        return "government capital-spending pledge, not a transaction"
    # A fund launch or target is not a fundraise. Keep it only when the headline reports capital
    # actually raised/committed or a first/final close, rather than a target size or fundraising plan.
    if deal_type == "fund_raise" and re.search(r"(?i)\blaunch(?:es|ed)?\b.{0,100}\bfund\b", h) \
            and not re.search(r"(?i)\b(?:first|final|second|third|interim)\s+close\b|\b(?:raises?|raised|secures?|closed|closes|reaches?|reached)\b.{0,45}\b(?:fund|close|capital)\b|\b(?:capital|commitments?)\s+(?:is\s+)?(?:committed|raised|secured)\b", h):
        return "fund launch or target size, not a reported capital raise or close"
    # A government-backed initiative or investment drive is not a deal unless a named company/fund
    # receives a specific financing instrument. These headlines only announce a programme.
    if re.search(r"(?i)\b(?:launch(?:es|ed)?|at\s+launch\s+of)\b.{0,100}\b(?:initiative|investment\s+drive|programme|program)\b", h):
        return "public initiative or programme, not a transaction"
    if re.search(r"(?i)\binvestment\s+plan\s+to\b|\b(?:CSI|corporate\s+social\s+(?:investment|responsibility))\s+(?:programmes?|projects?|initiatives?)\b", h):
        return "an investment plan or social-spending programme, not a transaction"
    # A multilateral lending to a country ("World Bank approves $500m Nigeria loan to Tackle Flood, Others") is public
    # finance whatever purpose or programme the headline goes on to name.
    if _MULTILATERAL_TO_COUNTRY.search(h) or _MULTILATERAL_COMMITS_TO_COUNTRY.search(h):
        return "a multilateral loan to a country, not a company transaction"
    # Officials touring a site "to assess investment" report no transaction; a headline that also names an amount is
    # left to the deal patterns.
    if re.search(r"(?i)^(?:mps?|ministers?|lawmakers|legislators|senators|delegations?|officials|governors?|committee)\b"
                 r"[^.]{0,50}\b(?:visits?|tours?|inspects?)\b", h) \
            and not re.search(r"(?i)(?:\$|€|£|\busd\b)\s?\d|\b\d[\d.,]*\s?(?:m|bn|mn|million|billion)\b", h):
        return "an official visit or inspection, not a transaction"
    if re.search(r"(?i)\bcabinet\s+approves\b[^.]{0,60}\bloan\b|\bobtient\s+de\s+l['’]\s*[ée]tat\b", h):
        return "a state loan approval, not a private-market transaction"
    if re.search(r"(?i)\b(?:investment\s+ambition|prize\s+pool|plans?\s+\d[\d,]*\s?mw\s+power\s+intervention)\b", h):
        return "investment ambition, prize or spending plan, not a transaction"
    if re.search(r"(?i)\bcommit\w*\b.{0,70}\bto\s+boost\s+investment\s+in\b", h):
        return "programme funding for a broad beneficiary group, not a company transaction"
    # A governing body paying out development money to its members ("SAFA Among 211 Associations Set to Receive Over
    # R450 Million") is a grant programme with many recipients, not a company raising capital.
    if _MEMBER_BODIES_RECEIVE.search(h):
        return "funding distributed to many member associations, a grant programme and not a company transaction"
    t = (target or "").strip()
    if normalise_name(t) in {"pacific nations", "african mineral processing"}:
        return "the target is a broad region or industry, not a named company or fund"
    if t and re.search(r"(?i)\binitiative$|\bprogramme$|\bprogram$", t):
        return "the target is a programme or initiative, not a company or fund"
    if t and (_GOVERNMENT_TARGET.search(t) or _STATE_TARGET.match(t) or t.lower() in _WORLD_COUNTRIES
              or t.lower() in {c.name.lower() for c in COUNTRIES}):
        return "the target is a government, a state or a country: public finance or spending, not a company deal"
    if t and (normalise_name(t) in _BLOC_TARGET or t.lower() in _BLOC_TARGET):
        return "the target is a foreign state or a regional bloc, not a borrowing company"
    if t and re.match(r"(?i)^(?:the\s+)?(?:port|airport|bridge|road|railway|corridor)\s+of\s+\w", t):
        return "the target is an asset or a place, not a company"
    if t and _SOVEREIGN_TARGET.search(t):
        return "the target is a sovereign, a head of state or a minister: public finance, not a company deal"
    if t and _INSTRUMENT_TARGET.search(t):
        return "the target is a financial instrument or a headline fragment, not a company"
    if t and _ASSET_OR_PLACE_TARGET.search(t):
        return "the target is an asset or a place, not a company"
    if t and quantifier_target(t):
        return "the target is a quantifier or a share description, not a company"
    if deal_type in ("acquisition", "merger") and _EQUIPMENT_MODEL.search(headline or "") \
            and (not target or target.split()[0].lower() in _EQUIPMENT_MAKERS or _FLEET_WORDS.search(headline or "")):
        return "an equipment or aircraft purchase, not a company acquisition"
    if target and _GENERIC_TARGET.search(target.strip()):
        return "the target is an industry or a market, not a company"
    if target and deal_type == "equity_funding" and _AMOUNT_TARGET.search(target.strip()):
        return "the target is an amount: spending or a pledge, not a funding round"
    return None


_BACKED_IN_HEADLINE = re.compile(r"((?:[A-Z][\w&.]*[\s-]?){1,4})-[Bb]acked\s")
_INVESTMENT_FIRM = re.compile(r"\b(?:Ventures?|Capital|Partners|Fund|Investments?)\b")


_FUND_JUNK_NAMES = {"million", "billion", "first", "second", "third", "final", "south", "north", "east", "west",
                    "impact", "seals", "agrifood", "close", "fund", "new", "in brief"}
_FUND_VERBS = (r"(?i:(?:fund\s+)?(?:lands|raises|raised|secures|closes|closed|reaches|reached|hits|announces|seals|completes|"
               r"achieves|makes|marks|holds|comes\s+to|launches))")


def _fund_name_from_headline(headline: str) -> tuple[Optional[str], Optional[str]]:
    """(manager or fund, investor joining the close) named by a fund-close headline, or (None, None)."""
    for text in dict.fromkeys([headline.split(":")[-1].strip(), headline]):
        lp = re.search(rf"^(?P<lp>{NAME})\s+(?i:(?:joins|anchors|backs)\s+(?:the\s+)?(?:first|second|third|final|interim)"
                       rf"\s+close\s+(?:of|for))\s+(?P<n>{NAME})", text)
        if lp:
            name = re.split(r"['’]s\b", lp.group("n"))[0]
            return _clean_name(name), _clean_name(lp.group("lp"))
        m = re.search(rf"^(?P<n>{NAME})\s+{_FUND_VERBS}\b", text) \
            or re.search(rf"\b(?i:(?:first|second|third|final|interim)\s+close\s+(?:for|of|on)\s+(?:the\s+)?)(?P<n>{NAME})", text)
        if m:
            name = _clean_name(re.split(r"['’]s\b", m.group("n"))[0])
            if name and not _bad_fund_name(name):
                return name, None
    return None, None


def _bad_fund_name(name: Optional[str]) -> bool:
    n = (name or "").strip()
    return not n or n.lower() in _FUND_JUNK_NAMES or _not_a_party(n) or _is_place_only(n)


def fund_raise_fix(deal: dict) -> Optional[dict]:
    """Corrections to a stored fund raise: padded names ("Aruwa Capital Exceeds Targeted", "VC Breega"), junk
    names recovered from the headline ("Million" -> "Enko Capital", "First" -> "BluePeak Private Capital Fund
    II"), an investor stored as the manager ("Proparco joins first close of DPI's ADP IV fund"), and a target
    size stored as money raised ("first close on Africa fund targeting $1bn"). {"excluded": ...} when no
    manager can be named at all."""
    headline = deal.get("headline") or ""
    target = deal.get("target") or ""
    out: dict = {}
    cleaned = re.sub(r"\s+Exceeds\s+Target(?:ed)?$", "", target)
    cleaned = re.sub(r"^(?:(?:African|Pan-African|[A-Z][a-z]+-based)\s+)?(?:VC|PE\s+firm|investor)\s+(?=[A-Z])", "", cleaned)
    if cleaned != target:
        out["target"] = target = cleaned
    name, lp = _fund_name_from_headline(headline)
    if lp and normalise_name(lp) == normalise_name(target) and name:
        out["target"] = name
        out["investors"] = list(dict.fromkeys([*(deal.get("investors") or []), lp]))
    elif _bad_fund_name(target):
        if not name:
            return {"excluded": "reclassified: a fund raise with no named manager"}
        out["target"] = name
    amount = deal.get("amount")
    tm = re.search(r"(?i)\b(?:targeting|target\s+of|targets|eyes|looks\s+to|nears)\s+(?P<a>[^,;|]{1,30})", headline)
    if amount and tm and any(abs(v - amount) <= max(1.0, amount * 0.01) and c == deal.get("currency")
                             for v, c in parse_amounts(tm.group("a"))):
        out.update({"amount": None, "amount_usd": None, "fund_target_usd": deal.get("amount_usd")})
    return out or None


_DEBT_INSTRUMENT_TARGET = re.compile(r"(?i)\b(?:bonds?|notes?|sukuk|eurobonds?)$")
_DEBT_ISSUER = re.compile(rf"(?i:\b(?:issued|listed|floated|launched|raised|arranged)\s+by\s+)(?:[A-Z][\w-]*['’]s\s+)?(?P<n>{NAME})")


def _debt_issuer(deal: dict, headline: str) -> Optional[str]:
    """The company that issued the bond a debt record names as its target, when the headline says so ("IFC Invests in
    ... First Gender Bond Listed by Tanzania's NMB Bank" is NMB Bank); None when the headline does not name one."""
    target = deal.get("target")
    if deal.get("deal_type") != "debt_financing" or not isinstance(target, str) or not _DEBT_INSTRUMENT_TARGET.search(target.strip()):
        return None
    m = _DEBT_ISSUER.search(headline)
    name, category = resolve_company(m.group("n").strip()) if m else (None, None)
    # A treasury, a ministry or a state issuing a bond is public finance, which the not-a-deal rules already exclude.
    if not name or category or quantifier_target(name) or not_a_deal(headline, name, "debt_financing"):
        return None
    return name


def _cleaned_target(target: str) -> Optional[str]:
    """The company inside a target the reviewed list holds as a phrase because of words around it ("Ajiraworks and
    Appoints Founder ..."): the cleaned name when it differs and itself passes the reviewed list; None otherwise."""
    cleaned = clean_company_name(target)
    # Only an "and appoints ..." or "and hires ..." clause cut off the end of the name counts. A word stripped from the
    # front ("Popular South African Fishin") or a trailing noun ("First Gender Bond" to "First Gender") leaves a
    # fragment, not a company.
    if not cleaned or not re.match(r"(?i)\s+and\s+(?:appoints?|hires?)\b", target[len(cleaned):] if target.startswith(cleaned) else ""):
        return None
    name, category = resolve_company(cleaned)
    return name if name and not category and not quantifier_target(name) else None


_COMPOUND_SPLIT = re.compile(r"\s+(?:and|et|&)\s+")


def _recovered_target(deal: dict, headline: str) -> Optional[dict]:
    """A real transaction behind a target the reviewed list rejects. Two companies bought or sold in one deal
    ("Distell and Namibia Breweries") keep the first as the target and the rest in also_targets; a company and a
    country ("DHL Cote d'Ivoire et Senegal") is one business and keeps its name; a headline the reviewed list names
    the company for ("target_from_headline") gives that company. Anything else stays excluded."""
    target = (deal.get("target") or "").strip()
    named = next((v for k, v in (_name_review().get("headline") or {}).items() if k in (headline or "").casefold()), None)
    if named:
        return {"target": named}
    if deal.get("deal_type") not in ("acquisition", "exit", "merger") or "," in target:
        return None
    parts = _COMPOUND_SPLIT.split(target, maxsplit=1)
    if len(parts) != 2:
        return None
    first, rest = parts[0].strip(), parts[1].strip()
    places = {normalise_name(c.name) for c in COUNTRIES} | {normalise_name(c) for c in _WORLD_COUNTRIES}
    if not first or not rest or normalise_name(first) in places or resolve_company(first)[1] or _is_named_lender(first):
        return None
    if normalise_name(rest) in places:
        return {"target": target}
    if resolve_company(rest)[1] or _is_named_lender(rest):
        return None
    return {"target": first, "also_targets": [rest]}


def reclassify(deal: dict) -> Optional[dict]:
    """What the current rules change in a stored record: {"excluded": reason}, or a corrected deal type for a
    bond, loan, listing or fund close stored as an equity round. None when the record stands."""
    headline = deal.get("headline") or ""
    if (foreign := unplaced_foreign_exclusion(deal)):
        return foreign
    # An investment opportunity is a solicitation, not a transaction: its subject is often a project, a sector or a
    # country ("Uganda woos Dangote to invest in oil refining"), which the company-name rules below would exclude.
    if is_investment_opportunity(deal):
        # Only the not-a-transaction checks of the review apply (commentary, guide, roundup, enthronement).
        from src.engines import deal_quality, opportunities
        reviewed = deal_quality.review(deal)
        if reviewed:
            return reviewed
        if isinstance(deal.get("target"), str):
            cleaned = opportunities.clean_subject(deal["target"], deal.get("soliciting_party"))
            if cleaned != deal["target"]:
                return {"target": cleaned}
        return None
    # Prose caught by a deal verb ("Don't Sell Your Votes", "He Acquires Porsche") is not a transaction; a
    # question word in front of a real party ("Why TGI Sold Chivita") is dropped and the record kept.
    parties_fix: dict = {}
    if deal.get("deal_type") == "fund_raise":
        fixed = fund_raise_fix(deal)
        if fixed and "excluded" in fixed:
            return fixed
        if fixed:
            deal = {**deal, **fixed}
            parties_fix.update(fixed)
    # A status phrase stored as the company ("Previously Identified"): the words describe a company, they name none.
    if isinstance(deal.get("target"), str):
        cut = _STATUS_CLAUSE.search(" " + deal["target"].strip())
        if cut and (not deal["target"].strip()[:max(cut.start() - 1, 0)].strip()
                    or set(normalise_name(deal["target"][:max(cut.start() - 1, 0)]).split()) <= _DESCRIPTIVE_WORDS):
            return {"excluded": "reclassified: a status phrase, not a named party"}
    # A quantifier or share phrase stored as the company ("Remaining Shares" in "Sanlam Completes Acquisition of Remaining
    # Shares in Santam"): the current extractor reads the real target from the headline; if it cannot, the record goes.
    if isinstance(deal.get("target"), str) and quantifier_target(deal["target"]):
        name = _share_object(headline)
        if not name:
            again = extract_deal(headline, "", published=deal.get("announced")) or {}
            name = again.get("target")
        if not name or quantifier_target(name) or normalise_name(name) == normalise_name(deal["target"]):
            return {"excluded": "reclassified: the target is a quantifier or a share description, not a company"}
        deal = {**deal, "target": name}
        parties_fix["target"] = name
    for role in ("buyer", "seller"):
        if isinstance(deal.get(role), str) and _SPA.search(deal[role]):
            deal = {**deal, role: _SPA.sub("S.P.A", deal[role])}
            parties_fix[role] = deal[role]
    if isinstance(deal.get("target"), str):
        fixed_target, drop = fix_target(deal["target"])
        if drop:
            return {"excluded": "reclassified: a clause or programme, not a named company"}
        if fixed_target != deal["target"]:
            deal = {**deal, "target": fixed_target}
            parties_fix["target"] = fixed_target
    # A figure stored as the company ("USD 180m"): a fund raise takes the manager the headline opens with
    # ("Kuramo Capital lands NGN 48B first close"); anything else cannot be recovered and is excluded.
    if isinstance(deal.get("target"), str) and _AMOUNT_AS_NAME.match(deal["target"].strip()):
        opener = re.match(rf"^\s*(?P<n>{NAME})\s+(?:lands|raises|secures|closes|reaches|hits|announces)\b", headline)
        name = _clean_name(opener.group("n")) if opener and deal.get("deal_type") == "fund_raise" else None
        if not name or _not_a_party(name):
            return {"excluded": "reclassified: a figure, not a named party"}
        deal = {**deal, "target": name}
        parties_fix["target"] = name
    if isinstance(deal.get("investors"), list) and any(isinstance(i, str) and _AMOUNT_AS_NAME.match(i.strip())
                                                       for i in deal["investors"]):
        deal = {**deal, "investors": [i for i in deal["investors"] if not _AMOUNT_AS_NAME.match(str(i).strip())]}
        parties_fix["investors"] = deal["investors"]
    from src.engines import deal_quality as _dq
    is_asset_deal = bool(_dq.asset_fix(deal))       # a licence, block, field, mine or project: kept, named as the asset
    if not is_asset_deal and isinstance(deal.get("target"), str) and deal["target"].strip() \
            and not deal["target"].lower().startswith("undisclosed"):
        cleaned, category = resolve_company(deal["target"])
        if category in ("people", "phrases_products_and_generic"):
            recovered = _recovered_target(deal, headline)
            if recovered:
                deal = {**deal, **recovered}
                parties_fix.update(recovered)
                cleaned, category = recovered["target"], None
        if category in ("people", "phrases_products_and_generic"):
            # A bond or note stored as the target ("First Gender Bond"): the headline names who issued it, and that
            # company is the borrower the record belongs to.
            issuer = _debt_issuer(deal, headline) or _cleaned_target(deal["target"])
            if not issuer:
                return {"excluded": f"reviewed: the target is not a company ({category.split('_')[0]})"}
            deal = {**deal, "target": issuer}
            parties_fix["target"] = issuer
            cleaned, category = issuer, None
        if category == "not_a_company":
            # The stored target is a slip, but the headline may still name the company ("Truecoco Ghana Secures $3.3M From
            # BII For Carbon Removal Project"): the current extractor's reading replaces it before the record is dropped.
            again = extract_deal(headline, "", published=deal.get("announced")) or {}
            name = again.get("target")
            if name and (name.lower().startswith("undisclosed") or is_company_name(name)) \
                    and normalise_name(name) != normalise_name(deal["target"]):
                deal = {**deal, "target": name}
                parties_fix["target"] = name
                cleaned = name
            else:
                return {"excluded": "reclassified: the target names no company (a place, a project, an asset or a sentence)"}
        if cleaned != deal["target"]:
            parties_fix["target"] = cleaned
            deal = {**deal, "target": cleaned}
    if deal.get("deal_type") == "equity_funding" and deal.get("target") \
            and all(normalise_name(i) == normalise_name(deal.get("buyer")) for i in deal.get("investors") or []) \
            and _OWN_USE_POWER.search(headline) \
            and (_ANONYMOUS_ASSET.match(str(deal["target"]).strip()) or owner_prefixed_asset(deal)):
        return {"excluded": "reclassified: power built for the buyer's own use, capital spending and not a financing"}
    if isinstance(deal.get("target"), str) and _PRAISE_PREFIX.match(deal["target"]) \
            and _PROJECT_NAME.search(_PRAISE_PREFIX.sub("", deal["target"])):
        parties_fix["target"] = _PRAISE_PREFIX.sub("", deal["target"])     # "Landmark 300MW Aysha Wind Farm"
        deal = {**deal, "target": parties_fix["target"]}
    if isinstance(deal.get("target"), str) and _CONTROL_OF.match(deal["target"]):
        parties_fix["target"] = _CONTROL_OF.sub("", deal["target"])          # "Full Control of De Beers"
        deal = {**deal, "target": parties_fix["target"]}
    for key in ("target", "buyer", "seller"):
        name = deal.get(key)
        if not isinstance(name, str):
            continue
        bare = re.sub(r"^(?:Why|How|When|Where)\s+(?=[A-Z])", "", name)
        if _not_a_party(bare) or (key == "target" and bare != name and _is_place(bare)):
            return {"excluded": "reclassified: a sentence, not a named party"}
        if bare != name:
            parties_fix[key] = bare
    if isinstance(deal.get("investors"), list) and (kept_investors := drop_investor_fragments(deal["investors"])) != deal["investors"]:
        deal = {**deal, "investors": kept_investors}
        parties_fix["investors"] = kept_investors
    if isinstance(deal.get("investors"), list) and any(isinstance(i, str) and _not_a_party(i) for i in deal["investors"]):
        return {"excluded": "reclassified: a sentence, not a named party"}
    # A figure from the company's history ("After channelling $397 million ...") stored as the deal's amount.
    if deal.get("amount") and (picked := deal_amount(headline)) and picked[1] == deal.get("currency") \
            and abs(picked[0] - deal["amount"]) >= 1 \
            and any(abs(v - deal["amount"]) < 1 and c == deal.get("currency") for v, c in parse_amounts(headline)):
        year = int(str(deal.get("announced") or "")[:4]) if str(deal.get("announced") or "")[:4].isdigit() else None
        parties_fix.update({"amount": picked[0], "amount_usd": to_usd(picked[0], picked[1], year)})
    # A thousand or a million out: "secures $ 3.2 billion facility" stored as 3.2 million. The headline's own figure,
    # in the same currency, decides; any other disagreement is left for a person.
    if deal.get("amount") and (picked := deal_amount(headline)) and picked[1] == deal.get("currency") \
            and picked[0] != deal["amount"] and any(abs(deal["amount"] * k - picked[0]) < 1 for k in (1e3, 1e6)):
        year = int(str(deal.get("announced") or "")[:4]) if str(deal.get("announced") or "")[:4].isdigit() else None
        parties_fix.update({"amount": picked[0], "amount_usd": to_usd(picked[0], picked[1], year)})
    # "TPG-backed Yoco secures ...": an existing shareholder stored as a participant. Funds keep their backers (LPs).
    if (bm := _BACKED_IN_HEADLINE.search(headline)) and isinstance(deal.get("investors"), list) \
            and deal.get("deal_type") != "fund_raise" and not _INVESTMENT_FIRM.search(deal.get("target") or ""):
        backers = {normalise_name(n) for n in _split_names(bm.group(1))}
        own = normalise_name(deal.get("target"))
        kept = [n for n in deal["investors"] if normalise_name(n) not in backers and normalise_name(n) != own]
        if kept != deal["investors"]:
            parties_fix["investors"] = kept
            parties_fix["existing_backers"] = [n for n in deal["investors"] if normalise_name(n) in backers]
    # Corrections to the parties, which leave the record in place.
    if deal.get("deal_type") in ("acquisition", "merger") and normalise_name(deal.get("buyer")) in _APPROVAL_WORDS:
        m = _APPROVED_BUYER.search(headline)
        parties_fix["buyer"] = _clean_name(m.group("subj")) if m else None
    if deal.get("deal_type") in ("acquisition", "merger") and isinstance(deal.get("buyer"), str) \
            and (stripped := strip_approval_tail(deal["buyer"])) != deal["buyer"]:
        parties_fix["buyer"] = stripped or None
    if isinstance(deal.get("investors"), list) and (rejoined := rejoin_compound_names(deal["investors"])) != deal["investors"]:
        parties_fix["investors"] = rejoined
    if isinstance(deal.get("lead_investors"), list) and \
            (rejoined := rejoin_compound_names(deal["lead_investors"])) != deal["lead_investors"]:
        parties_fix["lead_investors"] = rejoined
    if deal.get("currency") == "USD" and deal.get("amount") and (parsed := deal_amount(headline)):
        value, cur = parsed
        if cur != "USD" and abs(value - deal["amount"]) < 1:
            # Same figure, wrong currency ("$16.7 million CAD" stored as US dollars).
            year = int(str(deal.get("announced") or "")[:4]) if str(deal.get("announced") or "")[:4].isdigit() else None
            parties_fix.update({"currency": cur, "amount_usd": to_usd(value, cur, year)})
    if deal.get("deal_type") in ("equity_funding", "debt_financing") and (fix := beneficiary_target_fix(deal)):
        if "excluded" in fix:
            return fix
        parties_fix.update(fix)
    if deal.get("sector") == "oil_gas" and re.search(r"(?i)\bnon[- ]oil\b", headline) \
            and classify_sector(headline) != "oil_gas":
        parties_fix["sector"] = classify_sector(headline)
    if (fix := headline_sector_fix(deal)):
        parties_fix.update(fix)
        deal = {**deal, **fix}
    if (fix := project_country_fix(deal)):
        parties_fix.update(fix)
        deal = {**deal, **fix}
    if (reason := unnamed_pledge(deal)):
        return {"excluded": reason}
    if (reason := contract_award(deal)):
        return {"excluded": reason}
    if (fix := facility_not_fund(deal)):
        parties_fix.update(fix)
        deal = {**deal, **fix}
    if (fix := lender_target_fix(deal)):
        if "excluded" in fix:
            return fix
        parties_fix.update(fix)
        deal = {**deal, **fix}
    change = _reclassify_type(deal, headline)
    from src.engines import deal_quality
    q = deal_quality.review({**deal, **parties_fix, **(change or {})})
    if q and "excluded" in q:
        return q
    combined = {**parties_fix, **(change or {}), **(q or {})}
    field_view = {**deal, **combined}
    if (reason := capex_not_financing(field_view)):
        return {"excluded": reason}
    combined.update(field_fixes(field_view))
    # Last, because the asset name is completed above: an asset known only by its size is then named after its owner.
    if (named := name_anonymous_asset(combined.get("target", deal.get("target")), deal.get("buyer"))):
        combined["target"] = named
    return combined or None


# ── Field checks: borrower as its own buyer, amounts that are not the transaction, stage, capital spending ────────────

# "MTN Invests N4.55 Trillion Investment in Fixed Assets in Nigeria": a company's own capital spending is not a financing.
_CAPEX_HEADLINE = re.compile(r"(?i)\b(?:fixed\s+assets?|capital\s+(?:expenditure|spending)|capex)\b")
# A total over a period or a running tally ("IFC Grants $9.4bn Financing To Africa In 1yr"): not one transaction.
_AGGREGATE_AMOUNT = re.compile(
    r"(?i)\bin\s+(?:the\s+)?(?:last\s+|past\s+)?(?:1|one|a)[\s-]?(?:yr|year)\b"
    r"|\bover\s+the\s+(?:last|past)\s+\w+\s+years?\b"
    r"|\b(?:since\s+(?:19|20)\d\d|cumulative(?:ly)?|to\s+date|so\s+far|in\s+total|combined\s+total)\b"
    r"|\bhas\s+approved\b[^,]{0,40}\bin\s+(?:financing|funding)\b")
# "Mastercard to buy stake in MTN's $5.2B fintech business": the figure sizes the business, not the purchase.
_AMOUNT_SIZES_TARGET = re.compile(
    r"(?i)(?:'s|\u2019s|of)\s+(?:an?\s+)?(?:us)?[$\u20ac\u00a3]\s?[\d.,]+\s?(?:bn|b|billion|m|mn|million)\s+"
    r"(?:fintech|business|company|group|unit|arm|subsidiary|operations)\b")
# Words that put a deal in the future when no completion verb comes first in the headline.
_NOT_YET = re.compile(
    r"(?i)\b(?:set\s+to|poised\s+to|will|plans?\s+to|aims?\s+to|intends?\s+to|seeks?\s+to|expected\s+to|"
    r"on\s+track\s+to|to\s+be)\s+(?:[\w-]+\s+){0,2}?(?:complete|finali[sz]e|conclude|close|acquire|buy|raise|sell|list|"
    r"cross-?list|dual-?list|take\s*over(?!\s+as\b)|merge|invest)\b")


def capex_not_financing(deal: dict) -> Optional[str]:
    """An exclusion reason for a company reported as investing in its own fixed assets, else None."""
    headline = deal.get("headline") or ""
    target = deal.get("target")
    if deal.get("deal_type") != "equity_funding" or not isinstance(target, str) or not target.strip():
        return None
    if not _CAPEX_HEADLINE.search(headline):
        return None
    opener = re.match(rf"\s*{re.escape(target.strip())}\b", headline, re.IGNORECASE)
    if opener and re.search(r"(?i)\binvests?\b", headline):
        return "reclassified: the company's own capital spending, not a financing"
    return None


def restored_bang_buyer(deal: dict) -> Optional[str]:
    """The buyer's full name when the headline spells it with an exclamation mark ("Yum! Brands") and the stored buyer
    is only the part after it ("Brands"). None otherwise."""
    buyer = (deal.get("buyer") or "").strip()
    if not buyer or "!" in buyer:
        return None
    m = re.search(r"\b([A-Z][\w&'\u2019.-]*!\s+" + re.escape(buyer) + r")\b", deal.get("headline") or "")
    return " ".join(m.group(1).split()) if m else None


_AMOUNT_IS_VALUATION = re.compile(r"(?i)(?:\d[\d.,]*\s?(?:[mbk]n?|million|billion|thousand|trillion)?\s*valuation\b|"
                                  r"\b(?:valuation|valued)\s+(?:of|at)\s+\W?\s*\d)")


def field_fixes(deal: dict) -> dict:
    """Corrections to the buyer, investors, amount and stage that the stored record gets wrong."""
    fix: dict = {}
    headline = deal.get("headline") or ""
    target_key = normalise_name(deal.get("target"))
    # A raise or loan lists the borrower as its own buyer or investor: only the lender or investor belongs there.
    if deal.get("deal_type") in ("equity_funding", "debt_financing", "fund_raise") and target_key:
        if normalise_name(deal.get("buyer")) == target_key:
            fix["buyer"] = None
        if any(normalise_name(i) == target_key for i in deal.get("investors") or []):
            fix["investors"] = [i for i in deal["investors"] if normalise_name(i) != target_key]
    # A company name with an exclamation mark ("Yum! Brands") is cut by the name reader to its last word.
    bang = restored_bang_buyer(deal)
    if bang:
        fix["buyer"] = bang
        if any(normalise_name(i) == normalise_name(deal.get("buyer")) for i in deal.get("investors") or []):
            fix["investors"] = [bang if normalise_name(i) == normalise_name(deal.get("buyer")) else i for i in deal["investors"]]
    # "Gold Fields acquires stake in Asanko": the buyer is not the company bought. The headline names the object, else
    # it is described and stays unnamed ("Undisclosed african payment firm").
    if deal.get("deal_type") in ("acquisition", "exit") and target_key and normalise_name(deal.get("buyer")) == target_key:
        named = _share_object(headline)
        if not named:
            m = re.search(r"(?i)\bsells?\s+(?P<x>[^,]{4,60}?)\s+to\s", headline) \
                or re.search(r"(?i)\bstake\s+in\s+(?P<x>[\w '\u2019-]{3,40})$", headline)
            if m:
                named = "Undisclosed " + " ".join(m.group("x").split()[:5]).lower()
        if named and normalise_name(named) != target_key:
            fix["target"] = named
            if normalise_name(deal.get("asset")) == target_key:
                fix.update({"asset": None, "asset_type": None})
    # An amount that sizes the whole business, the valuation or a running total is not what changed hands.
    has_amount = deal.get("amount") is not None or deal.get("amount_usd") is not None
    valuation = deal.get("reported_valuation_usd")
    if has_amount and (_AGGREGATE_AMOUNT.search(headline) or _AMOUNT_SIZES_TARGET.search(headline)
                       or (valuation and deal.get("amount_usd") and float(valuation) == float(deal["amount_usd"]))):
        fix.update({"amount": None, "amount_usd": None, "implied_valuation_usd": None})
    if not any(k in fix for k in ("amount", "amount_usd")) and "amount" in deal and deal.get("amount_usd") is None and deal.get("amount") is None \
            and deal.get("deal_type") in ("equity_funding", "debt_financing", "acquisition", "exit", "merger") \
            and not _AGGREGATE_AMOUNT.search(headline) and not _AMOUNT_SIZES_TARGET.search(headline) \
            and not _AMOUNT_IS_VALUATION.search(headline):
        picked = deal_amount(headline)
        if picked and picked[0] <= _MAX_DEAL_USD and picked[1] in _CURRENCY_CODES:
            year = int(str(deal.get("announced") or "")[:4] or 0) or None
            usd = to_usd(picked[0], picked[1], year)
            if usd and usd <= _MAX_DEAL_USD:
                fix.update({"amount": picked[0], "currency": picked[1], "amount_usd": usd})
    if deal.get("deal_type") == "debt_financing" and not deal.get("buyer") and not (deal.get("investors") or []):
        if (lender := headline_lender(deal)):
            fix.update({"buyer": lender, "investors": [lender]})
    # "Set to complete", "aims to raise": a plan, whatever the stored stage says.
    if deal.get("stage") == "completed":
        later = _NOT_YET.search(headline)
        if later and not _COMPLETED.search(headline[:later.start()]):
            fix["stage"] = "announced"
    return fix


_REVIEWED_MECHANICAL = ("buyer", "investors", "stage")
_REVIEWED_AMOUNTS = ("amount", "amount_usd", "implied_valuation_usd")


def reviewed_field_fixes(deal: dict) -> dict:
    """The mechanical corrections (a borrower stored as its own buyer, a plan marked completed, an amount that is a
    valuation or a total) that apply to a reviewed record, so a later rule is not blocked by an old review. Only
    fields the reviewer did not touch (the keys of review_previous) change, an amount is only cleared and never
    restored, and a record the owner corrected by hand (reviewed_by owner) is left exactly as the owner set it."""
    if deal.get("reviewed_by") == "owner":
        return {}
    touched = set((deal.get("review_previous") or {}).keys())
    fix = field_fixes(deal)
    out = {k: v for k, v in fix.items() if k in _REVIEWED_MECHANICAL and k not in touched and deal.get(k) != v}
    if not touched & set(_REVIEWED_AMOUNTS):
        out.update({k: None for k in _REVIEWED_AMOUNTS if k in fix and fix[k] is None and deal.get(k) is not None})
    return out


_LENDER_FROM = re.compile(rf"(?i:\b(?:from|by|with)\s+|\bde\s+la\s+part\s+d(?:e\s+|['\u2019])|\baupr[\u00e8e]s\s+d(?:e\s+|['\u2019])|"
                          rf"\bde\s+(?:la\s+|l['\u2019]))(?P<l>{NAME})")
_LENDER_BEFORE_INSTRUMENT = re.compile(rf"(?P<l>{NAME})\s+(?i:loan|facility|credit\s+line|guarantee|financing|prêt)\b")
_LENDER_WORDS = {"bank", "banque", "finance", "fund", "bancorp", "afrique"}


def headline_lender(deal: dict) -> Optional[str]:
    """The lender a loan headline names ("... facility from Afreximbank", "Guicopres Guinea gets EUR 50 million Afreximbank
    facility"): a known development lender, or a name ending in bank, finance or fund after "from". None otherwise,
    and never the borrower itself. A bond or commercial paper has no single lender, so it is left alone."""
    headline = deal.get("headline") or ""
    if re.search(r"(?i)\b(?:bond|notes?|commercial\s+paper|sukuk|obligataire|\u00e9mission)\b", headline):
        return None
    target = normalise_name(deal.get("target"))
    for pattern, strict in ((_LENDER_FROM, False), (_LENDER_BEFORE_INSTRUMENT, True)):
        for m in pattern.finditer(headline):
            name = m.group("l").strip(" ,.;:")
            if not name or normalise_name(name) == target:
                continue
            if _is_named_lender(name) or (not strict and name.split()[-1].lower() in _LENDER_WORDS):
                return name
    return None


_SECTOR_REVIEW_FILE = Path(__file__).resolve().parents[1] / "data" / "deal_sector_review.json"


@lru_cache(maxsize=1)
def _sector_review_file() -> dict:
    try:
        data = json.loads(_SECTOR_REVIEW_FILE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def _sector_review() -> dict[str, str]:
    """Sectors a reviewer read from record headlines, keyed by the first 10 characters of the deal id."""
    valid = {name for name, _ in SECTORS}
    return {k: v for k, v in (_sector_review_file().get("sectors") or {}).items() if v in valid}


def _sector_not_applicable() -> dict[str, str]:
    """Records that are no operating company's transaction, so a sector does not apply: id prefix to the reason."""
    return {k: v for k, v in (_sector_review_file().get("not_applicable") or {}).items() if isinstance(v, str)}


def inherit_sectors(rows: list[dict]) -> list[dict]:
    """Records with no sector take the one every other record of the same target company carries, when those agree,
    or else the one the headline names. The result is a copy marked `sector_basis`; stored records are not changed.
    A buyer's other deals describe other targets, so only the target is matched, and a name too short to be specific
    is not."""
    seen: dict[str, set] = {}
    for d in rows:
        name = str(d.get("target") or "").strip().lower()
        if d.get("sector") and len(name) >= 4:
            seen.setdefault(name, set()).add(d["sector"])
    out = []
    for d in rows:
        name = str(d.get("target") or "").strip().lower()
        sectors = seen.get(name)
        if not d.get("sector") and d.get("deal_type") != "fund_raise":
            key = str(d.get("id") or "")[:10]
            reviewed = _sector_review().get(key)
            if reviewed:
                d = {**d, "sector": reviewed, "sector_basis": "reviewed from its headline"}
            elif key in _sector_not_applicable():
                d = {**d, "sector_na": _sector_not_applicable()[key]}
            elif sectors and len(sectors) == 1:
                d = {**d, "sector": next(iter(sectors)), "sector_basis": "taken from the same company's other records"}
            elif (read := classify_sector(d.get("headline") or "")):
                d = {**d, "sector": read, "sector_basis": "read from its headline by a rule"}
        out.append(d)
    return out


def headline_sector_fix(deal: dict) -> Optional[dict]:
    """An energy or infrastructure record whose headline never mentions the sector took it from the article body
    (a payments round filed under "infrastructure", a vehicle credit line under "energy"). The headline's own
    reading replaces it, or clears it when the headline names none."""
    sector = deal.get("sector")
    headline = deal.get("headline") or ""
    if sector not in ("energy", "infrastructure") or not headline:
        return None
    own = dict(SECTORS_RE).get(sector)
    if own is not None and own.search(_DIGITAL_INFRASTRUCTURE.sub(r"\1", headline)):
        return None
    return {"sector": classify_sector(headline)}


_OWNER_DESCRIPTOR = re.compile(r"(?i)\b(?:billionaire|tycoon|businessman|businesswoman|entrepreneur|mogul)\b")


# The Lobito Corridor runs through Angola, the DRC and Zambia. A record for it filed under any other country is a
# misplacement ("US-backed Lobito Corridor project set for construction as AFC secures $753m" stored in Nigeria).
_LOBITO_COUNTRIES = {"AO", "CD", "ZM"}


def project_country_fix(deal: dict) -> Optional[dict]:
    """A deal placed in its owner's home country ("Madagascar billionaire Hassanein Hiridjee's AXIAN secures $34 million
    for four Benin solar plants" stored in Madagascar). When the only country the headline gives before an owner
    descriptor is the stored one, and the words after it name a different African country, the project is there."""
    headline = deal.get("headline") or ""
    country = deal.get("country")
    if country and country not in _LOBITO_COUNTRIES and re.search(r"(?i)\blobito\s+corridor\b", headline):
        return {"country": "AO"}
    m = _OWNER_DESCRIPTOR.search(headline)
    if not country or not m:
        return None
    owner = {c.iso2 for c in countries_in_text(headline[:m.start()])}
    project = [c.iso2 for c in countries_in_text(headline[m.end():])]
    if country not in owner or not project or country in project:
        return None
    fix: dict = {"country": project[0]}
    if isinstance(deal.get("countries"), list):
        fix["countries"] = [project[0] if c == country else c for c in deal["countries"]]
    return fix


_CONTRACT_WON = re.compile(r"(?i)\b(?:lands?|wins?|bags?|awarded|secures?)\b[^.;]{0,60}\bcontract\b")
_FINANCING_WORDS = re.compile(r"(?i)\b(?:loan|loans|facility|financing|finance|funding|funds?|raises?|bond|equity|stake|"
                              r"investment|invests?|credit|debt|notes?|capital|grant)\b")


def contract_award(deal: dict) -> Optional[str]:
    """A services or supply contract won by a contractor ("Perenti bags $1b gold mining contract", "ADES lands $48M
    Nigeria contract for rig") is revenue for the contractor, not capital raised. A headline that also names a loan,
    facility, funding or stake is left alone."""
    headline = deal.get("headline") or ""
    if _CONTRACT_WON.search(headline) and not _FINANCING_WORDS.search(headline):
        return "reclassified: a contract award, not a financing transaction"
    return None


def unnamed_pledge(deal: dict) -> Optional[str]:
    """An unnamed target at $1bn or more ("Dangote invests $2.5B in Namibia's energy business") is a pledge or a
    programme: no company can be checked, so it is not counted as a transaction."""
    target = deal.get("target")
    usd = deal.get("amount_usd")
    if isinstance(target, str) and re.match(r"(?i)^(?:an?\s+)?(?:undisclosed|unnamed|unidentified)\b", target.strip()) \
            and isinstance(usd, (int, float)) and usd >= 1_000_000_000:
        return "reclassified: an unnamed target at $1bn or more, a pledge and not a verifiable transaction"
    return None


# The extractor sometimes captures the lender as the target of a loan ("UBA Gets $150m Trade Finance Facility From
# Afreximbank" stored with target "Afreximbank"). The borrower is named in the headline, in one of a few fixed shapes.
_LENDER_NAMES_RAW = ("Afreximbank", "AfDB", "African Development Bank", "AFC", "Africa Finance Corporation",
                                          "Africa Finance Corp", "IFC", "EBRD", "EIB", "European Investment Bank", "World Bank",
                                          "IMF", "BADEA", "IsDB", "Islamic Development Bank", "OPIC", "DFC", "BII", "Proparco",
                                          "FMO", "DEG", "KfW", "TDB", "Trade and Development Bank", "ALCB Fund",
                                          "IFC Africa", "AFD", "NDB", "New Development Bank", "Agence Francaise de Developpement",
                                          "French Development Agency")
_LOAN_VERB = re.compile(r"(?i)\b(?:gets?|secures?|signs?|closes?|obtains?|lands?|nets?|receives?|achieves?|extends?|"
                        r"provides?|agrees?|wins?)\b")
_INFINITIVE_VERBS = {"boost", "support", "fund", "finance", "expand", "enable", "help", "build", "drive", "promote",
                     "strengthen", "bolster", "back", "power", "accelerate", "scale", "unlock", "improve", "develop",
                     "empower", "increase", "advance", "bridge", "complete", "upgrade", "refinance", "purchase", "acquire"}
_PREFIX_STOP = {"with", "to", "working", "for", "from", "by", "in", "on", "as", "at"}
_BORROWER_AFTER = (
    re.compile(rf"\b(?i:loan|facility|financing|credit|guarantee)(?i:\s+agreement)?\s+(?i:to)\s+(?P<b>{NAME})(?=\s+(?:for|to|in|on)\b|[,.|]|$)"),
    re.compile(rf"\b(?i:loan|facility|financing|credit)\s+(?i:for)\s+(?P<b>{NAME})['’]s?(?=\s)"),
    re.compile(rf"\b(?i:issued|raised)\s+(?i:by)\s+(?P<b>{NAME})"),
)


_GOVERNMENT_BORROWER = re.compile(r"(?i)\b(?:loan|facility|financing|credit|guarantee)\b[^.|]{0,40}?\b(?:with|to)\s+(?:the\s+)?"
                                  r"(?:government|govt|ministry\s+of\s+finance|national\s+treasury|republic\s+of)\b")


def _is_named_lender(name: str) -> bool:
    lenders = {normalise_name(n) for n in _LENDER_NAMES_RAW}
    n = normalise_name(re.sub(r"(?i)^(?:the\s+|l['’]\s*|le\s+|la\s+)", "", name.strip()))
    return n in lenders


def lender_target_fix(deal: dict) -> Optional[dict]:
    """A debt record whose target is only lenders gets the borrower the headline names: the party in front of the
    verb that is not a lender ("UBA, DEG sign a $50m term loan" is UBA's), the party after "loan to", "facility for"
    or "issued by". A government borrower ("Rwanda, BADEA sign") is public finance and is excluded. A lender that is
    itself the borrower ("Africa Finance Corp raises a $2bn loan") keeps its place, and nothing changes when the
    headline names no borrower."""
    target = deal.get("target")
    headline = deal.get("headline") or ""
    if deal.get("deal_type") != "debt_financing" or not isinstance(target, str) or not target.strip():
        return None
    parts = [p for p in re.split(r"\s*(?:,|&|\band\b)\s*", target.strip()) if p]
    if not parts or not all(_is_named_lender(p) for p in parts):
        return None
    borrower: Optional[str] = None
    for pattern in _BORROWER_AFTER:
        m = pattern.search(headline)
        if m:
            b = re.split(r"\s+(?:for|to|in|on|of)\s+", m.group("b"))[0]
            if b.split()[0].lower() in _INFINITIVE_VERBS or b.lower() in {c.name.lower() for c in COUNTRIES}:
                continue                         # "a facility to Boost Renewable Energy": a purpose, not a borrower
            if _is_named_lender(b):
                return None                     # a lender is the borrower ("a loan to Afreximbank"): nothing to correct
            borrower = b.strip()
            break
    if borrower is None and (verb := _LOAN_VERB.search(headline)):
        prefix = headline[:verb.start()].strip()
        names = [n for n in re.split(r"\s*(?:,|&|\band\b)\s*", prefix) if n]
        if names and all(0 < len(n.split()) <= 5 and not (set(n.lower().split()) & _PREFIX_STOP) for n in names):
            others = [n for n in names if not _is_named_lender(n)]
            if len(others) == 1:
                borrower = others[0]
            elif not others and len(names) == 1 and normalise_name(names[0]) not in {normalise_name(p) for p in parts}:
                borrower = names[0]          # the lender is the borrower: "Afreximbank signs a loan with KfW"
    if not borrower and _GOVERNMENT_BORROWER.search(headline):
        # "NDB signs USD 200 million loan with government to support water infrastructure": the lender is the whole
        # target and the borrower is an unnamed government, so there is no company to record.
        return {"excluded": "reclassified: the borrower is a government, not a company: public finance"}
    if not borrower:
        # "AfDB signs R82bn loan to ease Africa's fertiliser crisis": a lender's programme, with no borrower named.
        if re.search(r"(?i)\b(?:loan|facility|financing|credit)\s+to\s+(?:" + "|".join(sorted(_INFINITIVE_VERBS | {"ease", "fix", "tackle", "address", "cut", "reduce", "deliver", "close", "bring", "make", "keep", "revive", "modernise", "modernize", "renew", "ensure"})) + r")\b", headline):
            return {"excluded": "reclassified: a lender's loan with no named borrower, not a company transaction"}
        return None
    if borrower.lower() in {c.name.lower() for c in COUNTRIES} or borrower.lower() in _WORLD_COUNTRIES:
        return {"excluded": "reclassified: the borrower is a government, not a company: public finance"}
    return {"target": borrower}


# "raises $18M, opens an office in London and facility in Ghana": a building, not a loan.
_PHYSICAL_FACILITY = re.compile(r"(?i)\b(?:and|in|a|an|its|new|manufacturing|production|assembly|processing|storage|"
                                r"office|factory|plant)\s+(?:(?!(?:credit|loan|term|revolving|debt|bridge|overdraft|working|trade|financing|lending|"
                                r"guarantee|syndicated|standby|senior|mezzanine|green|ifc|afdb|eib)\b)[\w-]+\s+){0,2}?(?:facility|facilities)\b")
_ROUND_WORDS = re.compile(r"(?i)\b(?:seed|pre-?seed|series\s+[a-z]|pre-?series|equity|venture|funding\s+round|round)\b")


def _equity_round_typed_as_debt(deal: dict, headline: str) -> bool:
    """A record stored as debt whose headline reports a round and names no loan, bond or credit: the only debt word was a
    physical facility ("opens an office in London and facility in Ghana"), or the round label says equity."""
    if deal.get("deal_type") != "debt_financing" or not headline:
        return False
    stripped = _PHYSICAL_FACILITY.sub(" ", headline)
    if _DEBT_WORDS.search(stripped) or re.search(r"(?i)\b(?:credit|lend\w*|borrow\w*|debt|loan|notes?|bond)\b", stripped):
        return False
    return bool(_ROUND_WORDS.search(stripped) or (deal.get("round") and _ROUND_WORDS.search(str(deal.get("round"))))
                or stripped != headline)


_DEBT_ONLY_LENDERS = {"symbiotics", "africa go green fund", "african local currency bond fund"}
_EQUITY_WORDS = re.compile(r"(?i)\b(?:equity|stakes?|shares?|seed|pre-?seed|series\s+[a-z]|pre-?series|valuation|acquir\w+|"
                           r"convertible|ipo|listing|co-?invest\w*)\b")


def _debt_only_lender_backs(deal: dict, headline: str) -> bool:
    """A lender that only lends (Symbiotics, the Africa Go Green Fund) "backs" a company with a figure: that is a debt
    facility, not an equity round, unless the headline names equity, a stake or a round."""
    if _EQUITY_WORDS.search(headline or ""):
        return False
    backers = [deal.get("buyer"), *(deal.get("investors") or [])]
    names = {normalise_name(n) for n in backers if isinstance(n, str) and n.strip()}
    return bool(names) and names <= _DEBT_ONLY_LENDERS


# Institutions that lend almost without exception: a figure "from" or "by" one of them with no equity wording is a
# loan or a trade facility (NNPC "gets $1bn from Afreximbank", "OPIC injects $200M"). IFC, BII and Proparco are left
# out because they often take equity.
_LENDING_INSTITUTION = re.compile(r"(?i)\b(?:afreximbank|african\s+export[- ]import\s+bank|badea|opic|"
                                  r"islamic\s+development\s+bank|isdb|african\s+development\s+bank|afdb|"
                                  r"european\s+investment\s+bank|eib)\b")
_NOT_LENDING_VERB = re.compile(r"(?i)\b(?:invest\w*|fund\b|funds\b|fundraise|acquir\w+|buys?|bought|takes?\s+over|"
                               r"vc|venture|start-?ups?|pre-?seed)\b")
# The headline must also say how the money arrives: "from", a loan, a facility, an injection, trade or export finance.
# "AfDB backs Hyphen with $10M" is left as the extractor typed it, because it may be a grant or an equity ticket.
_LENDING_FACILITY_WORDS = re.compile(r"(?i)\b(?:from|loans?|facility|facilities|credit|financing|finance|inject\w*|"
                                     r"trade|export|pre-?export|guarantee|line)\b")
_VC_BACKED_BY_LENDER = re.compile(r"(?i)\b(?:vc|venture(?:\s+capital)?|start-?ups?)\b")


def _lending_institution_funds(headline: str) -> bool:
    """An "equity" record whose headline names a lending institution, says how the money arrives and names no equity
    wording is a loan."""
    h = headline or ""
    return (bool(_LENDING_INSTITUTION.search(h)) and bool(_LENDING_FACILITY_WORDS.search(h))
            and not _EQUITY_WORDS.search(h) and not _NOT_LENDING_VERB.search(h))


_FUND_BACKING = re.compile(r"(?i)\b(?:backs?|anchors?|commits?|invests?|invested)\b[^.;:]{0,70}?(?:\$|us\$|€|£)?\s?\d[\d.,]*\s?"
                           r"(?:bn|m|mn|billion|million)\s+(?:[\w-]+\s+){0,3}?fund\b(?!-)")


def _backer_commits_to_a_fund(headline: str) -> bool:
    """"BII backs Allianz $1bn blended finance fund": money committed to a fund, not an operating company's round."""
    return bool(_FUND_BACKING.search(headline or ""))


_DEBT_INSTRUMENT_QUOTE = re.compile(r"(?i)\b(?:loans?|bond|facility|commercial\s+paper|debt\s+(?:financing|facility|package|issue))\b")
_STALE_QUOTE = re.compile(r"(?i)\b(?:follows?|following|previously|earlier|last\s+year|announced\s+in|convertible|"
                          r"in\s+(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)\w*\s+20\d\d)\b")
_ROUND_WORDING = re.compile(r"(?i)\b(?:rights\s+issue|share\s+offer\w*|public\s+offer\w*|placement|tier\s+i\b|investors|"
                            r"led\s+by|backed\s+by|series)\b")


def _article_shows_debt(deal: dict, headline: str) -> bool:
    """An equity record whose own article describes a loan, bond or facility for this company, with no equity round
    and no round wording in the headline. The evidence is the confirmation pass's quoted sentence, which must name the
    company, use an instrument word and not describe an earlier or convertible deal."""
    if deal.get("deal_type") != "equity_funding":
        return False
    seen = deal.get("confirmation") or {}
    if seen.get("status") != "conflict":
        return False
    flags = seen.get("flags") or []
    if any(f.get("check") in ("split_round", "mixed_round") for f in flags):
        return False
    quote = next((f.get("quote") or "" for f in flags if f.get("check") == "article_describes_debt"), "")
    if not quote or not _DEBT_INSTRUMENT_QUOTE.search(quote) or _STALE_QUOTE.search(quote):
        return False
    if _EQUITY_WORDS.search(headline or "") or _ROUND_WORDING.search(headline or ""):
        return False
    words = [w for w in normalise_name(deal.get("target")).split() if len(w) >= 3]
    return bool(words) and re.search(rf"(?<![a-z0-9]){re.escape(words[0])}", quote.lower()) is not None


def _lender_commits_to_a_vc_fund(deal: dict, headline: str) -> bool:
    """A lending institution that "nets" or "backs" a venture capital house with no loan wording commits to its fund:
    "Breega nets $8.5m from AfDB as the bank ramps up its VC appetite" is a fund close, not a loan."""
    h = headline or ""
    return (deal.get("deal_type") == "debt_financing" and bool(_LENDING_INSTITUTION.search(h))
            and bool(_VC_BACKED_BY_LENDER.search(h)) and not _DEBT_WORDS.search(h)
            and not re.search(r"(?i)\b(?:loans?|credit|debt|facility|bond|notes?|borrow\w*)\b", h))


_BACKING_VERB = re.compile(r"(?i)\b(?:backs?|backed|backing|commits?|committed|invests?|invested)\b")
_ACQUISITION_WORDS = re.compile(r"(?i)\b(?:acquir\w+|buys?|bought|takeover|stake|majority|minority|merger|merges)\b")


def _lp_backs_a_fund_manager(deal: dict, headline: str) -> bool:
    """A development lender, multilateral, pension or sovereign fund that "backs" a private-equity or venture
    manager from the registry ("EBRD backs Helios with $75 million") commits capital to the manager's fund; it
    does not fund an operating company's round. The manager is the target only because the headline names no fund."""
    if not _BACKING_VERB.search(headline) or _ACQUISITION_WORDS.search(headline):
        return False
    from src.engines import investors
    manager = investors.registry_entry(str(deal.get("target") or ""))
    if not manager or manager.kind not in ("private_equity", "venture_capital"):
        return False
    backers = [deal.get("buyer"), *(deal.get("investors") or [])]
    for name in backers:
        entry = investors.registry_entry(str(name or ""))
        if entry and entry.kind in ("dfi", "multilateral", "pension", "sovereign") and entry.name != manager.name:
            return True
    return False


def _without_borrowed_investors(deal: dict) -> dict:
    """Investors that another report of the round supplied describe an equity round. A record the rules now read as
    debt does not keep them ("Sycamore Raises N6.89bn via CP" listed Coatue, who backed an earlier equity round)."""
    checked = deal.get("parties_checked") or {}
    if checked.get("via") != "other_coverage" or not (deal.get("investors") or deal.get("lead_investors")):
        return {}
    return {"investors": [], "lead_investors": [], "investor_evidence": []}


_LOAN_RECEIVED = re.compile(r"(?i)\b(?:receives?|secures?|lands?|gets?|obtains?|raises?)\b[^.;]{0,40}\b(?:loan|credit\s+facility|term\s+facility)\b")
_TAKEOVER_WORDS = re.compile(r"(?i)\b(?:acquir\w*|buys?|bought|stake|takeover|take\s+over|merg\w*|purchase\w*|divest\w*|sells?)\b")


def _reclassify_type(deal: dict, headline: str) -> Optional[dict]:
    if reason := not_a_deal(headline, deal.get("target"), deal.get("deal_type")):
        return {"excluded": f"reclassified: {reason}"}
    if deal.get("deal_type") == "debt_financing" and _DFI_OWN_FUNDING.search(headline):
        return {"excluded": "reclassified: public or institutional finance, not a company transaction"}
    if deal.get("deal_type") == "debt_financing" and _equity_round_typed_as_debt(deal, headline):
        return {"deal_type": "equity_funding"}
    if deal.get("deal_type") == "equity_funding" and _debt_only_lender_backs(deal, headline):
        return {"deal_type": "debt_financing", "round": None, **_without_borrowed_investors(deal)}
    if deal.get("deal_type") == "equity_funding" and _lp_backs_a_fund_manager(deal, headline):
        return {"deal_type": "fund_raise", "round": None}
    if _lender_commits_to_a_vc_fund(deal, headline):
        return {"deal_type": "fund_raise", "round": None, **_without_borrowed_investors(deal)}
    if deal.get("deal_type") == "equity_funding" and _backer_commits_to_a_fund(headline):
        return {"deal_type": "fund_raise", "round": None}
    if _article_shows_debt(deal, headline):
        return {"deal_type": "debt_financing", "round": None, "confirmation": {}, **_without_borrowed_investors(deal)}
    if deal.get("deal_type") == "equity_funding" and _lending_institution_funds(headline):
        return {"deal_type": "debt_financing", "round": None, **_without_borrowed_investors(deal)}
    if deal.get("deal_type") == "equity_funding" and (kind := round_kind(headline)):
        if kind == "public":
            return {"excluded": "reclassified: public or institutional finance, not a company transaction"}
        return {"deal_type": kind, "round": None, **(_without_borrowed_investors(deal) if kind == "debt_financing" else {})}
    if deal.get("deal_type") == "debt_financing" and round_kind(headline) == "debt_financing":
        return _without_borrowed_investors(deal) or None        # retyped earlier, with its borrowed investors left on
    if deal.get("deal_type") in ("acquisition", "merger") and _LOAN_RECEIVED.search(headline or "") \
            and not _TAKEOVER_WORDS.search(headline or ""):
        return {"deal_type": "debt_financing", **_without_borrowed_investors(deal)}   # "receives $20m loan", stored as a purchase
    return None


def round_kind(headline: str) -> Optional[str]:
    """What an "equity round" headline really reports, when it is not one: "debt_financing", "ipo", "fund_raise",
    or "public" (sovereign or public finance, not a company transaction). None for a genuine round."""
    for kind, pattern in _NOT_A_ROUND:
        if pattern.search(headline or "") and not (kind == "ipo" and _PRE_IPO.search(headline or "")):
            return kind
    return None


def normalise_name(name: Optional[str]) -> str:
    if not name:
        return ""
    s = unicodedata.normalize("NFKD", name.replace("’", "'")).encode("ascii", "ignore").decode().lower()
    s = _STOP_TAIL.sub("", s)
    s = re.sub(r"\b(ltd|limited|plc|inc|sa|holdings?|group|company|corp(oration)?)\b\.?", "", s)
    return re.sub(r"[^a-z0-9]+", " ", s).strip()


# ── Deal patterns ─────────────────────────────────────────────────────────────
# Each: (deal_type, compiled pattern). Named groups: subj (the actor), obj (the counterparty).
_AUX = (r"(?:\s+(?:has|have|will|is|are|to|set\s+to|agrees?\s+to|agreed\s+to|moves?\s+to|plans?\s+to|in\s+talks\s+to|"
        r"aims?\s+to|looks?\s+to|hopes?\s+to|wants?\s+to|seeks?\s+to|targets?\s+to|is\s+considering|considers|mulls|"
        r"weighs|(?:wins?|gets?|receives?|secures?|obtains?)\s+(?:\S+\s+){0,2}?(?:approval|nod|clearance|green\s*light|go-ahead)\s+to))*")
_STAKE_IN = (r"(?:(?:an?\s+|the\s+)?(?:\S+\s+){0,3}?(?i:stake|interest|shareholding|holding|shares|equity)\s+in\s+"
             r"|(?:up\s+to\s+|about\s+|nearly\s+|around\s+|almost\s+|over\s+)?\d{1,3}(?:[.,]\d+)?\s?%\s+"
             r"(?:of\s+|da\s+|do\s+|de\s+|du\s+|des\s+|in\s+))")

# Verbs, auxiliaries and prepositions are lowercased before matching, so Title Case
# headlines ("Zenith Bank Completes Acquisition Of Paramount Bank") parse like
# sentence case while company names keep their capitals.
_LOWER_WORDS = set("""
acquire acquires acquired acquiring buy buys bought buying snaps snap takes take took purchase purchases purchased
merge merges merged merging complete completes completed finalise finalises finalised finalize finalizes finalized
closes closed conclude concludes concluded announce announces announced sell sells sold selling divest divests
divested offload offloads offloaded dispose disposes exit exits exited raise raises raised raising secure secures
secured bag bags bagged lands landed nets netted get gets got snags attracts receive receives received lead leads
led co-lead co-leads co-led anchors anchored invest invests invested investing inject injects injected commit
commits committed backs backed lend lends lent extend extends extended provide provides provided approve approves
approved grant grants granted arrange arranges arranged sign signs signed disburse disburses disbursed obtain
obtains obtained issue issues issued lists listed debut debuts debuted files launch launches launched prices priced
reach reaches reached holds hits forms create creates increases ups enters agree agrees agreed moves plans set
has have will is are was were to of in into for from with by on at as after a an its their stake stakes interest
shareholding majority minority controlling significant strategic acquisition purchase takeover buyout round
funding financing loan facility close up over talks discloses proposed enters seeks seek exiting
calls call urges says wants targets eyes launched aims aim looks hopes achieves achieved attains wins win gets
across among
considering considers mulls weighs approval nod clearance
investit acquiert rachète cède lève obtient dans investe adquire compra vende capta obtém em
""".split())
_WORD = re.compile(r"\b[A-Za-z][\w'’-]*\b(?!\.)")


def _normalise_case(title: str) -> str:
    return _WORD.sub(lambda m: m.group(0).lower() if m.group(0).lower() in _LOWER_WORDS else m.group(0), title)


_PATTERNS: list[tuple[str, re.Pattern]] = [(t, re.compile(p)) for t, p in [
    ("fund_raise", rf"(?P<lp>{NAME}){_AUX}\s+(?:anchors?|anchored|backs?|backed|commits?\s+to|invests?\s+in)\s+(?:the\s+|a\s+)?(?:\S+\s+){{0,2}}?(?i:first|final|second|interim)?\s*close\s+(?:of|for)\s+(?P<subj>{NAME})"),
    ("fund_raise", rf"(?P<lp>{NAME}){_AUX}\s+(?:commits?|committed|invests?|invested|backs?|backed|anchors?|anchored)\s+(?:\S+\s+){{0,4}}?(?:in|into|to)\s+(?P<subj>{NAME}\s+(?i:fund)(?:\s+[IVX\d]+)?)"),
    ("merger", rf"(?P<subj>{NAME}){_AUX}\s+(?:completes?\s+|announces?\s+)?(?:merges?|merged|merging|to\s+merge)\s+with\s+(?P<obj>{NAME})"),
    ("merger", rf"(?i:merger\s+(?:of|between))\s+(?P<subj>{NAME})\s+and\s+(?P<obj>{NAME})"),
    ("acquisition", rf"(?P<subj>{NAME}){_AUX}\s+(?:completes?|completed|finali[sz]es?|closes?|concludes?|announces?)\s+(?:the\s+|its\s+)?(?:majority\s+|minority\s+)?(?:acquisition|purchase|takeover|buyout)\s+of\s+{_STAKE_IN}?(?P<obj>{NAME})"),
    ("acquisition", rf"(?P<subj>{NAME}){_AUX}\s+(?:completes?|completed|finali[sz]es?|closes?|concludes?|announces?)\s+(?:the\s+|its\s+)?(?P<obj>{NAME})\s+(?:acquisition|takeover|(?i:buy[- ]?out)|purchase)\b"),
    ("acquisition", rf"(?P<obj>{NAME})\s+(?:(?:is|was|has\s+been|gets|got|to\s+be)\s+)?(?:acquired|bought|taken\s+over|snapped\s+up)\s+by\s+(?:\S+\s+){{0,4}}?(?P<subj>{NAME})"),
    ("acquisition", rf"(?P<subj>{NAME}){_AUX}\s+(?:acquires?|acquired|acquiring|buys?|bought|buying|snaps?\s+up|takes?\s+over|took\s+over|purchases?|purchased|rachète|acquiert|adquire|compra|adquiriu)\s+{_STAKE_IN}?(?P<obj>{NAME})"),
    ("acquisition", rf"(?P<subj>{NAME}){_AUX}\s+(?:takes?|took|increases?|ups|raises?)\s+{_STAKE_IN}(?P<obj>{NAME})"),
    # Follow-up reports of an agreed deal: "MTN Group's $6.2b IHS Towers' acquisition",
    # "MTN moves closer to $6.2bn IHS acquisition", "IHS shareholders approve MTN merger".
    ("acquisition", rf"(?P<subj>{NAME})['’]s\s+(?:\S*\d\S*\s+(?i:billion|million|bn|m)?\s*)?(?:(?i:proposed|planned|pending|agreed)\s+)?(?P<obj>{NAME})['’]?s?\s+(?i:acquisition|takeover|buyout)\b"),
    ("acquisition", rf"(?P<subj>{NAME})\s+(?i:moves?\s+closer\s+to|edges?\s+closer\s+to|advances?|nears?|wins?\s+approval\s+for|gets?\s+approval\s+for|secures?\s+approval\s+for)\s+(?:(?i:its|the|a)\s+)?(?:\S*\d\S*\s+(?i:billion|million|bn|m)?\s*)?(?P<obj>{NAME})\s+(?i:acquisition|takeover|buyout|merger|tower\s+deal)\b"),
    ("acquisition", rf"(?P<obj>{NAME})\s+(?i:shareholders|investors|regulators?)\s+(?i:approves?|approved|clears?|cleared)\s+(?P<subj>{NAME})(?:['’]s)?\s+(?:\S*\d\S*\s+(?i:billion|million|bn|m)?\s*)?(?i:merger|takeover|acquisition|bid|offer)\b"),
    ("acquisition", rf"(?P<subj>{NAME})\s+(?i:prend\s+le\s+contr[ôo]le\s+de|prend\s+une\s+participation\s+dans)\s+(?P<obj>{NAME})"),
    ("exit", rf"(?P<subj>{NAME}){_AUX}\s+(?:sells?|sold|selling|divests?|divested|offloads?|offloaded|disposes?\s+of|cède|vende)\s+{_STAKE_IN}?(?P<obj>{NAME})(?:.{{0,40}}?\s+(?:to|à)\s+(?:the\s+|a\s+)?(?:[a-z]\S*\s+){{0,3}}(?P<to>{NAME}))?"),
    ("exit", rf"(?P<subj>{NAME}){_AUX}\s+(?:exits?|exited|exiting)\s+(?:its\s+|their\s+)?(?:\S+\s+){{0,2}}?(?:stake|investment|holding|position)s?\s+in\s+(?P<obj>{NAME})"),
    ("fund_raise", rf"(?P<subj>{NAME})(?:'s|’s)?(?:\s+(?i:fund|vehicle)(?:\s+[IVX\d]+)?)?{_AUX}\s+(?:announces?\s+|reaches?\s+|reached\s+|holds?\s+|hits?\s+|achieves?\s+|achieved\s+|attains?\s+)?(?:the\s+|its\s+|a\s+)?(?:\S+\s+){{0,2}}?(?i:first|final|second|third|interim|hard|\d(?:st|nd|rd|th))\s+close\b"),
    ("fund_raise", rf"(?P<subj>{NAME}){_AUX}\s+(?:closes?|closed|raises?|raised|launches?|launched|reaches?|hits?)\s+(?:its\s+|a\s+|an?\s+)?(?:\S+\s+){{0,3}}?(?<!to\s)(?i:fund|vehicle)\b(?!\s+(?:expansion|growth|its|the))"),
    ("debt_financing", rf"(?P<subj>{NAME}){_AUX}\s+(?:lends?|lent|extends?|extended|provides?|provided|approves?|approved|grants?|granted|arranges?|signs?|signed|disburses?)\s+(?:a\s+|an\s+)?(?:\S+\s+){{0,8}}?(?i:loan|facility|credit\s+line|debt|financing|guarantee|bond)s?\s+(?:to|for)\s+(?P<obj>{NAME})"),
    ("debt_financing", rf"(?P<subj>{NAME}){_AUX}\s+(?:secures?|secured|signs?|signed|obtains?|obtained|gets?|got|receives?|received|lands?|snags?|nabs?|raises?|raised|closes?|closed|issues?|issued|obtient|obtém|lève)\s+(?:a\s+|an\s+|un\s+|une\s+|um\s+)?(?:(?!(?i:opens?|opening|offices?|factory|plant|hub|and|in|at)\b)\S+\s+){{0,4}}?(?i:loan|facility|credit\s+line|(?<!equity\s)(?<!seed\s)(?<!growth\s)(?<!series\s)(?<!venture\s)financing|debt|bond|sukuk|notes|eurobond|prêt|financement|emprunt\s+obligataire|obligation|empréstimo|financiamento)s?\b(?:\s+from\s+(?P<obj>{NAME}))?(?:.{{0,30}}?\s+with\s+(?:the\s+)?(?P<with>{NAME}))?"),
    # "Continental Re floats P2bn IPO", "opens public offer": a share offer that has opened, not yet a listing.
    ("ipo", rf"(?P<subj>{NAME}){_AUX}\s+(?:floats?|floated|opens?|opened|launches?|launched)\s+(?:its\s+|an?\s+|the\s+)?(?:\S+\s+){{0,3}}?(?i:ipo|initial\s+public\s+offering|public\s+offer(?:ing)?)\b"),
    ("ipo", rf"(?P<subj>{NAME}){_AUX}\s+(?:lists?|listed|debuts?|debuted|files?\s+for|launches?|prices?|priced|plans?)\s+(?:its\s+|an?\s+)?(?:\S+\s+){{0,3}}?(?:on\s+the\s+|(?i:ipo|initial\s+public\s+offering|listing))"),
    ("equity_funding", rf"(?P<subj>{NAME}){_AUX}\s+(?:leads?|led|co-leads?|co-led|anchors?)\s+(?:a\s+|an\s+|the\s+)?(?:\S+\s+){{0,5}}?(?i:round|investment|raise)\s+(?:in|into|for)\s+(?P<obj>{NAME})"),
    ("equity_funding", rf"(?P<subj>{NAME}){_AUX}\s+(?:discloses\s+|makes\s+|announces\s+|completes\s+)?(?:proposed\s+)?(?:(?:a|an|the|its|\S*\d\S*|million|billion|m|bn|equity|strategic|minority|majority|further|follow-on)\s+){{0,4}}(?i:investment|equity\s+investment)\s+in\s+(?P<obj>{NAME})"),
    # "Banklink Africa boosts CMFC funding to N3bn": an investor adds capital to a named company. The figure after "to"
    # is the running total (see _RUNNING_TOTAL), so no amount is taken from it.
    ("equity_funding", rf"(?P<subj>{NAME}){_AUX}\s+(?:boosts?|boosted|tops?\s+up|topped\s+up|increases?|increased)\s+(?P<obj>{NAME})(?:'s|’s)?\s+(?:funding|capital\s+base|capital)\b(?=\s+(?:to|by|with)\s+\S*\d)"),
    ("equity_funding", rf"(?P<subj>{NAME}){_AUX}\s+(?:invests?|invested|investing|injects?|injected|commits?|committed|backs?|backed|investit|investe|injecte)\s+(?:(?:\S+\s+){{0,6}}?(?:in|into|dans|em|no|na)\s+)?(?P<obj>{NAME})"),
    ("equity_funding", rf"(?P<subj>{NAME}){_AUX}\s+(?:raises?|raised|raising|secures?|secured|bags?|bagged|lands?|landed|closes?|closed|nets?|netted|gets?|snags?|attracts?|receives?|received|lève|levée|capta|angaria)\b"),
    ("joint_venture", rf"(?P<subj>{NAME})\s+and\s+(?P<obj>{NAME})\s+(?i:form|forms|launch|launches|sign|signs|create|creates|set\s+up|sets\s+up)\s+(?:a\s+)?(?i:joint\s+venture|JV)"),
]]

_NOT_A_DEAL = re.compile(r"\b(black\s+stars|super\s+eagles|super\s+falcons|bafana|national\s+teams?|sponsorship|sponsors?|"
                         r"smuggl\w+|fake|tap\s+sale|t-bills?|treasury\s+(?:bonds?|bills?)|bond\s+auction|"
                         r"infrastructure\s+bond|FC|forward|striker|midfielder|defender|goalkeeper|winger|coach|transfer\s+window|"
                         r"fighter\s+jets?|warplanes?|helicopters?|weapons?|missiles?|calls?\s+for|urges?|"
                         r"to\s+buy\s+now|stocks?\s+to\s+buy|shares\s+to\s+buy|altcoins?|price\s+prediction|"
                         r"raises?\s+(?:its\s+|the\s+)?(?:\S+\s+)?(?:outlook|forecast|rating|alarm|concerns?|awareness|"
                         r"questions?|prices?|tariffs?|rates?|fears?|hopes?|the\s+bar|bursary|igr|revenue\s+target))\b"
                         r"|\bnets?\s+(?:\S+\s+){0,2}dividend\b"
                         r"|\braise[sd]?\s+(?:\S+\s+){0,3}(cap|ceiling|limit|investment|capital|budget|allocation|target|commitment)\s+to\b",
                         re.IGNORECASE)
_LEADING_RAISE = re.compile(
    rf"^\s*(?P<subj>{NAME}){_AUX}\s+(?:raises?|raised|secures?|secured|lands?|landed|bags?|bagged|closes?|closed|nets?)"
    rf"\s+(?:about\s+|over\s+|nearly\s+)?(?=US\$|\$|€|£|₦|N\d|R\d|KSh|USD|\d)")
_DESCRIBED_NAME = re.compile(
    r"\b(?:(?:South\s+)?African|Nigerian|Kenyan|Ghanaian|Egyptian|Moroccan|Ethiopian|Ugandan|Tanzanian|Rwandan|Zambian|"
    r"Zimbabwean|Senegalese|Ivorian|Tunisian|Cameroonian|Malawian|Namibian|Botswana|Mozambican|Algerian|Angolan|"
    r"Congolese|Beninese|Togolese|Malian|Burkinabe|Sudanese|Somali|Liberian|Gambian|Sierra\s+Leonean|Mauritian|"
    r"(?:[A-Z][a-z]+)['’]s)\s+(?:(?:[a-z][\w-]*|AI|B2B|B2C|SME)\s+){0,2}"
    r"(?:fintech|startup|start-up|company|firm|lender|insurer|telco|retailer|platform|agritech|healthtech|edtech|"
    r"proptech|insurtech|climate-tech|cleantech|marketplace|bank|miner|operator|developer|manufacturer|unicorn|outlet|"
    r"brewer|distributor|producer|processor|provider|marketer|carrier|airline)\s+(?=[A-Z0-9])")
# Spending on a place or a sector is not an investment in a company ("Kenya Power invests in Western Kenya
# lines", "backs E-Mobility").
_PLACE_OR_SECTOR_TARGET = re.compile(
    r"(?i)^(?:(?:western|eastern|northern|southern|central|coastal|rural|urban)\s+)?(?:[a-z]+\s+and\s+)?"
    r"(?:e-mobility|electric\s+mobility|mobility|evs?(?:\s+and\s+charging\s+stations?)?|charging\s+stations?|"
    r"substations?|lines|grid|roads?|agriculture|healthcare|education|renewables?|solar|energy|clean\s+energy|"
    r"infrastructure|fintech|startups|smes|youth|women)$")
# A target that is only a description of equipment ("First Next-Generation MRI Scanner", "New Equipment",
# "EVs and CNG Vehicles") is an asset purchase, not a company. Brand names ("Peach Cars") are not caught:
# every word before the noun must be descriptive.
_ASSET_TARGET = re.compile(
    r"(?i)^(?:(?:the|a|an|its|first|new|next-generation|state-of-the-art|modern|additional|more|used|electric|"
    r"evs?|cng|lng|mri|ct|x-ray|ultrasound|field|fuel|mobile|solar|diesel|\d+|two|three|four|five|ten|and|&)\s+)*"
    r"(?:scanners?|machines?|equipment|vehicles?|ambulances?|tractors?|drones?|computers?|laptops?|generators?|"
    r"transformers?|locomotives?|vessels?|buses|trucks?|cars?|aircraft|planes?)$")
# Money raised to fight hunger, disease or poverty is aid or philanthropy, not a company transaction.
_CHARITABLE = re.compile(
    r"(?i)\b(?:to\s+(?:tackle|fight|combat|end|address|reduce|eradicate|curb|alleviate)|against)\s+(?:\S+\s+){0,2}?"
    r"(?:malnutrition|hunger|starvation|poverty|malaria|hiv|aids|polio|cholera|famine|food\s+insecurity|"
    r"out-of-school|humanitarian|maternal\s+mortality|child\s+mortality)\b")
# The status words that start a clause describing a company rather than naming it.
_STATUS_CLAUSE = re.compile(r"(?i)\s+(?:previously|formerly|recently|newly|already|earlier|once)\s+"
                            r"(?:identified|named|linked|reported|tipped|flagged|touted|seen|rumou?red|believed|expected)\b.*$")
_DESCRIPTIVE_WORDS = {"african", "nigerian", "kenyan", "ghanaian", "egyptian", "moroccan", "south", "east", "west", "north", "local",
                      "regional", "leading", "major", "large", "small", "unnamed", "undisclosed", "rating", "agency", "firm", "company",
                      "startup", "bank", "insurer", "lender", "operator", "fintech", "provider", "business", "group"}
# A "party" that is only a generic noun identifies nobody: "Group raises $1b", "Firm secures $5m".
_GENERIC_PARTY = re.compile(
    r"(?i)^(?:the\s+)?(?:group|firm|company|startup|start-up|consortium|investors?|lenders?|banks?|government|govt|"
    r"agency|ngo|charity|foundation|coalition|operator|tycoon|billionaire|businessman|entrepreneur|"
    r"know-?how|expertise|skills?|talent|knowledge|innovation)s?$")
# State expropriation, court cases, renamings and football transfers use deal verbs but are not deals.
# Headlines that carry a money figure but report no company transaction: an Indian market trade (rupees, crore;
# often booked through a Mauritius holding vehicle), a company's yearly spending, an aggregate investment
# statistic, or a payout to people.
_INDIAN_MARKET = re.compile(r"(?i)\b(?:crores?|lakhs?|block\s+deals?|bulk\s+deals?|sensex|nifty)\b|\bRs\.?\s?\d")
_YEARLY_SPEND = re.compile(r"(?i)\binvests?\s+(?:\S+\s+){0,3}?(?:annually|a\s+year|per\s+year|each\s+year|every\s+year|yearly)\b")
_AGGREGATE_STAT = re.compile(r"(?i)\binvestments?\s+in(?:to)?\s+(?:\S+\s+){0,3}?(?:exceeds?|tops?|hits?|reach(?:es)?|"
                             r"surpass(?:es)?|rises?|grows?|falls?|declines?|doubles?)\b")
_PAYOUT = re.compile(r"(?i)\bbonus(?:es)?\b|\bprize\s+money\b|\ballowances?\b|\bsalar(?:y|ies)\b")
# "Ending Energy Poverty: Why South Africa Needs ...": an essay title, whatever words follow the colon.
_COLON_COMMENTARY = re.compile(r"(?i):\s*(?:why|how|what|when|where)\b")
# "Kenyan Exchange", "Nigerian Bank": a nationality and an institution type is a description, not a name; the same
# transaction is reported elsewhere under the real name.
_DESCRIPTIVE_TARGET = re.compile(r"(?i)^(?:the\s+)?(?:kenyan|nigerian|ghanaian|south\s+african|egyptian|moroccan|ugandan|"
                                 r"tanzanian|rwandan|zambian|ethiopian|senegalese|ivorian|tunisian|algerian|angolan)\s+"
                                 r"(?:stock\s+)?(?:exchange|bourse|bank|lender|firm|company|startup|fintech|insurer|telco)$")

_NON_TRANSACTION = re.compile(
    r"(?i)\bcompulsory\s+(?:land\s+)?acquisition|\bin\s+court\b|\bby\s+mistake\b|\bacquires?\s+(?:a\s+)?new\s+name\b"
    r"|\bsnap(?:s|ped)?\s+up\b.{0,60}\bfrom\b|\bsigns?\s+(?:striker|midfielder|defender|goalkeeper|winger)\b"
    r"|\b(?:drug\s+)?traffickers?\b|\bfraudsters?\b|\bkidnappers?\b|\bterrorists?\b")
_SOVEREIGN = re.compile(
    r"(?i)^(?:the\s+)?(?:China|Chinese\s+government|Beijing|Saudi\s+Arabia|Saudi|Riyadh|Qatar|UAE|United\s+Arab\s+Emirates|"
    r"Kuwait|Japan|India|Turkey|Türkiye|Russia|United\s+States|U\.?S\.?|USA|America|UK|U\.K\.|Britain|United\s+Kingdom|France|"
    r"Germany|Italy|Spain|South\s+Korea|Korea|Brazil|Canada|Netherlands|Norway|Sweden|Denmark|EU|European\s+Union)$")
_VALUATION = re.compile(r"(?i)(?:at\s+(?:an?\s+)?(?P<a>[^,;]{2,25}?)\s+(?:(?:post|pre)-money\s+)?(?:valuation|valorisation)"
                        r"|(?P<d>\S*\d[\d.,]*\s?(?:billion|million|bn|m|b)?)\s+(?:price\s+tag|valuation)"
                        r"|valued\s+at\s+(?P<b>[^,;]{2,25}?)(?=$|[,;.]|\s+(?:in|after|as|following)\b)"
                        r"|valuation\s+(?:of|to|at)\s+(?P<c>[^,;]{2,25}?)(?=$|[,;.]|\s)"
                        # "market cap soars above $7.6 billion" is the company's value, not the raise
                        r"|market\s+(?:cap(?:itali[sz]ation)?|value)\s+(?:\S+\s+){0,3}?(?P<e>(?:US\$|\$|€|£)?\d[\d.,]*\s?(?:billion|million|bn|m|b)?))")
_CAPEX_AFTER = re.compile(r"^\s*(?:'s\s+)?(?:\S+\s+)?(plant|factory|facility|facilities|project|expansion|hub|office|housing|"
                          r"(?:feed\s+|flour\s+|rice\s+|sugar\s+|steel\s+|paper\s+)?mills?|"
                          r"warehouse|site|refinery|mine|campus|infrastructure|network|schools?|programme|scheme)\b",
                          re.IGNORECASE)
# "Lagos Airport Gets N740bn Upgrade": money that follows a raise verb is a raise only when it is funding. When the next
# word names the work it pays for (an upgrade, a road, a contract), it is a project or a budget line, not a deal.
_AMOUNT_LEAD = re.compile(r"^\W*(?:(?:US\$|\$|€|£|₦|N|R|KSh|USD|EUR|NGN|ZAR)\s?)?[\d][\d.,]*\s*"
                          r"(?:m|mn|bn|b|k|million|billion|trillion|thousand)?\s*", re.IGNORECASE)
_PROJECT_WORD = re.compile(r"^(?:upgrades?|rehabilitation|renovation|refurbishment|facelift|overhaul|revamp|"
                           r"modernis\w+|moderniz\w+|construction|contracts?|allocations?|budgets?|roads?|bridges?|"
                           r"airports?|terminals?|stadiums?|hospitals?|railway|pipeline|housing)\b", re.IGNORECASE)
# A name that ends in one of these is a headline fragment ("Preserving Nigerian Stories Through"), never a company.
_DANGLING_END = frozenset({"through", "for", "to", "into", "via", "towards", "across", "with", "by", "from", "of", "in"})
_EQUITY_EVIDENCE = re.compile(r"\b(invest\w*|funding|capital|stake|equity|round|seed|series|raise[sd]?|"
                              r"lève|levée|investit|investe|capta|financing|financement|investimento)\b", re.IGNORECASE)
_PUBLIC_SECTOR = re.compile(r"(?i)\b(government|ministry|treasury|trésor|state|federal|senate|house|parliament|court|"
                            r"police|army|military|council|municipality|county|dgtcp|gouvernement|minist[eè]re|tinubu|"
                            r"president|governor|minister|air\s+force|navy|defen[cs]e\s+force)\b")
_AFRICAN_LENDER = re.compile(r"(?i)\b(?:afreximbank|afdb|african\s+development\s+bank|africa\s+finance\s+corporation|"
                             r"trade\s+and\s+development\s+bank|shelter\s+afrique|boad|bdeac|development\s+bank\s+of\s+southern\s+africa|dbsa)\b")
_DFI_LENDER = re.compile(r"(?i)\b(?:ifc|ebrd|bii|proparco|deg|fmo|norfund|finnfund|swedfund|dfc|iii?c|"
                         r"[a-z]+\s+bank|banque\s+\w+|banco\s+\w+)\b")


def _debt_placed_by_lender(deal_type: str, title: str, country_hint) -> bool:
    """A loan names its African market through the lender: Afreximbank and AfDB lend only in Africa, and a named
    lender with an African search-country hint is enough for debt, where the borrower is rarely a famous company."""
    if deal_type != "debt_financing":
        return False
    if _AFRICAN_LENDER.search(title):
        return True
    return bool(country_hint) and bool(_DFI_LENDER.search(title))


_EQUITY_WORDS = re.compile(r"(?i)\b(?:equity|stakes?|shares?|shareholding|seed|series|pre-?seed|valuation|round|venture|investors?)\b")
_IPO_PLANNED = re.compile(r"(?i)\b(?:prepar\w*|plann\w*|plans?|ahead\s+of|before|eyes?|eyeing|set\s+to|nears?|considering|mulls?|"
                          r"files?\s+for|intends?|ready\s+for)\b.{0,40}\b(?:ipo|initial\s+public\s+offering)\b")   # not yet listed
_IPO_WORDS = re.compile(r"(?i)\b(?:ipo|initial\s+public\s+offering)\b")      # a bank listing its shares is not borrowing
_LENDER_SUBJECT = re.compile(r"(?i)\b(?:bank|banque|banco|bancorp|microfinance|mortgage\s+(?:bank|company))\b")
_PROJECT_RAISE = re.compile(r"(?i)\b(?:pour\s+(?:le\s+|la\s+|l['’]\s*)?(?:projet|financement)|for\s+(?:the\s+)?(?:\S+\s+){0,3}?project"
                            r"|to\s+(?:fund|finance)\s+(?:the\s+)?(?:\S+\s+){0,3}?project)\b")


_EXPLORATION_RAISE = re.compile(r"(?i)\b(?:explor\w*|drill\w*|placement|placing|private\s+placement|rights\s+issue|"
                                r"share\s+(?:sale|issue|purchase)|prospect\w*|licen[cs]e)\b")


def _lender_or_project_raise(subj: str, title: str) -> bool:
    """A bank or an infrastructure project that "raises" or "secures" money is borrowing unless the headline says equity.

    Mining and oil juniors raise equity "for the exploration project", so exploration and placement wording is equity."""
    if _EQUITY_WORDS.search(title) or _EXPLORATION_RAISE.search(title) or (
            _IPO_WORDS.search(title) and not _IPO_PLANNED.search(title)):
        return False
    return bool(_LENDER_SUBJECT.search(subj or "") or _PROJECT_RAISE.search(title))


_FUND_FOR = re.compile(r"(?i)\bfor\s+(?:its\s+|a\s+|an\s+|the\s+|new\s+)?(?:\S+\s+){0,4}?fund\b")
_FUND_PURPOSE = re.compile(r"\bto\s+(?:back|invest\s+in|support|finance)\s+(?:\S+\s+){0,5}?"
                           r"(businesses|startups|start-ups|companies|smes|entrepreneurs|founders|ventures)\b", re.IGNORECASE)
_DEBT_WORDS = re.compile(r"\b(loan|facility|debt|credit\s+line|bond|sukuk|notes|eurobond|financement\s+bancaire|prêt|obligations|"
                         r"financing\s+deals?|debt\s+financing|empréstimo)\b", re.IGNORECASE)
_FUND_WORDS = re.compile(r"\b(fund\s+(?:i{1,3}|iv|v|vi|\d)|first\s+close|final\s+close|fund\s+close|fundraise\s+for\s+its\s+fund|close\s+of\s+(?:its\s+)?fund)\b", re.IGNORECASE)
_LED_BY = re.compile(rf"(?:led|co-led|anchored)\s+by\s+(?P<lead>{NAME})", )
_FROM = re.compile(rf"\bfrom\s+(?P<list>{NAME}(?:\s*,\s*{NAME})*(?:,?\s+and\s+{NAME})?)")
_PARTICIPATION = re.compile(rf"(?:participation\s+from|backed\s+by|from\s+investors\s+(?:including|such\s+as)|investors\s+include|with\s+support\s+from|including)\s+(?P<list>{NAME}(?:\s*,\s*{NAME})*(?:,?\s+and\s+{NAME})?)")
_SPECULATIVE = re.compile(r"\b(talks?|considers?|considering|weighs?|weighing|explores?|exploring|eyes|eyeing|"
                          r"rumou?r\w*|reportedly|potential|could|may|might|seeks?|seeking|looking\s+to|in\s+the\s+running|"
                          r"envisage|pourrait|negocia\w*)\b", re.IGNORECASE)
_FORWARD = re.compile(r"\b(to|will|set\s+to|plans?\s+to|agrees?\s+to|seeks?\s+to|moves?\s+to|aims?\s+to)\s+"
                      r"(acquire|buy|merge|invest|sell|list|raise|close|exit|take|launch)\b|\b(raising|targeting|targets)\b"
                      r"|\b(?:plans?|planned|eyes|files?\s+for)\s+(?:an?\s+|its\s+)?(?:\S+\s+){0,2}?(?:ipo|listing|initial\s+public\s+offering)\b",
                      re.IGNORECASE)
_ANNOUNCED = re.compile(r"\b(to\s+(acquire|buy|merge|invest|sell|list)|agrees?\s+to|agreed\s+to|signs?\s+(deal|agreement)|"
                        r"set\s+to|plans?\s+to|offer\s+for|bid\s+for|announces?\s+(intention|plan)|approves?|approval|"
                        r"launch(es)?\s+(fundraise|fundraising)|files?\s+for)\b", re.IGNORECASE)
_COMPLETED = re.compile(r"\b(completes?|completed|closes?|closed|finali[sz]e[sd]?|concludes?|concluded|raises?|raised|"
                        r"secures?|secured|acquired|bought|merged|sold|exited|lands?|landed|bagged|nets?|netted|"
                        r"invests?|invested|backs?|backed|injects?|injected|lends?|lent|disburses?|disbursed|listed|"
                        r"debuted|debuts?|receives?|received|obtient|obtém|lève|investit|investe|capta|reach(es|ed)\s+(\S+\s+)?(first|final|second)\s+close|"
                        r"gets?|got|bags?|wins?|won|pockets?|pocketed|grabs?|grabbed|snags?|snagged|scoops?|scooped|attracts?|attracted|"
                        r"lists?\s+on|divests?|divested|offloads?|offloaded|clinches|clinched|seals?|sealed|"
                        r"boucle|a\s+lev[ée]|cl[oô]ture|conclut|finalise)\b", re.IGNORECASE)

SECTORS: tuple[tuple[str, str], ...] = (
    ("fintech", r"fintech|payments?|paiements?|mobile\s+money|wallet|neobank|digital\s+bank|lending\s+app|remittance|bnpl|insurtech|crypto|credit\s+(?:data|scor\w+|bureau)|digital\s+lend\w+|crowdfunding|savings\s+app"),
    ("banking", r"\bbank(ing)?\b|microfinance|lender|tier\s+1|deposit"),
    ("insurance", r"insur(ance|er)|reinsur|takaful|assurance"),
    ("energy", r"energy|\bpower\b|hydrogen|solar|[ée]nergie|solaire|photovolta\w+|biogas|electricity|renewable|wind\s+farm|hydro|utility|\bgrid\b|mini-grid|off-grid"),
    ("oil_gas", r"(?<!non-)(?<!non )\boil\b|\bgas\b|petroleum|refinery|petrochemicals?|upstream|downstream|lng|crude|oilfield"),
    ("mining", r"mining|\bmine\b|exploration|diamonds?|\bmetals?\b|graphite|uranium|\bzinc\b|nickel|rare\s+earths?|\bcoal\b|phosphate|quarr(?:y|ies)|gold|copper|lithium|cobalt|platinum|iron\s+ore|bauxite|manganese"),
    ("telecom", r"telecom|telco|mobile\s+operator|\bmtn\b|airtel|safaricom|vodacom|orange|fibre|fiber|data\s+cent(er|re)|tower|haut\s+d[ée]bit|broadband|satellite"),
    ("agriculture", r"\bagri|agritech|farm|food\s+security|cocoa|coffee|\btea\b|fertili[sz]er|poultry|crop|dairy|\bagro|cajou|cashew|\bsugar|sucre|palm\s+oil|plantation|livestock|aquaculture|fisher(?:y|ies)|\bmaize|\brice\b|cassava|horticultur\w+"),
    ("healthcare", r"health|hospital|pharma|clinic|medical|healthtech|diagnostic|drug"),
    ("logistics", r"logistics|delivery|freight|shipping|supply\s+chain|\bports?\b|trucking|courier|last-mile"),
    ("mobility", r"mobility|ride-hailing|electric\s+vehicle|\bevs?\b|motorbike|e-bike|transport|airlines?|airways|\bair\s+(?:mauritius|c[oô]te|namibia|botswana|zimbabwe|malawi|zambia|tanzania|senegal|burkina)|airbus|aviation|aircraft|motos?\b|motorcycles?|scooters?|ferry"),
    ("ecommerce_retail", r"e-commerce|ecommerce|retail|marketplace|supermarket|grocery|b2b\s+commerce|fmcg|consumer\s+goods|fashion|clothing|apparel|garments?|furniture|retailer|pepkor"),
    ("real_estate", r"real\s+estate|property|proptech|housing|reit\b|mortgage|\bmalls?\b|shopping\s+(?:centre|center)|"
                    r"office\s+(?:park|block)s?|hostels?|apartments?|(?:property|real\s+estate|housing)\s+developers?|"
                    r"\bdevelopers?\b.{0,30}\b(?:homes|houses|units)\b|\bhomes\b|\boffices?\b|distribution\s+cent(?:er|re)|warehouses?"),
    ("infrastructure", r"infrastructure|toll\s+road|highways?|expressway|airport|railway|rail\b|bridge\b|water\s+utility"),
    ("education", r"edtech|education|school|university|learning"),
    ("media_tech", r"\bmedia\b|software|saas|\bai\b|artificial\s+intelligence|cloud|cybersecurity|gaming|streaming|broadcast\w*|television|\btv\b|\bcrm\b|super\s*app|\bapps?\b|technolog\w+|intelligence\s+artificielle|\bia\b"),
    ("manufacturing", r"manufactur|cement|steel|factory|industrial|plastics|packaging|beverages?|brewer(?:y|ies)?|"
                      r"bottl(?:er|ing)|textiles?|tobacco|food\s+(?:process\w*|manufactur\w*|producer)|tyres?|tires?|flour|pasta|\busines?\b|\bpaints?\b|\bglass\b|\bciments?\b"),
    ("hospitality", r"hotel|hospitality|tourism|restaurant"),
)
_SECTOR_RE = [(name, re.compile(rf"(?:{pat})", re.IGNORECASE)) for name, pat in SECTORS]
SECTORS_RE = _SECTOR_RE


# "Payments infrastructure", "ad signal infrastructure", "AI voice infrastructure": software or fintech rails, not the
# physical infrastructure sector. The word is dropped before sectors are scored.
_DIGITAL_INFRASTRUCTURE = re.compile(
    r"(?i)\b((?:payments?|paiements?|merchant|ad(?:\s+signal)?|ai(?:\s+voice)?|voice|software|digital|data|cloud|fintech|"
    r"api|identity|financial|cross-border|banking|commerce|mobile|it|cyber\w*|messaging|developer|credit|"
    r"verification|compliance))\s+infrastructure\b|\binfrastructure\s+(?:de|d['’])\s*(?=paiements?|donn[ée]es|services?\s+financiers?)"
    r"|\binfrastructure\s+as\s+a\s+service\b")


# A bank named only as the lender ("loan from Deutsche Bank") says nothing about the borrower's sector.
_LENDER_PHRASE = re.compile(r"(?i)\b(?:loans?|credit|financing|funding|facility|debt|guarantee)\s+(?:from|by)\s+"
                            r"(?:(?:the\s+)?[A-Z][\w&.'’-]*\s+){0,3}?(?:Bank|Bancorp|Banque)\b")


def classify_sector(text: str) -> Optional[str]:
    text = _LENDER_PHRASE.sub(" ", _DIGITAL_INFRASTRUCTURE.sub(r"\1", text or ""))
    best, hits = None, 0
    for name, rx in _SECTOR_RE:
        n = len(rx.findall(text))
        if n > hits:
            best, hits = name, n
    return best


# Themes cut across sectors: a data centre deal is "telecom" or "infrastructure" by sector and still a data centre deal.
# They are a separate tag so the sector pages and filters stay as they are, and a theme is read from the headline and the
# target alone, by fixed rules, so the same record always carries the same tags.
THEMES: tuple[tuple[str, "re.Pattern[str]"], ...] = (
    ("ai", re.compile(r"\bAI\b|\bA\.I\.|(?i:artificial\s+intelligence|machine\s+learning|\bLLMs?\b|\bGPUs?\b|"
                      r"intelligence\s+artificielle)")),
    ("data_centres", re.compile(r"(?i)\bdata\s*cent(?:er|re)s?\b|\bhyperscal\w+|\bco-?location\b")),
    ("connectivity", re.compile(r"(?i)\bsubsea\b|\bsubmarine\s+(?:cables?|fib(?:re|er)s?)\b|\bfib(?:re|er)\b|"
                                r"\binternet\s+exchange\b")),
    ("towers", re.compile(r"(?i)\btowers\b|\btowerco\b|\b(?:telecom|mobile|cell|wireless)\s+tower\b")),
)


def themes(deal: dict) -> list[str]:
    """The themes a record's headline and target name, in a fixed order."""
    text = f"{deal.get('headline') or ''} {deal.get('target') or ''}"
    return [name for name, rx in THEMES if rx.search(text)]


# Firms whose name contains "and" or "&": a list of investors is split on those words, so these are kept whole.
COMPOUND_NAMES = ("Plug and Play", "Procter & Gamble", "Johnson & Johnson", "Ernst & Young", "Marks and Spencer",
                  "Barnes & Noble", "Bill & Melinda Gates Foundation", "Goodwell & Partners", "Kepple & Verod")


def _split_names(s: str) -> list[str]:
    protected = s
    for i, name in enumerate(COMPOUND_NAMES):
        protected = re.sub(re.escape(name).replace(r"\ and\ ", r"\s+and\s+").replace(r"\ \&\ ", r"\s*&\s*"),
                           f"\x00{i}\x00", protected, flags=re.IGNORECASE)
    parts = re.split(r"\s*,\s*|\s+and\s+|\s*&\s+(?=[A-Z])", protected)
    restored = [re.sub(r"\x00(\d+)\x00", lambda m: COMPOUND_NAMES[int(m.group(1))], p) for p in parts]
    return [n for n in (_clean_name(p) for p in restored) if n]


def rejoin_compound_names(names: list) -> list:
    """Undo an earlier split of a compound firm name in a stored list: ["Plug", "Play"] -> ["Plug and Play"]."""
    out: list = []
    i = 0
    while i < len(names):
        for compound in COMPOUND_NAMES:
            pieces = re.split(r"\s+(?:and|&)\s+", compound)
            if [str(n).strip().lower() for n in names[i:i + len(pieces)]] == [p.lower() for p in pieces]:
                out.append(compound)
                i += len(pieces)
                break
        else:
            out.append(names[i])
            i += 1
    return out


# "Batian Fund Cleared to Buy ...", "X Approved to Acquire ...": the approval word is not part of the buyer's name.
_APPROVAL_TAIL = re.compile(r"\s+(?:Cleared|Approved|Allowed|Authori[sz]ed|Permitted)$", re.IGNORECASE)


def strip_approval_tail(name):
    return _APPROVAL_TAIL.sub("", name).strip() if isinstance(name, str) else name


# A group of beneficiaries is not a company: "to extend loans to MSMEs", "to Support Local Businesses and SMEs".
_SME_WORDS = re.compile(r"(?i)\b(?:m?smes?|msmes?|small\s+businesses)\b")
_BENEFICIARY_TARGET = re.compile(r"(?i)\b(?:m?smes?|msmes?|small\s+businesses)\b|^(?:support|boost)\b|"
                                 r"^(?:non-oil\s+|agricultural\s+|manufactured\s+)?exports?$|"
                                 r"^(?:[a-z]+\s+){0,2}(?:exporters?|importers?|traders|farmers|women\s+entrepreneurs)$")


def is_beneficiary(target: Optional[str]) -> bool:
    """A target that names who a facility is for ("Nigerian Exporters", "SMEs"), not the company that borrows."""
    return bool(target) and bool(_BENEFICIARY_TARGET.search(str(target).strip()))


# "commits $75 million finance facility to DBN SMEs funding": a facility, not a commitment to a fund, when nothing in
# the headline speaks of a fund closing. The borrower is the named entity before the purpose words.
_FACILITY_WORDS_IN_TITLE = re.compile(r"(?i)\b(?:facility|facilities|loan|credit\s+line|line\s+of\s+credit)\b")
_PURPOSE_TAIL = re.compile(r"(?i)(?:\s+(?:m?smes?|msmes?|fund|funds|funding|financing|programme|program|scheme|"
                           r"lending|on-?lending))+$")


def facility_not_fund(deal: dict) -> Optional[dict]:
    """The correction for a lending facility stored as a fund close, or None."""
    headline = deal.get("headline") or ""
    if deal.get("deal_type") != "fund_raise" or not _FACILITY_WORDS_IN_TITLE.search(headline) \
            or _FUND_WORDS.search(headline):
        return None
    target = _PURPOSE_TAIL.sub("", str(deal.get("target") or "")).strip() or None
    lender = deal.get("buyer") or next(iter(deal.get("investors") or []), None)
    if not target or not lender:
        return None
    return {"deal_type": "debt_financing", "target": target, "buyer": lender,
            "investors": list(dict.fromkeys([lender, *(deal.get("investors") or [])]))}
_GRANTED_TO = re.compile(r"\b(?i:grants?|extends?|lends?|gives?|awards?)\s+(?P<name>[A-Z][\w&'’.-]*(?:\s+[A-Z][\w&'’.-]*){0,3})"
                         r"\s+(?:a\s+)?(?:[$€£₦]|US\$|USD|EUR)")
_SUPPORTED_COMPANY = re.compile(r"(?i)^(?:support|boost)\s+(?P<name>.+\b(?:company|bank|corporation|plc|limited|ltd))\b")
_RAISER = re.compile(r"^(?P<subj>.+?)\s+(?:raises|secures|closes|lands|bags|obtains|gets)\b", re.IGNORECASE)
_NAMED_LOAN = re.compile(r"\bwith\s+\S+\s+(?P<name>[A-Z][\w&'’.-]*(?:\s+[A-Z][\w&'’.-]*){0,3})\s+(?:loan|facility|credit\s+line)\b")
_LEAD_ENTITY = re.compile(r"^(?P<name>[A-Z][A-Z&.-]{2,})\s*:")
# "Afreximbank Grants $30M NEXIM Facility": the name on the facility is the borrower. Instrument words
# ("Trade Facility", "Green Loan") are not names.
_NAMED_FACILITY = re.compile(r"\b(?i:grants?|granted|extends?|extended|provides?|provided|approves?|approved|signs?|"
                             r"signed|disburses?|disbursed)\s+(?:an?\s+)?(?:\S*\d\S*\s+(?:(?i:million|billion|bn|mn)\s+)?)?"
                             r"(?P<name>[A-Z][\w&'’.-]*(?:\s+[A-Z][\w&'’.-]*){0,3})\s+(?i:loan|facility|credit\s+line)\b")
_FACILITY_WORDS = {"trade", "credit", "term", "revolving", "syndicated", "green", "working", "capital", "finance",
                   "financing", "export", "import", "bridge", "liquidity", "guarantee", "debt", "senior", "sustainability",
                   "linked", "sme", "msme", "line", "new", "first", "second", "landmark", "record", "dollar", "naira",
                   "million", "billion", "bn", "mn"}


def beneficiary_target_fix(deal: dict) -> Optional[dict]:
    """A deal whose target is a group of beneficiaries ("MSMEs", "Support SMEs"): the company the headline names
    (the raiser, a named borrower bank, or the entity a headline is filed under), else, with no company at all,
    a development programme rather than a company transaction."""
    target = (deal.get("target") or "").strip()
    if not target or not _BENEFICIARY_TARGET.search(target):
        return None
    headline = deal.get("headline") or ""
    m = _RAISER.match(headline)
    name = _clean_name(m.group("subj")) if m else None
    if not name and (m := _GRANTED_TO.search(headline)):
        name = m.group("name")
    if not name and (m := _SUPPORTED_COMPANY.match(target)):
        name = m.group("name")
    if not name and (m := _NAMED_LOAN.search(headline)):
        name = m.group("name")
    if not name and (m := _LEAD_ENTITY.match(headline)) and not countries_in_text(m.group("name")):
        name = m.group("name")
    if not name and (m := _NAMED_FACILITY.search(headline)) \
            and not set(normalise_name(m.group("name")).split()) <= _FACILITY_WORDS \
            and normalise_name(m.group("name")) != normalise_name(deal.get("buyer")):
        name = m.group("name")
    if name and not _BENEFICIARY_TARGET.search(name):
        return {"target": name}
    if _SME_WORDS.search(target):
        return {"excluded": "reclassified: a development programme for unnamed businesses, not a company transaction"}
    return None                                         # "Boost mining sector": not ours to judge, left as is


# "Moniepoint Gets Green Light to Acquire ...": the approval phrase is not the buyer.
_APPROVAL_WORDS = {"green light", "greenlight", "go ahead", "approval", "nod", "clearance", "regulatory approval"}
_APPROVED_BUYER = re.compile(
    r"(?P<subj>[A-Z][\w&.'’-]*(?:\s+[A-Z][\w&.'’-]*){0,5})\s+(?:Gets?|Wins?|Receives?|Secures?|Obtains?)\s+"
    r"(?:the\s+|regulatory\s+|CBN\s+|CBK\s+)?(?:Green\s*light|Go-ahead|Approval|Nod|Clearance)\b", re.IGNORECASE)


def _recover_target_from_title(title: str, deal_type: str) -> Optional[str]:
    """Recover a real counterparty when a transaction parser captured only a descriptor."""
    if deal_type not in {"acquisition", "merger", "exit"}:
        return None
    match = re.search(r"(?i)\b(?:acquires?|buys?|purchases?|takes over)\s+(.+)$", title)
    if not match:
        return None
    candidate = _clean_name(match.group(1))
    if not candidate:                                   # only a generic phrase followed the verb
        return None
    candidate = re.sub(r"(?i)^(?:parts? provider|supplier|manufacturer|operator|business)\s+", "", candidate).strip()
    if not candidate or re.fullmatch(r"(?i).+-(?:based|founded|focused|headquartered|owned|listed)", candidate):
        return None
    return candidate


def _is_place_only(name: str) -> bool:
    """A target made only of places: "Western Kenya", "Kwale and Kilifi" (Kenyan counties)."""
    words = [w for w in re.split(r"\s+(?:and|&)\s+|\s+", name.strip()) if w]
    region = {"western", "eastern", "northern", "southern", "central", "coastal", "rural", "urban"}
    rest = [w for w in words if w.lower() not in region]
    return bool(rest) and len(rest) <= 3 and all(countries_in_text(w) or w in _KENYAN_COUNTIES for w in rest)


_KENYAN_COUNTIES = {"Kwale", "Kilifi", "Mombasa", "Kisumu", "Nakuru", "Kiambu", "Machakos", "Turkana", "Garissa",
                    "Kakamega", "Bungoma", "Meru", "Nyeri", "Kajiado", "Narok", "Lamu", "Marsabit", "Busia"}


# A party that starts with a pronoun, a possessive or a negated verb is ordinary prose caught by a deal verb
# ("Don't Sell Your Votes", "Why We Sold Our Stake"), never a company name. Whole words only, so MyBucks stays.
_PROSE_PARTY = re.compile(r"^(?:I|We|You|They|He|She|It|Your|Our|My|Their|His|Her|Its|Us|Them|Should|Would|Could|"
                          r"Never|Please|Stop|Let|Do|Does|Don['’]t|Doesn['’]t|Won['’]t|Can['’]t)\b(?![.&-])|\b\w+n['’]t\b"
                          r"|^(?:How|Why|When|Where)\s+the\b|\s(?:Can|Could|Should|Would|Must)(?:\s|$)"
                          # "Botswana Still", "Botswana Plans to Double De Beers Stake", "Angola Makes Bold Move",
                          # "Botswana to double De Beers stake to 30%": a subject followed by its verb.
                          r"|^\S+\s+(?:Still|Plans?|Planning|Contemplat\w+|Muddies|Makes|Wants|Seeks|Aims?|Moves?|Eyes|"
                          r"Considers?|Mulls?|Mulling|Weighs|Targets|Hopes|Vows|Pledges|to)\b"
                          # "Gulf Help", "UAE and Oman Support", "in Line to", "a Reduced stake", "Without De Beers".
                          r"|\s(?:Help|Support|Backing)$|^(?:Line|Reduced|Outright|Majority|Minority)$|\sWithout\s")
# Case-sensitive on purpose: "US" (the United States, as in "US International Development Finance Corporation")
# is not the pronoun "Us", and "IT" is not "It".


# "USD 180m", "$5 million", "N2bn": a figure caught where a name should be.
# A bare number can be a name ("1776", the venture firm), so a currency or a size suffix is required.
_CUR = r"(?:US\$|USD|US|EUR|GBP|ZAR|NGN|KES|EGP|GHS|R|N|KSh\.?|Ksh\.?|\$|€|£|₦)"
_MULT = r"(?:m|mn|bn|b|k|million|billion|thousand)"
_AMOUNT_AS_NAME = re.compile(rf"(?i)^(?:{_CUR}\s*[\d.,]+\s*{_MULT}?|{_CUR}?\s*[\d.,]+\s*{_MULT})$")


def _not_a_party(name: Optional[str]) -> bool:
    if not name:
        return False
    n = name.strip()
    return bool(_PROSE_PARTY.search(n) or _AMOUNT_AS_NAME.match(n) or re.fullmatch(r"[\d.,]+\s*%", n))   # "85%"


# An investor string that is a clipped amount unit ("Mn", "000"), a section label ("Agric. & Environment: Museveni"),
# a sentence tail glued on ("IFC. African E-Commerce Giant Jumia") or a bare descriptor ("Japanese Lenders") names no
# party. The record keeps its real investors.
_ABBREV_BEFORE_STOP = {"inc", "ltd", "llc", "plc", "corp", "co", "st", "dr", "mr", "mrs", "ms", "no", "jr", "sr", "bv", "sa", "ag"}
_JUNK_INVESTOR = re.compile(r"(?i)^(?:mn|bn|m|b|k|0+)$|^\W|^(?:(?:japanese|indian|chinese|other|existing|new|local|foreign|regional|"
                            r"european|african|several|various|international|private|institutional)\s+)?(?:lenders|investors|banks|backers|participants)$")


def clean_investor(name: str) -> Optional[str]:
    """The party an investor string names, or None when it names none. A sentence tail glued after a full stop
    ("Partech. Happy Pay") is cut back to the firm before it; "Ghana: British International Investment" loses its
    country label; an amount unit ("Mn"), a section label or a bare descriptor ("Japanese Lenders") is dropped."""
    n = name.strip()
    if _JUNK_INVESTOR.search(n):
        return None
    if ": " in n:
        head, _, tail = n.partition(": ")
        if not (countries_in_text(head) and len(head.split()) <= 2 and tail.strip()):
            return None
        n = tail.strip()
    for m in re.finditer(r"([\w&.'’ -]+?)\.\s+(?=[A-Z])", n):
        last = re.split(r"\s+", m.group(1).strip())[-1].lower().rstrip(".")
        if len(last.replace(".", "")) <= 1 or "." in last or last in _ABBREV_BEFORE_STOP:
            continue
        head = n[:m.end(1)].strip()
        if not head or len(head.split()) > 5 or countries_in_text(head) or _JUNK_INVESTOR.search(head):
            return None
        return head
    return n


def drop_investor_fragments(names: list) -> list:
    """An investor string that is another listed investor's name plus a stray word or two ("Visa Makes" beside "Visa")
    is a clipped sentence, not a party. It is dropped and the record kept, because the named investor is real."""
    cleaned, seen = [], set()
    for n in names:
        c = clean_investor(n) if isinstance(n, str) else n
        if c is None or (isinstance(c, str) and c.lower() in seen):
            continue
        seen.add(c.lower() if isinstance(c, str) else c)
        cleaned.append(c)
    names = cleaned
    clean = [normalise_name(n).split() for n in names if isinstance(n, str) and n.strip() and not _not_a_party(n)]
    kept = []
    for n in names:
        if isinstance(n, str) and _not_a_party(n):
            words = normalise_name(n).split()
            if any(k and words[:len(k)] == k and len(words) - len(k) <= 2 for k in clean):
                continue
        kept.append(n)
    return kept


# A target that is only a capacity and an asset noun ("1GW solar farm") names nobody; it is named after its owner.
_ANONYMOUS_ASSET = re.compile(r"(?i)^(?:a\s+|an\s+|the\s+)?\d[\d.,]*\s?(?:MWp?|GW|kW)\s+(?:solar(?:\s+PV)?|wind|hydro(?:power)?|gas|battery|PV)"
                              r"(?:\s+(?:farm|system|plant|park|project|power\s+plant|installation))?$")
# Power generated for the buyer's own sites, to cut its energy bill: the company's capital spending, not a financing.
_OWN_USE_POWER = re.compile(r"(?i)\b(?:reduce|cut|lower|offset|save)\s+(?:its\s+|their\s+)?(?:energy|power|electricity|fuel)\s+(?:costs?|bills?|spend)\b"
                            r"|\b(?:captive|behind-the-meter|self-generation|own\s+use|on-site)\b")


def name_anonymous_asset(target: Optional[str], buyer: Optional[str]) -> Optional[str]:
    """"Zimplats 185MW Solar PV project" for an asset known only by its size, or None when the target already names it."""
    if not isinstance(target, str) or not isinstance(buyer, str) or not buyer.strip():
        return None
    t = re.sub(r"(?i)^(?:a|an|the)\s+", "", target.strip())
    if not _ANONYMOUS_ASSET.match(t) or normalise_name(buyer) in normalise_name(t):
        return None
    if t.lower().endswith(" pv"):
        t += " project"                                  # "185MW Solar PV" names a technology, not an asset
    return f"{buyer.strip()} {t}"


def owner_prefixed_asset(deal: dict) -> bool:
    """True when the target is a size-only asset already named after its buyer ("Zimplats 185MW Solar PV project")."""
    target, buyer = deal.get("target"), deal.get("buyer")
    if not isinstance(target, str) or not isinstance(buyer, str) or not buyer.strip():
        return False
    t, b = target.strip(), buyer.strip()
    return t.lower().startswith(b.lower() + " ") and bool(_ANONYMOUS_ASSET.match(t[len(b):].strip()))


# Headline praise and capacity in front of a project's name: "Landmark 300MW Aysha Wind Farm" -> "Aysha Wind Farm".
_PRAISE_PREFIX = re.compile(r"^(?:(?:Landmark|Flagship|Historic|Record|Mega|Major|Massive)\s+)+(?:\d[\d.,]*\s?(?:MWp?|GW|MW)\s+)?")
_PROJECT_NAME = re.compile(r"^[A-Z][\w'’-]*(?:\s+[\w'’-]+)*\s+(?:Wind\s+Farm|Solar\s+(?:Farm|Plant|Park|Project)|"
                           r"(?:Power|Hydro(?:power)?|Gas)\s+(?:Plant|Project|Station)|Plant|Project|Port|Dam|Refinery|"
                           r"Terminal|Corridor\s+Project)$")
_CONTROL_OF = re.compile(r"(?i)^(?:full\s+|majority\s+|minority\s+|controlling\s+)?(?:control|stake|ownership)\s+(?:of|in)\s+(?=[A-Z])")


_BORROWER_AFTER_DESCRIPTORS = re.compile(
    r"^(?:(?:Top|Leading|Largest|Biggest|Major|Premier)\s+)?(?:[A-Z][\w'’-]+\s+){0,2}"
    r"(?i:lender|bank|insurer|brewer|miner|developer|operator|producer)\s+"
    r"(?P<name>[A-Z][\w&.'’-]*(?:\s+[A-Z][\w&.'’-]*){0,2})\s+"
    r"(?i:snags|secures|gets|lands|nabs|obtains|receives|signs|wins)\b")


def _borrower_after_descriptors(title: str) -> Optional[str]:
    """The borrower of a loan headline that opens with descriptor words and a role noun ("Top Congo Lender Rawbank
    Snags $100 Million ATF Finance Facility"), where the subject patterns found no target. A country or a descriptor
    word is never the borrower."""
    m = _BORROWER_AFTER_DESCRIPTORS.match(title or "")
    if not m:
        return None
    name = m.group("name").strip()
    if name.lower() in _WORLD_COUNTRIES or name.lower() in {c.name.lower() for c in COUNTRIES} or _is_description_word(name):
        return None
    return name


def extract_deal(title: str, snippet: str = "", *, published: Optional[str] = None,
                 publisher: str = "", url: str = "", publisher_url: str = "", country_hint: Optional[str] = None,
                 africa_source: bool = False,
                 rates: Optional[Callable[[str, Optional[int]], Optional[float]]] = None) -> Optional[dict]:
    """A structured deal from one headline (and its snippet), or None if it reports no transaction."""
    title = re.sub(r"\s+", " ", unicodedata.normalize("NFC", title or "")).strip()
    if publisher and title.endswith(" - " + publisher):
        title = title[: -len(publisher) - 3]
    if len(title) < 12:
        return None
    # Political-party leadership handovers are not company acquisitions. In particular,
    # "takes over [party] chairmanship" must not match the corporate "takes over" pattern.
    if re.search(r"(?i)\b(?:chairmanship|party\s+chair(?:man|person)?|regional\s+chair(?:man|person)?|party\s+leadership)\b", title) \
            and re.search(r"(?i)\b(?:unseated|elected|wins?|takes?\s+over|replaces?|succeeds?|appointed)\b", title):
        return None
    text = f"{title}. {snippet or ''}"

    # A country used only as a GDP/economy comparison is not the deal's location.
    # This matters for global companies appearing in African publishers' feeds:
    # e.g. "Anthropic raises ... more than Zimbabwe's whole economy".
    comparison = re.search(
        r"(?i)\b(?:more than|larger than|bigger than|greater than|exceeds?|surpasses?|"
        r"compared with|compared to|equivalent to|the size of)\b",
        title,
    )
    if comparison and countries_in_text(title[comparison.end():]) and not countries_in_text(title[:comparison.start()]):
        from src.data.african_companies import countries_of_companies
        prefix_countries = countries_of_companies(title[:comparison.start()])
        prefix_mentions_africa = re.search(
            r"(?i)\b(?:africa|african|afrique|africain|africaine|áfrica|africano|africana)\b",
            title[:comparison.start()],
        )
        if not prefix_countries and not prefix_mentions_africa:
            return None

    # A headline may say only that an investor "backs" a company while the source
    # description confirms a completed minority/majority equity investment. In
    # that case, normalize the wording for extraction but preserve the real title
    # and URL in the returned evidence. Do not promote generic endorsements.
    backing = re.match(r"(?is)^(?P<buyer>.+?)\s+backs\s+(?P<target>.+?)\s*$", title)
    explicit_equity_evidence = re.search(
        r"(?i)\b(?:(?:minority|majority|strategic)\s+)?(?:equity\s+)?investment\b|"
        r"\b(?:equity\s+)?stake\b|\bshareholding\b",
        snippet or "",
    )
    if backing and explicit_equity_evidence:
        buyer = backing.group("buyer").strip(" ,.;:'’\"-")
        raw_target = backing.group("target").strip(" ,.;:'’\"-")
        target = _clean_name(raw_target) or raw_target
        countries = [country.iso2 for country in countries_in_text(text)]
        target_countries = [country.iso2 for country in countries_in_text(raw_target)]
        primary_country = target_countries[0] if target_countries else (countries[0] if countries else None)
        based = re.search(
            r"(?i)\b((?:[A-Z][A-Za-zÀ-ÿ'’.-]*\s+){0,3}[A-Z][A-Za-zÀ-ÿ'’.-]*)-based\b",
            snippet or "",
        )
        if based:
            for country in countries_in_text(based.group(1)):
                if country.iso2 not in countries:
                    countries.append(country.iso2)
        if buyer and target and countries:
            stage = "completed" if re.search(
                r"(?i)\b(has made|made|completed|has completed|invested|has invested)\b",
                snippet or "",
            ) else "announced"
            control_match = _MAJORITY.search(text)
            deal = {
                "deal_type": "equity_funding",
                "stage": stage,
                "round": None,
                "target": target,
                "buyer": buyer,
                "seller": None,
                "investors": [buyer],
                "amount": None,
                "currency": None,
                "amount_usd": None,
                "stake_pct": None,
                "control": control_match.group(1).lower() if control_match else None,
                "implied_valuation_usd": None,
                "reported_valuation_usd": None,
                "sector": classify_sector(text),
                "country": primary_country,
                "countries": countries,
                "announced": published,
                "headline": title,
                "sources": [{
                    "publisher": publisher, "url": url, "publisher_url": publisher_url or None, "date": published,
                    "title": title, "stage": stage,
                }],
            }
            deal["id"] = deal_id(deal)
            return deal

    if sum(ch.isupper() for ch in title) > 0.6 * sum(ch.isalpha() for ch in title):
        return None                               # ALL-CAPS headlines carry no name boundaries
    # Public-sector calls for private investment are solicitations, not evidence
    # that a transaction has occurred. Keep this narrow so genuine company raises
    # (for example, "X seeks investment") remain eligible for extraction.
    if re.match(
        r"(?i)^\s*(?:FG|federal government|government|ministry(?:\s+of\s+[\w&-]+){0,4})"
        r"\s+seeks?\s+(?:private\s+)?investment\s+in\b",
        title,
    ):
        return None
    if _NOT_A_DEAL.search(title) or _NON_TRANSACTION.search(title) or _CHARITABLE.search(title):
        return None
    from src.engines.deal_quality import HONOUR_INVESTITURE
    if HONOUR_INVESTITURE.search(title) or HONOUR_INVESTITURE.search(snippet or ""):
        return None                               # an honour conferred on a person ("invests X as Fellow"), not funding
    if (_INDIAN_MARKET.search(title) or _YEARLY_SPEND.search(title) or _AGGREGATE_STAT.search(title)
            or _PAYOUT.search(title) or _COLON_COMMENTARY.search(title)):
        return None
    if title.rstrip().endswith("?") or re.match(r"(?i)(why|how|what|should|could|can|will|is|are|does|do|opinion|analysis|explainer)\b", title):
        return None
    norm = _normalise_case(title)
    # "Nigerian fintech Kuda", "Kenya's agritech startup Twiga": the description before a company name hides it
    # from the name patterns. The country stays in the full text, which places the deal.
    norm = _DESCRIBED_NAME.sub("", norm)
    # "Swala Oil and Gas (Tanzania) Plc": the parenthesised country is part of the company's name in print, but it breaks
    # the name patterns. It stays in the full text, which places the deal.
    norm = re.sub(r"\s*\((?!(?:Proprietary|Pty|Private|Public|Pvt)\))(?:[A-Z][a-z]+(?:\s[A-Z][a-z]+)?)\)(?=\s+(?:Plc|PLC|Ltd|Limited)\b)", "", norm)
    match = None
    for deal_type, rx in _PATTERNS:
        m = rx.search(norm)
        if m:
            match = (deal_type, m)
            break
    if match is None:
        return None
    deal_type, m = match
    # "Spiro Raises $100m in Africa's Largest Investment in Mobility": a company raising money at the start of
    # the headline is the subject, whatever a later phrase matched.
    if m.start() > 0:
        lead_raise = _LEADING_RAISE.match(norm)
        if lead_raise:
            deal_type, m = "equity_funding", lead_raise
    subj = _clean_name(m.groupdict().get("subj"))
    obj = _clean_name(m.groupdict().get("obj"))
    if subj and subj.split()[-1].lower() in _DANGLING_END:
        return None                                  # a headline fragment, not a company
    # "acquire 49% of Mozambican flour miller Merec Industries": the capitalised object stopped at the demonym;
    # the company is the name after its lowercase description.
    raw = m.groupdict().get("obj") or ""
    if raw and (not obj or _is_place(raw) or raw.lower() in _DEMONYM_WORDS or _is_place_only(raw)):
        after = re.match(rf"\s+(?P<d>(?:[a-z][\w'’-]*\s+){{1,4}})(?P<n>{NAME})", norm[m.end("obj"):])
        described = after and any(w in _ROLE_WORDS or w in _DESCRIPTOR_WORDS for w in after.group("d").split())
        if described and _clean_name(after.group("n")):
            obj = _clean_name(after.group("n"))
        else:
            # "49% of Mozambique's largest flour miller": described, not named.
            only = re.match(r"(?:['’]s)?\s+((?:[a-z][\w'’-]*\s*){1,4})", norm[m.end("obj"):])
            words = [w for w in (only.group(1).split() if only else [])
                     if not w.endswith("est") and w not in ("stake", "stakes", "shares", "in", "of", "the", "a")]
            if words and (words[-1] in _ROLE_WORDS or words[-1] in ("business", "businesses", "subsidiary", "unit")):
                obj = "Undisclosed " + " ".join(words)
    if not subj and not obj:
        return None

    # "raises" etc. must be about money: an amount or funding word right after the verb.
    if deal_type == "equity_funding" and not m.groupdict().get("obj"):
        after = re.sub(r"(?i)^\s*(?:about|over|around|nearly|almost|some|another|an\s+additional|additional|fresh|new|a\s+further)\s+",
                       "", norm[m.end(): m.end() + 45])
        lead = _AMOUNT_LEAD.match(after.lstrip())
        if lead and _PROJECT_WORD.match(after.lstrip()[lead.end():]):
            return None                              # "Gets N740bn upgrade": a project, not funding
        if not (_AMOUNT_PREFIXED.match(after.lstrip()) or _AMOUNT_SUFFIXED.match(after.lstrip())
                or re.search(r"(?i)^\W*(?:\S+\s+){0,3}?(funding|capital|round|seed|series|investment|"
                             r"financing|fonds|financement|investimento|pre-seed)", after)):
            return None
    # "X backs Y" is an endorsement unless money is attached ("backs Y with $5m").
    if deal_type == "equity_funding" and re.search(r"(?i)(?<!-)\b(backs|backed)\b", m.group(0)) \
            and not re.search(r"(?i)\bwith\s+(?:a\s+)?(?:US\$|\$|€|£|₦|N\d|R\d|KSh|USD|EUR)", text) \
            and not re.search(r"(?i)\b(?:(?:minority|majority|equity|strategic)\s+){0,2}investment\b|\b(?:equity\s+)?stake\b|\bshareholding\b", text):
        return None
    # Capital spending on a plant or project is not a transaction.
    if deal_type == "equity_funding" and m.groupdict().get("obj") and _CAPEX_AFTER.match(norm[m.end():]):
        return None
    vm = _VALUATION.search(title)
    valuation_amounts = parse_amounts(vm.group("a") or vm.group("b") or vm.group("c") or vm.group("d") or vm.group("e") or "") if vm else []
    deal_title = title[:vm.start()] + title[vm.end():] if vm else title
    # Amounts come from the headline only: a description's figures often refer to something else.
    best = deal_amount(deal_title)
    amounts = [best] if best else []
    amount, currency = amounts[0] if amounts else (None, None)
    if amount and _RUNNING_TOTAL.search(deal_title):
        amount = currency = None                 # "boosts CMFC funding to N3bn": the total so far, not the new money
    if deal_type == "ipo" and amount and not re.search(
            r"(?i)\b(?:(?:rais\w*|offer\w*|ipo)\s+(?:of\s+|worth\s+|up\s+to\s+)?|(?:listing|float)\s+(?:to\s+raise\s+)?)"
            r"(?:US\$|\$|€|£|₦|N\d|R\d|KSh|USD)"
            r"|(?:billion|million|bn|mn|m)\s+(?:[A-Za-z’']+\s+){0,3}(?:ipo|offer\w*|listing|float)\b"
            r"|\blaunch\w*\s+(?:an?\s+)?(?:US\$|\$|€|£|₦|R\d|KSh|USD)", deal_title):
        amount = currency = None                 # the figure is a company or asset value, not the offer size

    # Funding wording that is really debt or a fund close.
    backed = _BACKED.match(m.group("subj")) if m.groupdict().get("subj") else None
    if deal_type == "equity_funding" and _DEBT_WORDS.search(_PHYSICAL_FACILITY.sub(" ", title)) and not _ROUND.search(title):
        deal_type = "debt_financing"
    elif deal_type == "equity_funding" and not m.groupdict().get("obj") and _lender_or_project_raise(
            m.group("subj") if m.groupdict().get("subj") else "", title):
        deal_type = "debt_financing"               # a bank, or a project, "raises" money by borrowing
    elif deal_type == "equity_funding" and re.search(
            r"(?i)\b(?:with|via|through|in)\s+(?:an?\s+|its\s+)?(?:\S+\s+){0,2}?(?:ipo|initial\s+public\s+offering|listing|flotation)\b"
            r"|\bahead\s+of\s+(?:an?\s+|its\s+)?(?:\S+\s+)?listing\b(?=.*\braise)", title) and not _ROUND.search(title):
        deal_type = "ipo"                          # "aims to raise $5bn with October listing"
    if deal_type == "ipo" and amount and re.search(
            r"(?i)\b(?:bids?|orders?|demand|subscriptions?|oversubscri\w*|applications?)\b", deal_title) \
            and not re.search(r"(?i)\brais\w*\b", deal_title):
        amount = currency = None                 # "Gets $4.1 Billion Share Bids": investor demand, not the offer size
    if deal_type in ("equity_funding", "debt_financing") and _FUND_WORDS.search(title):
        deal_type = "fund_raise"
    # "X raises $5m" with no amount and no round is too vague to be a deal.
    if deal_type == "equity_funding" and m.groupdict().get("obj") is None and amount is None and not _ROUND.search(text):
        return None

    target = buyer = seller = None
    investors: list[str] = []
    if deal_type in ("acquisition",):
        buyer, target = subj, obj
    elif deal_type == "merger":
        buyer, target = subj, obj
    elif deal_type == "exit":
        seller, target = subj, obj
        buyer = _clean_name(m.groupdict().get("to"))
        raw_obj = (m.groupdict().get("obj") or "").strip()
        place = countries_in_text(raw_obj.split()[0]) if raw_obj else []
        if place and re.search(r"(?i)\b(operations?|business|unit|subsidiary|assets?|arm)$", raw_obj) and subj:
            target = f"{subj} {place[0].name}"         # "Holcim to sell Nigerian operations" -> "Holcim Nigeria"
    if deal_type in ("equity_funding", "fund_raise") and obj and re.search(r"\b(fund|vehicle)(\s+[IVX\d]+)?$", obj, re.IGNORECASE):
        deal_type = "fund_raise"                 # an LP commitment to a fund
        target, investors = obj, [subj] if subj else []
    elif deal_type == "equity_funding":
        if m.groupdict().get("obj"):           # "Investor backs Company"
            buyer, target = subj, obj
            investors = [subj] if subj else []
            # A commercial bank backing a company is lending unless the headline says equity.
            if subj and re.search(r"(?i)\b(?:bank|banque)\b", subj) and re.search(
                    r"(?i)\b(?:backs|backed|funds|funded|finances|financed|supports|supported)\b", m.group(0)) \
                    and not _ROUND.search(title) and not re.search(
                    r"(?i)\b(?:equity|stake|shares?|shareholding|seed|series)\b", title):
                deal_type = "debt_financing"
        else:                                    # "Company raises $X"
            target = subj
    elif deal_type == "debt_financing":
        if re.search(r"\b(lends?|lent|extends?|extended|provides?|provided|approves?|approved|grants?|granted|arranges?|"
                     r"disburses?|backs?|backed|invests?|invested|commits?|committed|finances?|financed|funds?|funded)\b",
                     m.group(0), re.IGNORECASE):
            buyer, target = subj, obj            # lender, borrower
        else:
            target, buyer = subj, obj            # borrower, lender
        withp = _clean_name(m.groupdict().get("with"))
        raw = (m.groupdict().get("subj") or "")
        if withp and _is_lender(subj):
            buyer, target = subj, withp          # "Afreximbank signs a facility with X": Afreximbank lends
        elif " and " in raw:                     # "MIDROC and IFC sign a $80m loan"
            a, b = (_clean_name(x) for x in raw.split(" and ", 1))
            if a and b:
                buyer, target = (a, b) if _is_lender(a) and not _is_lender(b) else (b, a) if _is_lender(b) else (None, None)
                if not target:
                    return None
        if buyer:
            investors = [buyer]
    elif deal_type == "fund_raise" and not target:
        target = subj                            # the fund (or its manager)
        lp = _clean_name(m.groupdict().get("lp"))
        if lp:
            investors = [lp]                     # limited partner / anchor investor
    elif deal_type == "ipo":
        target = subj
    elif deal_type == "joint_venture":
        buyer, target = subj, obj
    # "African Rating Agency Previously Identified as Potential Entrant": the words after the status verb describe the
    # target, they do not name it. Cut them off, and when what is left only describes a kind of company the target is
    # unnamed, so there is no company to record.
    if target:
        cut = _STATUS_CLAUSE.search(target)
        if cut:
            target = target[:cut.start()].strip(" ,;:-") or None
            if not target or set(normalise_name(target).split()) <= _DESCRIPTIVE_WORDS:
                return None
    if target:
        target, drop = fix_target(target)
        if drop:
            return None
    if target and _ASSET_TARGET.match(target.strip()):
        return None
    if target and quantifier_target(target):
        return None
    # Neither side identified: a generic noun as the company and no named counterparty.
    if target and _GENERIC_PARTY.match(target.strip()) and not (buyer or investors or seller):
        return None
    # A state backing an economy or a sector, with no company on the other side, is sovereign finance.
    if not target and _SOVEREIGN.match((buyer or (investors[0] if investors else "") or "").strip()):
        return None
    # Reject headline-level statistics and product/asset purchases that match a
    # transaction verb but are not private-market transactions. These checks run
    # after party extraction so they can use the complete headline and parsed type.
    if re.search(r"(?i)\b(?:more than|less than|over|under|at least|nearly|almost)\s+\d+(?:[.,]\d+)?\s?%\s+(?:of\s+)?", title) and re.search(r"(?i)\b(?:exports?|imports?|revenue|sales|market share|production)\b", title):
        return None
    if re.search(r"(?i)\b(?:best places to buy|buys? .*? (?:first-ever|first ever) .*? in .+|acquires? the .{0,50}\b(?:car|vehicle|lamborghini|ferrari|jet|yacht)\b)", title):
        return None
    if re.search(r"(?i)\b(?:skills? push|skills? training|educational institutions|sanitary standards|local crafters|refugee empowerment|digital economy|green transition and support small businesses)\b", title) and re.search(r"(?i)\b(?:EU|European Union|South Korea|government|Ecobank)\b", title):
        return None
    if target and target.lower() in _FOREIGN_DEMONYMS:
        named_asset = re.search(
            r"(?i)\b(?:gold|copper|lithium|platinum|iron ore|rare earth|diamond)\s+"
            r"(?:miner|producer|company|developer)\s+(?P<name>[A-Z][A-Z0-9&.-]{1,15})\b",
            title,
        )
        if named_asset:
            target = named_asset.group("name")
    if target and re.fullmatch(r"(?i)(?:more than(?: half)?|less than|the|a|an|growth|economy|pickups?|tractors?|shs\d+[a-z]*|n\$\s?\d+|ai)", target.strip()):
        return None

    # Reject currency fragments and sentence debris captured as the target (e.g. GH¢, Q1, "We").
    # For fund closes, recover the complete named fund rather than keeping only "Fund II".
    if target and re.fullmatch(r"(?i)(?:gh|q\d|1m|pe|vc|we|be|ii|iii|iv|v|vi|vii|viii|ix|x)", target.strip()):
        if deal_type == "fund_raise" and re.fullmatch(r"(?i)(?:ii|iii|iv|v|vi|vii|viii|ix|x)", target.strip()):
            if subj and re.search(r"(?i)\bfund\b", subj):
                target = f"{subj} {target}".strip()
            else:
                fund_name = re.search(r"(?i)(^.{1,100}?\bfund\s+(?:II|III|IV|V|VI|VII|VIII|IX|X|\d+))", title)
                if fund_name:
                    target = fund_name.group(1).strip()
                else:
                    return None
        else:
            return None
    # Broad corporate/public capital expenditure is not a financing transaction unless equity,
    # a fund close, a loan, or an explicit external investment instrument is stated.
    if deal_type == "equity_funding" and re.search(r"(?i)\b(?:invests?|invested|spends?|spent)\b", title):
        capex = re.search(r"(?i)\b(?:infrastructure replacement|road sector|water treatment plants?|new feeders?|substations?|connectivity|service quality|outgrower|restoring|rehabilitat\w*|replacement across|capital expenditure|capex)\b", title)
        external_instrument = re.search(r"(?i)\b(?:equity|stake|shares?|venture capital|funding round|series [A-H]|seed round|loan|credit facility|debt financing|fund close|fund raises?)\b", title)
        if capex and not external_instrument:
            return None
        if _OWN_USE_POWER.search(title) and not external_instrument:
            return None
    # Exclude non-dilutive grants, ordinary procurement contracts, and aggregate reports.
    if re.search(r"(?i)\bgrant\b", title) and not re.search(r"(?i)\b(?:loan|debt financing|credit facility)\b", title):
        return None
    if re.search(r"(?i)\b(?:lands?|wins?)\s+\$[\d.,]+[mbn]\b.{0,40}\b(?:rail|railway|locomotive|equipment|supply|procurement|contract)\s+deal\b", title):
        return None
    if re.search(r"(?i)\b(?:acquires?|buys?)\s+(?:six|five|four|three|\d+)\s+(?:new\s+)?(?:Boeing|Airbus|aircraft|airplanes?|planes?|vehicles?)\b", title):
        return None
    if re.search(r"(?i)\b(?:report|study|analysis)\b.*\b(?:startups?|companies)\s+(?:raise|raised|secure|secured|receive|received)\b.*\b(?:in|during)\s+20\d{2}\b", title) or re.search(r"(?i)\b(?:six|five|several|multiple)\s+(?:African|Nigerian|African tech)?\s*startups?\s+(?:secure|secured|raise|raised|receive|received)\b", title):
        return None
    if re.search(r"(?i)\b(?:ministry|government|department)\b", title) and re.search(r"(?i)\bbacks? private investment\b|\b(?:skills push|public policy|economic reforms)\b", title):
        return None
    # Economic outlooks, financing gaps and a company's own planned spending are not transactions.
    if re.search(r"(?i)\b(?:economic outlook|financing gap|funding gap|investment gap|must mobili[sz]e|planned investment)\b", title):
        return None
    if re.search(r"(?i)^cross river secures \$[\d.,]+m oil palm investment", title):
        return None
    # Weekly sector totals and public-sector programmes are not individual company deals.
    if re.search(r"(?i)\braises?\s+.{0,35}\bin week\s+\d+\b", title):
        return None
    if re.search(r"(?i)\b(?:skills? push|skills? training|educational institutions|sanitary standards|local crafters|refugee empowerment|digital economy|green transition and support small businesses|budget support loan|economic and green reforms|governance reforms|urban infrastructure|water security|economic reforms|TVET sector)\b", title) and re.search(r"(?i)\b(?:EU|European Union|South Korea|Canada|government|Ecobank|AfDB|African Development Bank|OPEC Fund|New Development Bank|Afreximbank)\b", title):
        return None
    # A parser can mistake a geographic descriptor for the acquired company
    # (e.g. "acquires South Africa-based parts provider Eventspec" -> "South Africa-based").
    if target and re.fullmatch(r"(?i).+-(?:based|founded|focused|headquartered|owned|listed)", target.strip()):
        recovered = _recover_target_from_title(title, deal_type)
        if recovered:
            target = recovered
        else:
            target = None
    # A parser can mistake the amount or a generic headline word for the investee/manager
    # (e.g. a fund's "$30 million first close" becoming target="Million"). Never persist
    # these fragments as company entities. For fund closes, the extracted subject is often
    # the actual manager; use it only when it is itself a non-generic name.
    if target and normalise_name(target) in {
        "million", "millions", "billion", "billions", "company", "unknown", "public",
        "first", "president", "presidente", "une", "fund", "n a", "na",
    }:
        fallback_target = _clean_name(subj) if deal_type == "fund_raise" and subj else None
        if fallback_target and normalise_name(fallback_target) not in {
            "million", "millions", "billion", "billions", "company", "unknown", "public",
            "first", "president", "presidente", "une", "fund", "n a", "na",
        }:
            target = fallback_target
        else:
            target = None
    if not target and not buyer:
        return None
    raw_subj = (m.groupdict().get("subj") or "").strip()
    if raw_subj and re.search(r"(?i)\b(air\s+force|navy|army|military|government|ministry|treasury|president|governor|"
                              r"minister|parliament|senate)\b", raw_subj):
        return None                              # state purchases and spending, not transactions
    # "Loan for Air Côte d'Ivoire's Airbus purchase": the possessor is the counterparty.
    raw_obj = (m.groupdict().get("obj") or "").strip()
    if raw_obj and re.search(r"(?:'s|’s)\s+\S", raw_obj) and re.match(
            r"(?i)\s+(purchase|acquisition|expansion|project|operations|unit|business|assets|plant|fleet)\b", norm[m.end():]):
        owner = _clean_name(re.split(r"(?:'s|’s)\s+", raw_obj, maxsplit=1)[0])
        if owner:
            if target == obj:
                target = owner
            obj = owner
    if raw_subj and not subj and (_is_place(raw_subj.split("'")[0].split("’")[0]) or _PUBLIC_SECTOR.search(raw_subj)):
        return None                              # governments and states: public spending, not deals
    if target and re.search(r"(?i)\b(central\s+bank|banque\s+centrale|reserve\s+bank|ministry|government|treasury)\b", target):
        return None                              # lending to a state is sovereign finance, not a company deal
    if deal_type in ("acquisition", "merger", "exit", "ipo", "fund_raise") and not target:
        return None                              # who or what changed hands must be named
    if any(_not_a_party(p) for p in (target, buyer, seller, *investors)):
        return None                              # "Don't Sell Your Votes": advice, not a transaction
    if deal_type == "fund_raise" and amount is None and not re.search(r"(?i)\b(first|final|second|third|interim|hard|\d(?:st|nd|rd|th))\s+close", title):
        return None
    # Bonds placed on a regional market are debt.
    if deal_type == "equity_funding" and re.search(r"(?i)\bsur\s+le\s+march[ée]\s+(?:de\s+l['’]\s*)?(?:uemoa|umoa|financier|obligataire|régional)"
                                                   r"|\b(?:à|a)\s+la\s+bourse\s+de\s+luxembourg|\beurobond|\bobligataire", title):
        deal_type = "debt_financing"
    # Financing needs evidence beyond a verb: an amount, or a named counterparty plus an investment word.
    if deal_type in ("equity_funding", "debt_financing"):
        if amount is None and not (_ROUND.search(text) or (obj and _EQUITY_EVIDENCE.search(text))):
            return None
        if deal_type == "equity_funding" and not target:
            return None                          # "X invests $Ym" with no investee: capital spending
        if deal_type == "equity_funding" and not m.groupdict().get("obj") and (_FUND_PURPOSE.search(title)
                                                                            or _FUND_FOR.search(title)):
            deal_type = "fund_raise"             # "raises $169m to back South African businesses"

    # "IFC-backed Ventures Platform raises $84M" (a fund): IFC is an LP in that fund. "TPG-backed Yoco secures
    # $100m" (a company): TPG is an existing shareholder, not shown to be in this deal, so it is kept apart.
    existing_backers = [n for n in _split_names(backed.group(1))] if backed else []
    if deal_type == "fund_raise" or _INVESTMENT_FIRM.search(target or ""):
        investors += [n for n in existing_backers if n not in investors]
        existing_backers = []
    if deal_type in ("equity_funding", "debt_financing"):
        fm = _FROM.search(_normalise_case(title))
        if fm:
            for n in _split_names(fm.group("list")):
                if n not in investors and n != target:
                    investors.append(n)
            if not buyer and investors:
                buyer = investors[0]
    lead = _LED_BY.search(_normalise_case(text))
    if lead:
        lead_name = _clean_name(lead.group("lead"))
        if lead_name and lead_name not in investors:
            investors.insert(0, lead_name)
        if deal_type == "equity_funding" and not buyer and lead_name:
            buyer = lead_name
    for pm in _PARTICIPATION.finditer(_normalise_case(text)):
        for n in _split_names(pm.group("list")):
            if n not in investors and n != target:
                investors.append(n)
    investors = investors[:12]

    stake = None
    sm = _STAKE.search(text)
    if sm:
        stake = _to_float(sm.group(1))
        if stake is not None and not (0 < stake <= 100):
            stake = None
    control = _MAJORITY.search(text)

    year = int(published[:4]) if published and published[:4].isdigit() else None
    usd = to_usd(amount, currency, year, rates) if amount and currency else None
    if usd is not None and usd < 50_000:
        return None                              # donations and micro-grants, not transactions
    if usd is not None and usd > _MAX_DEAL_USD:
        amount = currency = usd = None           # keep the transaction, drop the implausible figure
    implied = round(usd / (stake / 100), 0) if usd and stake and deal_type in ("acquisition", "equity_funding", "exit") else None
    reported_valuation = (to_usd(valuation_amounts[0][0], valuation_amounts[0][1], year, rates)
                          if valuation_amounts else None)

    clause = norm[max(0, m.start() - 25): m.end()]
    if _SPECULATIVE.search(clause):
        stage = "rumoured"
    elif _FORWARD.search(clause):
        stage = "announced"
    elif _COMPLETED.search(clause):
        stage = "completed"
    elif _ANNOUNCED.search(clause):
        stage = "announced"
    elif _COMPLETED.search(title):
        stage = "completed"
    else:
        stage = "announced"

    rnd = _ROUND.search(text)
    countries = [c.iso2 for c in countries_in_text(text)]
    # A regulator acronym is strong country evidence when it belongs to the supplied hint
    # (for example, CBK in a Kenya deal). Do not trust a country hint by itself.
    hinted_country = get_country(country_hint)
    if not countries and hinted_country and any(
        re.search(rf"(?<!\w){re.escape(acronym)}(?!\w)", text, re.IGNORECASE)
        for acronym in hinted_country.regulator_acronyms
    ):
        countries.append(hinted_country.iso2)
    # For cross-border deals, the primary country should describe the target, not simply
    # whichever country appears first (e.g. Kenya's Jiji buying Ghanaian-based Tonaton).
    raw_obj_for_country = (m.groupdict().get("obj") or "")
    # Use the raw target phrase before display-name cleanup; the resolver handles
    # demonym descriptors such as "Ghanaian-based".
    target_countries = [c.iso2 for c in countries_in_text(raw_obj_for_country)]
    primary_country = target_countries[0] if target_countries else (countries[0] if countries else None)
    # Placement needs evidence from the headline or source context: a named African country,
    # "Africa", or an Africa-based publisher. A search country hint alone is not enough.
    publisher_has_african_context = bool(countries_in_text(publisher)) or bool(
        re.search(r"\bafrica|\bafrique|\báfrica", publisher, re.IGNORECASE)
    )
    if not countries:
        # A major African company named without its country ("MTN agrees to buy IHS") places the deal.
        from src.data.african_companies import countries_of_companies
        countries = countries_of_companies(title)
        primary_country = primary_country or (countries[0] if countries else None)
        # "Fidelity Bank raises GHS1.65bn" is Ghana's bank, not the Nigerian one of the same name: the amount's own
        # currency outranks a company name that two markets share.
        if (cur := currency_country(title)) and countries and cur not in countries:
            countries, primary_country = [cur], cur
    if not countries and not (africa_source or publisher_has_african_context
                              or re.search(r"\bafrica|\bafrique|\báfrica", text, re.IGNORECASE)
                              or _debt_placed_by_lender(deal_type, title, country_hint)):
        return None

    # A final series numeral is not a fund name; recover the named fund from the headline.
    if target and re.fullmatch(r"(?i)(?:ii|iii|iv|v|vi|vii|viii|ix|x)", target.strip()):
        fund_marker = re.search(r"(?i)fund", title)
        if fund_marker:
            target = f"{title[:fund_marker.end()]} {target}".strip()
        elif deal_type == "fund_raise":
            return None

    # "Mobility for Africa" is a company: the name patterns stop at "for".
    if target and re.search(rf"\b{re.escape(target)}\s+for\s+Africa\b", title):
        target = f"{target} for Africa"
    # Checked on the final target, after descriptors such as "Ghanaian-based" have been resolved.
    if target and (_PLACE_OR_SECTOR_TARGET.match(target.strip()) or _is_place_only(target)):
        return None
    target = repair_target(target, title)               # "South African Fintech Tyme Bank" -> "Tyme Bank"
    if not_a_deal(title, target, deal_type):
        return None
    if deal_type == "equity_funding" and (kind := round_kind(title)):
        if kind == "public":
            return None                                 # sovereign and public finance is not a company deal
        deal_type = kind                                # a bond, listing or fund close reported like a round
    deal = {
        "deal_type": deal_type,
        "stage": stage,
        "round": re.sub(r"\s+", " ", rnd.group(1).lower()) if rnd and deal_type in ("equity_funding",) else None,
        "target": target,
        "buyer": buyer,
        "seller": seller,
        "investors": investors,
        **({"existing_backers": existing_backers} if existing_backers else {}),
        "amount": amount,
        "currency": currency,
        "amount_usd": usd,
        "stake_pct": stake,
        "control": control.group(1).lower() if control else None,
        "implied_valuation_usd": implied,
        "reported_valuation_usd": reported_valuation,
        "sector": classify_sector(text),
        "country": primary_country,
        "countries": countries,
        "announced": published,
        "headline": title,
        "sources": [{"publisher": publisher, "url": url, "publisher_url": publisher_url or None, "date": published, "title": title, "stage": stage}],
    }
    # "Moniepoint Gets Green Light to Acquire ...": the approval phrase is not the buyer, the subject before it is.
    if deal["deal_type"] in ("acquisition", "merger") and normalise_name(deal.get("buyer")) in _APPROVAL_WORDS:
        m = _APPROVED_BUYER.search(title)
        deal["buyer"] = _clean_name(m.group("subj")) if m else None
        if deal.get("investors") and normalise_name(str(deal["investors"][0])) in _APPROVAL_WORDS:
            deal["investors"] = [deal["buyer"]] if deal["buyer"] else []
    if deal["deal_type"] in ("acquisition", "merger") and deal.get("buyer"):
        deal["buyer"] = strip_approval_tail(deal["buyer"]) or None
    if (fix := facility_not_fund(deal)):
        deal.update(fix)
    if deal["deal_type"] in ("equity_funding", "debt_financing") and (fix := beneficiary_target_fix(deal)) \
            and "target" in fix:
        deal["target"] = fix["target"]
    from src.engines import deal_quality, deal_scope
    if (q := deal_quality.review(deal)):
        if "excluded" in q:
            return None
        deal.update(q)
    if deal.get("deal_type") == "equity_funding" and (named := name_anonymous_asset(deal.get("target"), deal.get("buyer"))):
        deal["target"] = named                           # an asset known only by its size takes its owner's name
    if deal_scope.exclusion(title, deal):                # spending and unnamed raises, judged on the repaired record
        return None
    if deal.get("deal_type") == "debt_financing" and not deal.get("target") and (named := _borrower_after_descriptors(title)):
        deal["target"] = named                           # "Top Congo Lender Rawbank Snags $100 Million ... Facility"
    deal["id"] = deal_id(deal)
    # Last-mile invariant: a series numeral alone is never a valid fund target.
    if deal["deal_type"] == "fund_raise" and re.fullmatch(r"(?i)(?:ii|iii|iv|v|vi|vii|viii|ix|x)", str(deal.get("target") or "").strip()):
        fund_marker = re.search(r"(?i)fund", str(deal.get("headline") or ""))
        if fund_marker:
            headline = str(deal["headline"])
            deal["target"] = f"{headline[:fund_marker.end()]} {deal['target']}".strip()
            deal["id"] = deal_id(deal)
        else:
            return None
    if _DESCRIPTIVE_TARGET.match(str(deal.get("target") or "").strip()):
        return None
    if isinstance(deal.get("target"), str):               # last look at the finished record: a clause or a cut subject
        fixed, drop = fix_target(deal["target"])
        if drop:
            return None
        if fixed != deal["target"]:
            deal["target"] = fixed
            deal["id"] = deal_id(deal)
    return deal


def deal_id(deal: dict) -> str:
    """Same transaction, same id: type, target (or buyer) and month."""
    # Some fund-raise patterns capture the trailing series numeral as the target.
    target = str(deal.get("target") or "")
    headline = str(deal.get("headline") or "")
    if deal.get("deal_type") == "fund_raise" and re.fullmatch(r"(?i)(?:ii|iii|iv|v|vi|vii|viii|ix|x)", target.strip()):
        fund_marker = re.search(r"(?i)fund", headline)
        if fund_marker:
            deal["target"] = f"{headline[:fund_marker.end()]} {target}".strip()
    who = normalise_name(deal.get("target") or deal.get("buyer"))
    month = (deal.get("announced") or "")[:7]
    # Acquisition, merger, funding, financing and exit reports about one company in one month are
    # usually one transaction seen from different sides.
    kind = "txn" if deal["deal_type"] in ("acquisition", "merger", "equity_funding", "debt_financing", "exit") \
        else deal["deal_type"]
    return hashlib.sha1(f"{kind}|{who}|{month}".encode()).hexdigest()[:16]


_STAGE_RANK = {"rumoured": 0, "announced": 1, "completed": 2}


def _merged_type(a: dict, b: dict) -> str:
    """One type for two reports of a transaction: control beats a stake, debt beats generic funding."""
    types = {a["deal_type"], b["deal_type"]}
    if len(types) == 1:
        return a["deal_type"]
    stake = a.get("stake_pct") or b.get("stake_pct")
    control = a.get("control") or b.get("control")
    if "acquisition" in types or "merger" in types:
        if control in ("majority", "controlling") or (stake and stake >= 50) or "exit" in types and not stake:
            return "merger" if "merger" in types else "acquisition"
        if "equity_funding" in types or (stake and stake < 50):
            return "equity_funding"
        return "merger" if "merger" in types else "acquisition"
    if "debt_financing" in types:
        return "debt_financing"
    return a["deal_type"]


def merge(existing: dict, new: dict) -> dict:
    """Combine two reports of one deal: keep known fields, the most advanced stage, every source. A reviewed record
    keeps every field a reviewer set; a new report only adds its sources, investors and countries."""
    if existing.get("reviewed_on"):
        return _merge_rest(dict(existing), existing, new)
    out = dict(existing)
    for k, v in new.items():
        # Review markers belong to the stored record; an incoming report never hides or re-points it.
        if k in ("sources", "investors", "countries", "id", "excluded", "merged_into"):
            continue
        if out.get(k) in (None, "", []) and v not in (None, "", []):
            out[k] = v
    out["deal_type"] = _merged_type(existing, new)
    if _STAGE_RANK.get(new.get("stage"), 0) > _STAGE_RANK.get(out.get("stage"), 0):
        # A later, firmer report (announced or completed after a rumour) carries the deal's real terms.
        upgraded = out.get("stage") == "rumoured"
        if upgraded and new.get("amount_usd"):
            for k in ("amount", "currency", "amount_usd", "headline"):
                if new.get(k) not in (None, ""):
                    out[k] = new[k]
        out["stage"] = new["stage"]
        if upgraded and new.get("announced"):
            # Talks are not an announcement: the deal dates from the firm report; the rumour is kept.
            out["first_reported"] = out.get("first_reported") or existing.get("announced")
            out["announced"] = new["announced"]
            return _merge_rest(out, existing, new)
    out = _merge_rest(out, existing, new)
    if new.get("announced") and (not out.get("announced") or new["announced"] < out["announced"]):
        out["announced"] = new["announced"]
    return out


def _merge_rest(out: dict, existing: dict, new: dict) -> dict:
    out["investors"] = list(dict.fromkeys((existing.get("investors") or []) + (new.get("investors") or [])))[:12]
    out["countries"] = list(dict.fromkeys((existing.get("countries") or []) + (new.get("countries") or [])))
    urls = {s.get("url") for s in existing.get("sources") or []}
    out["sources"] = list(existing.get("sources") or []) + [s for s in new.get("sources") or [] if s.get("url") not in urls]
    return out


def merge_all(deals: Iterable[dict], into: Optional[dict[str, dict]] = None) -> dict[str, dict]:
    store = dict(into or {})
    for d in deals:
        store[d["id"]] = merge(store[d["id"]], d) if d["id"] in store else d
    return store



# Report-level duplicates the exact id misses: a reworded target ("VC Firm Ventures Platform"),
# a different parsed type for one close, or reports either side of a month boundary.
_TXN_KINDS = (
    {"acquisition", "merger", "equity_funding", "debt_financing", "exit"},
    {"fund_raise", "equity_funding"},
)
_NAME_NOISE = {"vc", "firm", "fund", "funds", "pan", "african", "africa", "s", "the", "a", "new", "close", "first",
               "second", "final", "i", "ii", "iii", "iv", "v", "vi", "vii", "viii", "ix", "x"}


def _name_tokens(name: Optional[str]) -> set[str]:
    normalized = normalise_name(name)
    # Explicit institution aliases, not fuzzy acronym expansion.
    aliases = {
        "boi": "__bank_of_industry__",
        "bank of industry": "__bank_of_industry__",
        "afdb": "__african_development_bank__",
        "bad": "__african_development_bank__",
        "african development bank": "__african_development_bank__",
        "banque africaine de developpement": "__african_development_bank__",
        "terrahaptix": "__terra_industries__",       # renamed Terra Industries
        "terra": "__terra_industries__",
        "terra industries": "__terra_industries__",
        "frasers": "__frasers_group__",
        "sports direct parent": "__frasers_group__",
    }
    normalized = aliases.get(normalized, normalized)
    return {t for t in normalized.split() if t not in _NAME_NOISE and not _is_descriptor(t)}


def _same_transaction_name(a: dict, b: dict) -> bool:
    """Match target aliases and headline variants without relying on a single exact spelling."""
    ta, tb = _name_tokens(a.get("target")), _name_tokens(b.get("target"))
    if not ta or not tb:
        return False
    # Exact or contained names are strong evidence, even for short names like Jem or Kofa.
    if ta <= tb or tb <= ta:
        return True
    shared = ta & tb
    if shared:
        # Partial target-name overlap must be distinctive on both sides.
        distinctive = {t for t in shared if len(t) >= 4}
        if len(distinctive) >= 2 and min(len(shared) / len(ta), len(shared) / len(tb)) >= 0.5:
            return True

    # Some infrastructure targets are extracted inconsistently from short headlines.
    # In particular, reports about Kenya Pipeline Company have appeared as "Pipeline",
    # "25pc of Kenya Pipeline", and "Petroleum Pipeline Network". Only treat these as
    # aliases when both reports identify Kenya + a pipeline and the acquirer is the same.
    buyer_a, buyer_b = _name_tokens(a.get("buyer")), _name_tokens(b.get("buyer"))
    same_buyer = bool(buyer_a and buyer_b and (buyer_a <= buyer_b or buyer_b <= buyer_a))

    def kenya_pipeline_report(deal: dict) -> bool:
        text = " ".join(str(deal.get(field) or "") for field in ("target", "headline"))
        tokens = set(normalise_name(text).split())
        return "kenya" in tokens and "pipeline" in tokens

    if same_buyer and kenya_pipeline_report(a) and kenya_pipeline_report(b):
        return True

    # Two distinctive targets with no word in common are two companies ("Life Molecular Imaging" and
    # "SG Fleet Group"), however alike the headlines' verbs.
    if not (ta <= _GENERIC_ASSET_WORDS or tb <= _GENERIC_ASSET_WORDS):
        return False
    # Extraction can choose different target fragments from equivalent headlines.
    # Fall back to strong headline overlap; the caller still enforces compatible deal
    # types, date proximity, and amount agreement before accepting a duplicate.
    ha = _name_tokens(a.get("headline"))
    hb = _name_tokens(b.get("headline"))
    # Remove market/transaction vocabulary and amounts: those can match unrelated
    # facilities reported in the same country without identifying the same parties.
    headline_noise = {
        "africa", "african", "nigeria", "kenya", "ghana", "ethiopia", "morocco",
        "south", "million", "billion", "thousand", "usd", "zar", "kes",
        "loan", "loans", "financing", "facility", "facilities", "approve", "approves",
        "approved", "acquire", "acquires", "acquired", "buy", "buys", "bought",
        "stake", "deal", "deals", "investment", "invests", "invested", "project",
        "company", "group", "bank", "fund", "funding", "raises", "raised", "raise",
    }
    ha = {t for t in ha if t not in headline_noise and not t.isdigit()}
    hb = {t for t in hb if t not in headline_noise and not t.isdigit()}
    common_headline = ha & hb
    if len(common_headline) < 2 or not ha or not hb:
        return False
    return len(common_headline) / min(len(ha), len(hb)) >= 0.4


def _same_transaction_type(a: dict, b: dict) -> bool:
    """Allow type variants only when the headlines provide transaction-specific evidence."""
    types = {a.get("deal_type"), b.get("deal_type")}
    if len(types) <= 1:
        return True
    if types == {"debt_financing", "equity_funding"}:
        # These are usually distinct instruments even when the same company is involved.
        # Require at least two shared headline tokens beyond the target's name.
        ta, tb = _name_tokens(a.get("target")), _name_tokens(b.get("target"))
        ha = _name_tokens(a.get("headline")) - ta
        hb = _name_tokens(b.get("headline")) - tb
        shared = ha & hb
        return len(shared) >= 2
    if any(types <= kinds for kinds in _TXN_KINDS):
        return True
    if types != {"ipo", "equity_funding"}:
        return False
    evidence = re.compile(r"(?i)\b(?:ipo|initial public offering|listing|listed|stock exchange)\b")
    return bool(evidence.search(a.get("headline") or "") and evidence.search(b.get("headline") or ""))


# Words that mark a stage in one deal's life: agreed, approved or blocked by a regulator, completed.
_LIFECYCLE = re.compile(r"(?i)\b(complet\w*|conclud\w*|closes?|closed|finali[sz]\w*|approv\w*|clears?|cleared|consent\w*|halts?|"
                        r"halted|blocks?|blocked|rejects?|terminat\w*|signs?|signed|agreement|to\s+(?:sell|buy|acquire|exit|divest)|"
                        r"secures?\s+(?:new\s+)?deal|takes?\s+over|exit\w*)\b")
LIFECYCLE_WINDOW_DAYS = 400
_FOLLOW_ON = re.compile(r"(?i)\b(raises?|increases?|ups|tops?\s+up|extra|additional|further|remaining|rest\s+of|balance\s+of)\b"
                        r".{0,30}\bstake\b|\bstake\s+to\s+\d|\bdata\b")
_GENERIC_ASSET_WORDS = {"agreements", "agreement", "assets", "asset", "stake", "stakes", "portfolio", "business", "operations",
                        "unit", "majority", "minority", "controlling", "shares", "interest", "subsidiary", "subsidiaries",
                        "in", "of", "the", "a"}


def _lifecycle_match(a: dict, b: dict, gap: int) -> bool:
    """An announcement, a regulator's decision and the completion of one deal are reported months apart:
    "TotalEnergies to exit 10% of Renaissance JV" (January) and "TotalEnergies sells 10% stake in Renaissance
    oil licences for $800 million" (October). They are one transaction when the asset matches, a party
    matches, a report marks a stage, and no disclosed term (stake, amount) disagrees."""
    if gap > LIFECYCLE_WINDOW_DAYS or not ({a.get("deal_type"), b.get("deal_type")} <= {"acquisition", "merger", "exit"}):
        return False
    ha, hb = a.get("headline") or "", b.get("headline") or ""
    if not (_LIFECYCLE.search(ha) or _LIFECYCLE.search(hb)):
        return False
    # Buying more ("raises stake to 49%", "buys remaining stake") is a later transaction, not a stage of this one.
    if bool(_FOLLOW_ON.search(ha)) != bool(_FOLLOW_ON.search(hb)):
        return False
    ta, tb = _name_tokens(a.get("target")), _name_tokens(b.get("target"))
    if not (ta and tb and (ta <= tb or tb <= ta)) or ta <= _GENERIC_ASSET_WORDS or tb <= _GENERIC_ASSET_WORDS:
        return False                                    # "majority stake" or "agreement" names no asset

    def same(field: str) -> bool:
        x, y = _name_tokens(a.get(field)), _name_tokens(b.get(field))
        return bool(x and y and (x <= y or y <= x))

    def conflicts(field: str, tolerance: float) -> bool:
        x, y = a.get(field), b.get(field)
        return bool(x and y and abs(float(x) - float(y)) > tolerance * max(float(x), float(y)))

    if not (same("seller") or same("buyer")) or _stakes_differ(a, b) or conflicts("amount_usd", 0.2):
        return False
    if a.get("currency") and a.get("currency") == b.get("currency") and conflicts("amount", 0.2):
        return False                                    # N6.95bn and N16.35bn are different deals
    # A named counterparty on both sides that differs is a different deal (Chappal in 2024, Vaaris in 2026).
    for field in ("buyer", "seller"):
        if a.get(field) and b.get(field) and not same(field):
            return False
    return True


UNDISCLOSED_WINDOW_DAYS = 30


def _stakes_differ(a: dict, b: dict) -> bool:
    """Disclosed stakes more than a point apart ("24.76 per cent" and "25%" are one stake, rounded)."""
    x, y = a.get("stake_pct"), b.get("stake_pct")
    return bool(x and y and abs(float(x) - float(y)) > 1.0)


def _undisclosed_match(a: dict, b: dict, gap: int) -> bool:
    """A report that describes the company ("Helios to buy 49% of Mozambique's largest flour miller") and one
    that names it ("...of Mozambican flour miller Merec Industries") are one deal: same buyer or seller, same
    country, within a month, and no stake that disagrees."""
    undisclosed = [bool(re.match(r"(?i)undisclosed\b", str(d.get("target") or ""))) for d in (a, b)]
    if undisclosed.count(True) != 1 or gap > LIFECYCLE_WINDOW_DAYS:
        return False
    if gap > UNDISCLOSED_WINDOW_DAYS:
        # Months apart only when the description fits the named company ("Nigerian glass business" and
        # "Beta Glass") and a report marks a stage of the deal.
        hidden, named = (a, b) if undisclosed[0] else (b, a)
        described = _name_tokens(hidden.get("target")) - {"undisclosed"} - _GENERIC_ASSET_WORDS
        described -= {"business", "company", "firm", "group", "startup", "operator", "nigerian", "kenyan", "ghanaian",
                      "south", "african", "egyptian", "moroccan"}
        if not (described & _name_tokens(named.get("target"))) or not (
                _LIFECYCLE.search(a.get("headline") or "") or _LIFECYCLE.search(b.get("headline") or "")):
            return False
    ca = set(a.get("countries") or [a.get("country")]) - {None}
    cb = set(b.get("countries") or [b.get("country")]) - {None}
    if not (ca & cb):
        return False
    if _stakes_differ(a, b):
        return False
    for field in ("buyer", "seller"):
        x, y = _name_tokens(a.get(field)), _name_tokens(b.get(field))
        if x and y and (x <= y or y <= x):
            return True
    return False


def same_transaction(a: dict, b: dict) -> bool:
    """Conservative duplicate test: compatible type, close dates, and matching transaction identity."""
    try:
        gap = abs((date.fromisoformat(a["announced"][:10]) - date.fromisoformat(b["announced"][:10])).days)
    except (KeyError, TypeError, ValueError):
        return False
    types = {a.get("deal_type"), b.get("deal_type")}
    ipo_pair = (types == {"ipo", "equity_funding"} or (types == {"ipo"} and same_listing_company(a, b))) \
        and _same_transaction_type(a, b)
    if not _same_transaction_type(a, b):
        return False
    if strong_same_report(a, b):
        return True

    if _undisclosed_match(a, b, gap):
        return True
    if not _same_transaction_name(a, b):
        return False
    if _stakes_differ(a, b):
        return False                                    # 43% and 73.29% stakes are different deals
    # The same buyer and seller can do separate deals in different markets (Access Bank buying Standard
    # Chartered's Gambia and Tanzania units): reports placed in disjoint countries are different deals.
    ca, cb = set(a.get("countries") or [a.get("country")]) - {None}, set(b.get("countries") or [b.get("country")]) - {None}
    if ca and cb and not ca & cb:
        return False
    # Stored country lists can carry a stray market from an earlier merge; the countries the headlines
    # themselves name are the sharper test.
    ha = {c.iso2 for c in countries_in_text(a.get("headline") or "")}
    hb = {c.iso2 for c in countries_in_text(b.get("headline") or "")}
    if ha and hb and not ha & hb:
        return False

    # A rumour and the later agreed or completed deal between the same buyer and target are one
    # transaction, even months apart and at a different price: talks rarely end at the first figure.
    stages = {a.get("stage"), b.get("stage")}
    if "rumoured" in stages and len(stages) == 2 and gap <= 365 and types <= {"acquisition", "merger"}:
        ta, tb = _name_tokens(a.get("target")), _name_tokens(b.get("target"))
        ba, bb = _name_tokens(a.get("buyer")), _name_tokens(b.get("buyer"))
        if ta and tb and ba and bb and (ta <= tb or tb <= ta) and (ba <= bb or bb <= ba):
            return True

    if _lifecycle_match(a, b, gap):
        return True

    ua, ub = a.get("amount_usd"), b.get("amount_usd")
    if not ua or not ub:
        # IPO launch and listing reports can differ in disclosed offer size; accept only
        # when both headlines explicitly describe an IPO/listing, target identity matches,
        # and the reports fall within the normal 45-day window.
        if ipo_pair and gap <= 45:
            return True
        # When an amount is missing, prefer an exact/contained target plus the same buyer.
        # Some genuine rewordings omit the counterparty in one headline, so also accept
        # strong overlap in the remaining headline words. Strip target names and generic
        # transaction vocabulary first; a shared country or "acquires stake" is not enough.
        ta, tb = _name_tokens(a.get("target")), _name_tokens(b.get("target"))
        ba, bb = _name_tokens(a.get("buyer")), _name_tokens(b.get("buyer"))
        same_buyer = bool(ba and bb and (ba <= bb or bb <= ba))
        same_target = bool(ta and tb and (ta <= tb or tb <= ta))
        # Exact target plus the same buyer can safely cover a slightly later follow-up.
        # Keep the wider window limited to this strongest identity match.
        if same_buyer and gap <= 7:
            # The transaction-name matcher already passed above; a matching buyer
            # provides strong corroboration when one publisher omits the amount.
            return True
        if same_target and same_buyer and gap <= 10:
            return True
        if gap > 7:
            return False
        # Do not turn commentary or explicit warnings about a hypothetical deal into
        # transaction duplicates merely because the target and topic overlap.
        hypothetical = re.compile(r"(?i)\b(?:don['’]t|do not|cautions?|warning|warns?|should not|urged to|wants? to buy|plans? to buy|proposes? to buy)\b")
        if hypothetical.search(a.get("headline") or "") or hypothetical.search(b.get("headline") or ""):
            return False
        noise = {
            "africa", "african", "nigeria", "kenya", "ghana", "ethiopia", "morocco",
            "south", "million", "billion", "thousand", "usd", "zar", "kes", "rand",
            "loan", "loans", "financing", "facility", "facilities", "approve", "approves",
            "approved", "acquire", "acquires", "acquired", "buy", "buys", "bought",
            "stake", "deal", "deals", "investment", "invests", "invested", "project",
            "company", "group", "bank", "fund", "funding", "raises", "raised", "raise",
            "announces", "announced", "completes", "completed", "plans", "planned",
        }
        ha = _name_tokens(a.get("headline")) - ta - noise
        hb = _name_tokens(b.get("headline")) - tb - noise
        shared = {token for token in ha & hb if len(token) >= 4 and not token.isdigit()}
        return len(shared) >= 2

    # Deal reports may round or revise announced values (for example a planned IPO versus
    # its completed size). Keep the tolerance bounded to avoid merging unrelated rounds.
    if gap > 45 or abs(ua - ub) > 0.20 * max(ua, ub):
        return False
    return True


_INVESTMENT_OPPORTUNITY = re.compile(
    r"(?i)\b(?:investment\s+opportunit(?:y|ies)|project\s+seeking\s+(?:an?\s+)?investors?|"
    r"seeking\s+(?:a\s+)?strategic\s+investor|(?:woos|courts|seeks?|seeking|invites?|urges?|calls?\s+on)"
    r"\b.{0,120}\b(?:invest(?:ment|or|ors)?|capital|funding)\b)"
)


# A headline that reports a completed transaction, or a court case, is not a solicitation even when it also says
# "seeks capital" ("raises $20m as it seeks fresh capital for expansion"; "courts block investment").
_COMPLETED_OR_LEGAL = re.compile(
    r"(?i)\b(?:raises?|raised|secures?|secured|closes?|closed|acquires?|acquired|completes?|completed|bags?|lands?|"
    r"nets?|injects?|invested|commits?|committed|backs|backed|lawsuit|suit|injunction|ruling|rules|ruled|orders?|"
    r"blocks?|halts?)\b")


def is_investment_opportunity(deal: dict) -> bool:
    """Identify proposed investment solicitations without treating them as completed transactions."""
    if deal.get("record_type") == "investment_opportunity":
        return True
    if deal.get("record_type") == "transaction":
        return False
    headline = str(deal.get("headline") or "")
    return bool(_INVESTMENT_OPPORTUNITY.search(headline)) and not _COMPLETED_OR_LEGAL.search(headline)


def is_visible(deal: dict) -> bool:
    """A stored record that is neither merged nor excluded; consumers filter by record type."""
    return not deal.get("merged_into") and not deal.get("excluded")


def canonical_id(deal_id: str, store: dict[str, dict]) -> str:
    """Follow merged_into links to the record that absorbed a report."""
    seen = set()
    while deal_id in store and store[deal_id].get("merged_into") and deal_id not in seen:
        seen.add(deal_id)
        deal_id = store[deal_id]["merged_into"]
    return deal_id


def resolve_duplicates(new: Iterable[dict], existing: dict[str, dict]) -> list[dict]:
    """Re-key each new report onto a stored or earlier report of the same transaction, so merge() combines them."""
    seen = [e for e in existing.values() if is_visible(e)]
    out = []
    for d in new:
        target = canonical_id(d["id"], existing)
        if target != d["id"]:
            d = {**d, "id": target}
        elif d["id"] not in existing:
            match = next((e for e in seen if e["id"] != d["id"] and same_transaction(d, e)), None)
            if match:
                d = {**d, "id": match["id"]}
        out.append(d)
        seen.append(d)
    return out


# Older news searches return far more generic results than recent ones, so backfilled history has to
# clear a stricter bar before analysts see it. Each rule names why a record is held back.
_HISTORY_ASSET = re.compile(
    r"(?i)(?<!-)\b(?:buys?|bought|acquires?|acquired|purchases?|to buy|forced to buy|takes delivery of|commissions?|"
    r"invests? in|acquiert|achète|adquire|compra)\b.{0,60}?"
    r"\b(?:planes?|aircraft|jets?|airbus|boeing|vessels?|ships?|vans?|buses|trucks?|cars?|automobiles?|vehicles|land|"
    r"drugs|equipment|machines?|bungalow|houses?|mansions?|buildings?|tractors?|locomotives?|cows|cattle|cranes|"
    r"meters|scanners?|ride(?!-)|range rover|porsche|camaro|hummer|jeep|g[- ]wagon|mercedes|benz|suvs?|gadgets|"
    r"barges?|avions?|aviões|boeing|système|systèmes|navires?)\b"
    r"|(?<!-)\b(?:sells?|sold|to sell)\b.{0,40}?\b(?:cars?|automobiles?|mansions?)\b")
_HISTORY_PROGRAMME = re.compile(
    r"(?i)\b(?:famine|drought|relief|humanitarian|donat\w*|charit\w*|gospel|church|scholarships?)\b"
    r"|\bsupports? investment\b|\bgets\b.{0,30}\bboost\b|\b(?:sector|industry|economy)\b.{0,25}\b(?:gets|receives)\b"
    r"|\bbacks?\b.{0,40}\b(?:bid|plan|programme|program|initiative|strategy)\b|\bdisburses?\b"
    r"|\b(?:programme|program|initiative)\b.{0,20}\binvests?\b"
    r"|\binvests? in (?:public servants|people|youth|women|communities|content)\b"
    r"|\bvictims\b|\bto (?:fight|combat)\b|\bebola\b|\bprograma\b|\bcompulsor\w* acquire\b")
_HISTORY_NEGATION = re.compile(r"(?i)\b(?:will not|won't|not to|refuses? to|denies|deny|no longer|ban on|no plans?)\b"
                               r"|\bon loan\b|\breplacement\b")
# French "investit" also means to nominate a candidate or occupy a place ("le parti investit X", "l'armée
# investit Bangui"); as a transaction it is followed by an amount or by dans/en/au.
_HISTORY_INVESTIT = re.compile(
    r"(?i)\binvestit\b(?!\s+(?:dans|en|au|aux|à|plus|massivement|davantage|près|environ|quelque|un|une|des|"
    r"l['’]|le capital|\d|\S+\s+(?:millions?|milliards?)))")
_HISTORY_COMMENTARY = re.compile(r"(?i)^(?:meet the|how |why |what |top \d+|\d+ (?:things|ways|reasons)|on this day"
                                 r"|this is (?:how|why|what)|here(?:'s| is) (?:how|what)|(?:i|we) will\b)"
                                 r"|\b(?:must|should|needs? to) invest\b|: how\b|\btake advantage of\b|\byour dream\b"
                                 r"|, more$|\burged to\b|\badvises\b|\bclaims\b|^don['’]t\b|\bwhat (?:should|to make)\b")
# Publishers append their name after a bar ("... | The New Times", "... | Tourisme en Tunisie"), which
# must not count as the country of the story.
_BAR = re.compile(r"\s+\|\s+")


def _headline_proper(headline: str) -> str:
    """The story part of a headline: drop short section labels before a bar ("News | ...") and the
    publisher after it."""
    parts = _BAR.split(headline)
    while len(parts) > 1 and len(parts[0].split()) <= 2:
        parts = parts[1:]
    return parts[0]


_AFRICA_WORD = re.compile(r"(?i)\b(?:africa|african|afrique|africain\w*|áfrica|africano|congo)\b")
# A headline often leaves the market implicit ("Kitui Flour Mills to acquire Rafiki Millers"). The amount's
# currency, or the outlet that published it, then places the story in Africa.
_AFRICAN_CURRENCY = re.compile(
    r"(?:₦|\bN\$?\s?\d|\bKSh?s?\.?\s?\d|\bSh\.?\s?\d|\bRwf\s?\d|\bR\s?\d[\d.,]*\s?(?:m|bn|million|billion)\b|GH[¢₵]"
    r"|\b(?:FCFA|CFA|birr|cedis?|naira|rand|shillings?|kwacha|meticais|kwanzas?|UGX|TZS|KES|NGN|ZAR|EGP|MAD|TND)\b|جنيه)",
    re.IGNORECASE)
_AFRICAN_TLD = re.compile(
    r"(?i)\.(?:co\.za|co\.zw|co\.ke|co\.ug|co\.tz|co\.bw|com\.gh|com\.ng|ng|ke|gh|ug|tz|rw|zm|zw|mw|na|bw|ma|tn|dz|eg|sn|"
    r"ci|cm|bj|tg|bf|ml|ne|ga|cd|cg|ao|mz|mg|mu|et|so|sd|ly|gn|sl|lr|gm|cv|st|sz|ls|bi|dj|er|km|sc|mr|td|cf|gq)\b")
# National outlets whose names carry no country, city or "Africa" (those that do are recognised already).
_AFRICAN_OUTLETS = frozenset(o.lower() for o in (
    "Business Daily", "Businessday NG", "BusinessDay", "Nairametrics", "Punch Newspapers", "Vanguard News",
    "ThisDay", "THISDAYLIVE", "Daily Trust", "Leadership Newspapers", "The Nation Newspaper", "Channels Television",
    "Stears", "TechCabal", "Technext24.com", "Technext", "Techeconomy", "Ripples Nigeria", "Benjamindada",
    "WeeTracker", "Dabafinance", "MyJoyOnline", "Joy Online", "GhanaWeb", "Graphic Online", "Citi Newsroom",
    "The Standard", "The Standard Media Group", "Standard Media", "Capital FM Kenya", "The Star", "Nation",
    "The EastAfrican", "The East African", "Daily Monitor", "Nyasa Times", "Malawi24", "Mmegi Online",
    "Herald", "The Herald", "NewsDay", "The Chronicle", "New Era Live", "Lusaka Times", "Addis Fortune",
    "Moneyweb", "News24", "Fin24", "BusinessTech", "BusinessLIVE", "TimesLIVE", "Daily Maverick", "IOL",
    "Mail & Guardian", "Engineering News", "Mining Weekly", "MiningMX", "ITWeb", "MyBroadband", "TechCentral",
    "Ventureburn", "Bizcommunity", "Biznews", "The Citizen", "The New Times", "IGIHE", "Le360", "Hespress",
    "Médias24", "Medias24", "TelQuel", "Le Desk", "LesEco.ma", "Webmanagercenter", "Kapitalis", "La Presse",
    "Sika Finance", "Abidjan.net News", "Fratmat", "Linfodrome", "Koaci", "Seneweb", "Le Soleil", "Mali Actu",
    "AGENCE ECOFIN", "Ecofin", "Financial Afrik", "Rede Angola", "Expansão", "Novo Jornal", "Jornal de Angola",
    "Lexpress.mu", "Defimedia", "Ahram Online", "Daily News Egypt", "Enterprise", "Masrawy", "مصراوي",
    "اليوم السابع", "المصري اليوم", "الأهرام", "جريدة البورصة", "ايكونومي بلس", "بوابة الشروق",
))
# A publisher's location is weak evidence when the headline itself points elsewhere.
_FOREIGN_MARKET = re.compile(
    r"(?i)\b(?:U\.S\.|US|USA|American|UK|U\.K\.|British|Britain|London|India|Indian|China|Chinese|Saudi|Qatari?|UAE|"
    r"Emirati|Dubai|Abu Dhabi|Kuwait\w*|Bahrain\w*|Pakistan\w*|Australia\w*|New Zealand|Canad\w*|German\w*|"
    r"Italian|Italy|Spain|Spanish|Turk\w*|Japan\w*|Korea\w*|Brazil\w*|Mexic\w*|Europe\w*|Philippin\w*|"
    r"Malaysia\w*|Singapore\w*|Indonesia\w*|Vietnam\w*|Ukrain\w*|Russia\w*|Polish|Poland|Israel\w*|Irish|"
    r"Ireland|Dutch|Netherlands|Swiss|Switzerland|Swed\w*|Norw\w*|Danish|Denmark|Belgi\w*|Austria\w*|"
    r"Hong Kong|Taiwan\w*|Wall Street|Nasdaq|NYSE|Silicon Valley|Manhattan|Texas|California|New York|Toronto|"
    r"Mumbai|crore|Iraq\w*|Tajik\w*|Romania\w*|(?:South|North) Dakota)\b|السعودية|قطر|الإمارات|الكويت|البحرين|تركيا|الهند")


# "Nigerian-born Moove receives $10 million for India expansion": the plain demonym already places a story (see
# countries_in_text), but the hyphenated forms did not, so an African company with a foreign expansion read as foreign.
_AFRICAN_DEMONYM = re.compile(
    r"(?i)\b(?:nigerian|kenyan|ghanaian|egyptian|moroccan|ethiopian|ugandan|tanzanian|rwandan|zambian|zimbabwean|senegalese|"
    r"ivorian|tunisian|cameroonian|malawian|namibian|mozambican|algerian|angolan|congolese|liberian|gambian|mauritian|"
    r"sudanese|libyan|somali|south\s+african|pan-african)-(?:born|based|founded|owned|headquartered|listed|backed)\b")


def _african_outlet(publisher: Optional[str]) -> bool:
    name = (publisher or "").strip(" -")
    return bool(name) and bool(countries_in_text(name) or _AFRICA_WORD.search(name) or _AFRICAN_TLD.search(name)
                               or name.lower() in _AFRICAN_OUTLETS)


def _african_party(names: Iterable[Optional[str]]) -> bool:
    """A party the investor registry places in Africa (e.g. Access Bank, Lagos)."""
    from src.engines.investors import registry_entry
    for name in names:
        entry = registry_entry(name) if name else None
        if entry and entry.hq and countries_in_text(entry.hq):
            return True
    return False


# A foreign word that only names where a company expands or who invests in it ("expands to Brazil", "for India expansion",
# "commitment from British International Investment") does not make the company foreign.
_FOREIGN_ROLE_BEFORE = re.compile(r"(?i)(?:\bexpan\w*\s+(?:in)?to\s+(?:the\s+)?|\b(?:enters?|entering|launch\w*\s+in|from|led\s+by|backed\s+by)\s+(?:the\s+)?(?:[A-Z][\w&.-]*\s+){0,2})$")
_FOREIGN_ROLE_AFTER = re.compile(r"(?i)^(?:[\w&.-]*\s+){0,3}?(?:expansion|investors?|investment|capital|funds?|ventures)\b")


def _foreign_market_in_deal(h: str) -> bool:
    """Whether a foreign market is named in a role that makes the deal foreign (not as a destination or an investor)."""
    for m in _FOREIGN_MARKET.finditer(h):
        before, after = h[max(0, m.start() - 40):m.start()], h[m.end():m.end() + 40]
        if _FOREIGN_ROLE_BEFORE.search(before) or _FOREIGN_ROLE_AFTER.match(after):
            continue
        return True
    return False


def _placed_in_africa(h: str, parties: Iterable[Optional[str]], publishers: Iterable[Optional[str]]) -> bool:
    from src.data.african_companies import countries_of_companies
    if countries_in_text(h) or _AFRICA_WORD.search(h) or _AFRICAN_CURRENCY.search(h) or _african_party(parties) \
            or countries_of_companies(h) or _AFRICAN_DEMONYM.search(h):
        return True
    return any(_african_outlet(p) for p in publishers) and not _foreign_market_in_deal(h)


_PROFILE_BILLIONAIRE = re.compile(r"(?i)\bbillionaire\b")
_UNPLACED_LARGE_USD = 100_000_000
# A development lender, or blended or development finance, is an African-lens signal even where no country is named
# ("British International Investment backs Allianz $1bn blended finance fund").
_DFI_SIGNAL = re.compile(
    r"(?i)\b(?:BII|British International Investment|IFC|EBRD|AfDB|Afreximbank|DFC|Proparco|FMO|DEG|Swedfund|Norfund|"
    r"Finnfund|BADEA|IsDB|EIB|AFC|Africa50|development finance|blended finance)\b")


def unplaced_foreign_exclusion(deal: dict) -> Optional[dict]:
    """A record with no country, nothing in its headline or parties that places it in Africa, and a sign that it is
    not an African deal: a billionaire-profile headline (the feed that brought "Sun Pharma closes $11.75bn deal"), or an
    amount of $100M or more that nothing connects to Africa. Publishers are ignored, because African outlets carry
    foreign stories, and so is a foreign name in the headline: a Danish or European investor in an African company is
    common. A small record with no African signal is kept ("IFC discloses $15m investment in Verod fund")."""
    if deal.get("country") or deal.get("countries"):
        return None
    headline = _headline_proper(deal.get("headline") or "").replace("-", " ")      # "Tanzania-Zambia railway"
    parties = [deal.get(k) for k in ("target", "buyer", "seller")] + list(deal.get("investors") or [])
    if not headline or _placed_in_africa(headline, parties, []) or _DFI_SIGNAL.search(headline):
        return None
    if _PROFILE_BILLIONAIRE.search(headline) or (deal.get("amount_usd") or 0) >= _UNPLACED_LARGE_USD:
        return {"excluded": "reclassified: no African country or market in the report: not an African deal"}
    return None


_EQUITY_WORD = re.compile(r"(?i)\b(?:stakes?|shares?|equity|majority|minority|shareholding)\b")
_DEVELOPMENT_LENDER = re.compile(r"\b(?:IFC|BII|FMO|Proparco|DEG|Norfund|AfDB|EBRD|Swedfund|IDB|BOAD|Afreximbank)\b")


def history_exclusion(headline: str, parties: Iterable[Optional[str]] = (),
                      publishers: Iterable[Optional[str]] = (), *, placed_by_operator: bool = False) -> Optional[str]:
    """Why a backfilled (historical) headline is not trustworthy enough to show, or None if it is. A company backfill
    sets placed_by_operator: the operator named the company and its African country, so the headline need not name an
    African place; every other check still applies."""
    h = _headline_proper(headline or "")
    if not placed_by_operator and not _placed_in_africa(h, parties, publishers):
        return "historical quality gate: no African market in the headline or its source"
    # A company bought by stake is a company deal even when a product word follows ("majority stake in Artyon drugs").
    asset = _HISTORY_ASSET.search(h)
    if asset and not _EQUITY_WORD.search(asset.group(0)):
        return "historical quality gate: asset purchase, not a company transaction"
    # "Carrefour Medical gets $21 million IFC boost": a development lender financing a company is not aid.
    programme = _HISTORY_PROGRAMME.search(h)
    if programme and not _DEVELOPMENT_LENDER.search(programme.group(0)):
        return "historical quality gate: grant, aid or programme, not a transaction"
    if _HISTORY_NEGATION.search(h) or _HISTORY_INVESTIT.search(h):
        return "historical quality gate: no transaction stated"
    if _HISTORY_COMMENTARY.search(h):
        return "historical quality gate: commentary, not a transaction"
    return None

# ── Local store ───────────────────────────────────────────────────────────────

def load_deals() -> dict[str, dict]:
    return load_json(DEALS_PATH, dict)


def save_deals(store: dict[str, dict]) -> None:
    save_json(DEALS_PATH, store)


# ── Queries ───────────────────────────────────────────────────────────────────

def search(deals: Iterable[dict], q: str = "", country: Optional[str] = None, deal_type: Optional[str] = None,
           sector: Optional[str] = None, since: Optional[str] = None, until: Optional[str] = None,
           investor: Optional[str] = None, min_usd: Optional[float] = None, max_usd: Optional[float] = None,
           stage: Optional[str] = None, limit: int = 100) -> list[dict]:
    """Deals matching every given filter, newest first."""
    qn = normalise_name(q)
    inv = normalise_name(investor) if investor else ""
    c = get_country(country) if country else None
    out = []
    for d in deals:
        if c and c.iso2 not in (d.get("countries") or [d.get("country")]):
            continue
        if deal_type and d.get("deal_type") != deal_type:
            continue
        if stage and d.get("stage") != stage:
            continue
        if sector and d.get("sector") != sector:
            continue
        if since and (d.get("announced") or "") < since:
            continue
        if until and (d.get("announced") or "9999") > until:
            continue
        amount = d.get("amount_usd")
        if min_usd and (amount is None or amount < min_usd):      # a minimum of 0 is no filter, as before
            continue
        if max_usd is not None and (amount is None or amount > max_usd):
            continue
        if inv and not any(inv in normalise_name(n) for n in [d.get("buyer"), *(d.get("investors") or [])] if n):
            continue
        if qn:
            hay = normalise_name(" ".join(filter(None, [d.get("target"), d.get("buyer"), d.get("seller"),
                                                        d.get("headline"), *(d.get("investors") or [])])))
            if not all(t in hay for t in qn.split()):
                continue
        out.append(d)
    out.sort(key=lambda d: d.get("announced") or "", reverse=True)
    return out[:limit]


def _region(iso2: Optional[str]) -> Optional[str]:
    c = get_country(iso2) if iso2 else None
    return c.region if c else None


def comparables(deals: Iterable[dict], *, sector: Optional[str] = None, country: Optional[str] = None,
                deal_type: Optional[str] = None, amount_usd: Optional[float] = None,
                exclude_id: Optional[str] = None, limit: int = 15) -> dict:
    """
    Deals most like the reference (sector, country, type, size), with a transparent
    similarity score, plus size and implied-valuation statistics over the matches.
    """
    region = _region(country)
    scored = []
    for d in deals:
        if d.get("id") == exclude_id:
            continue
        score, why = 0.0, []
        if sector and d.get("sector") == sector:
            score += 3; why.append("same sector")
        if deal_type and (d.get("deal_type") == deal_type or
                          {deal_type, d.get("deal_type")} <= {"acquisition", "merger"}):
            score += 2; why.append("same deal type")
        if country and country in (d.get("countries") or []):
            score += 2; why.append("same country")
        elif region and _region(d.get("country")) == region:
            score += 1; why.append("same region")
        if amount_usd and d.get("amount_usd"):
            ratio = d["amount_usd"] / amount_usd
            if 1 / 3 <= ratio <= 3:
                score += 2; why.append("similar size")
            elif 0.1 <= ratio <= 10:
                score += 1; why.append("same order of magnitude")
        if score >= 3:
            scored.append({**d, "similarity": score, "why": why})
    scored.sort(key=lambda d: (d["similarity"], d.get("announced") or ""), reverse=True)
    top = scored[:limit]
    sizes = sorted(d["amount_usd"] for d in top if d.get("amount_usd"))
    vals = sorted(d["implied_valuation_usd"] for d in top if d.get("implied_valuation_usd"))

    def stats(xs: list[float]) -> Optional[dict]:
        if not xs:
            return None
        q = statistics.quantiles(xs, n=4) if len(xs) >= 2 else [xs[0]] * 3
        return {"n": len(xs), "min": xs[0], "p25": round(q[0]), "median": round(statistics.median(xs)),
                "p75": round(q[2]), "max": xs[-1]}

    return {"reference": {"sector": sector, "country": country, "deal_type": deal_type, "amount_usd": amount_usd},
            "deals": top, "size_usd": stats(sizes), "implied_valuation_usd": stats(vals),
            "method": "similarity = 3 same sector + 2 same type + 2 same country (1 same region) "
                      "+ 2 within 3x size (1 within 10x); deals scoring 3 or more"}


# ── Two reports of one transaction that the name test misses ─────────────────
# Outlets describe the same deal differently: "UMG" and "Universal Music Group", "Leading Nigerian Studio ROK" and
# "ROK", a round reported once by its lead ("CardinalStone leads investment in Arnergy Solar") and once by its size
# ("Arnergy raises $18M"). These count as one transaction only on strong evidence: the same kind of deal within
# two weeks (an exit and an acquisition within three days), the same distinctive target once descriptions are set
# aside, and no conflicting fact (a different named buyer or seller, amounts more than 50% apart, a different stake,
# different countries). A listing needs the exact same company ("Dangote" is not "Dangote Petroleum Refinery").


_TXN_WORDS = {
    "ma": re.compile(r"(?i)\b(acqui[rs]\w*|buys?|bought|purchas\w*|takes?\s+over|takeover|sells?|sold|divest\w*|exits?|"
                     r"stake|merg\w*|rach[eè]te\w*|c[eè]de\w*|adquir\w*|compra\w*)\b"),
    "funding": re.compile(r"(?i)\b(rais\w*|invest\w*|funding|round|secur\w*|backs?|leads?|seed|series|l[eè]ve\w*|"
                          r"financ\w*|loan|debt|facility|ipo|listing|lists?|debut\w*)\b"),
    "fund_raise": re.compile(r"(?i)\b(close[sd]?|closing|fund|raises?|commitment|anchors?)\b"),
}


def _inv():
    from src.engines import investors
    return investors

_GENERIC_TARGET_WORDS = {"additional", "shares", "share", "stake", "stakes", "development", "network", "expansion", "venture",
           "ventures", "fund", "funds", "business", "operations", "unit", "assets", "asset", "project", "company",
           "group", "holdings", "bank", "insurance", "capital", "partners", "national", "first", "standard",
           "united", "general", "international", "global", "new", "option", "interest", "majority", "minority",
           "portfolio", "subsidiary", "subsidiaries", "names", "pipeline", "energy", "power", "oil", "gas", "mining"}
_JUNK_PARTY_WORDS = {"investors", "investor", "consortium", "ceo", "public", "local", "nigerians", "kenyans",
                    "shareholders", "government", "gov", "govt", "state", "option", "why", "popular", "presidential",
                    "candidate", "tycoon", "billionaire", "firm", "group"}

def _report_core(n):
    return _name_tokens(n) - {"s"}

def _distinctive(tokens):
    return any(len(t) >= 3 and t not in _GENERIC_TARGET_WORDS for t in tokens)


_STATUS_WORDS = {"state", "owned", "plc", "limited", "ltd"}


def same_listing_company(a: dict, b: dict) -> bool:
    """Two IPO reports name one company: the same name, or a name that differs only by a market or status word
    ("Fidelity Bank" and "Fidelity Bank Ghana", "Misr Life Insurance" and "State-owned Misr Life Insurance").
    "Dangote" and "Dangote Cement" are two companies, so an extra business word never qualifies."""
    ta, tb = _report_core(a.get("target")), _report_core(b.get("target"))
    if not ta or not tb:
        return False
    if ta == tb:
        return True
    small, big = (ta, tb) if len(ta) < len(tb) else (tb, ta)
    extra = big - small
    return small < big and _distinctive(small) and all(t in _STATUS_WORDS or bool(countries_in_text(t)) for t in extra)

def _junk_party(p):
    if not p:
        return True
    toks = set(normalise_name(p).split())
    return not _inv().split_names(p) or toks <= _JUNK_PARTY_WORDS | {t for t in toks if _is_descriptor(t)}

def _party_match(x, y):
    nx, ny = normalise_name(x), normalise_name(y)
    if not nx or not ny:
        return False
    if nx == ny or _inv().canonical(x) == _inv().canonical(y):
        return True
    tx, ty = set(nx.split()), set(ny.split())
    if (tx <= ty or ty <= tx) and _distinctive(tx & ty):
        return True
    sx, sy = nx.replace(" ", ""), ny.replace(" ", "")
    if min(len(sx), len(sy)) >= 4 and (sx in sy or sy in sx):
        return True
    for short, long_ in ((x, y), (y, x)):
        words = [w for w in re.split(r"[\s&-]+", long_) if w and w[0].isalpha()]
        if re.fullmatch(r"[A-Z]{2,6}", short.strip()) and len(words) >= 2 and "".join(w[0] for w in words).upper().startswith(short.strip()):
            return True
    return False

_LP_COMMITMENT = re.compile(r"(?i)\b(?:commits?|committed|invests?|invested|anchors?|anchored)\s+(?:\S+\s+){0,3}?"
                            r"(?:in|into|to)\b|\bsecures?\s+(?:\S+\s+){1,3}?from\s+[A-Z]")


def _lp_commitment(headline: Optional[str]) -> bool:
    return bool(_LP_COMMITMENT.search(headline or ""))


def _close_stage(headline: Optional[str]) -> Optional[str]:
    m = re.search(r"(?i)\b(first|second|third|final|interim|hard)\s+close\b", headline or "")
    return m.group(1).lower() if m else None


def _acronym(name: Optional[str]) -> str:
    words = [w for w in re.split(r"[\s-]+", name or "") if w and w.lower() not in {"of", "and", "the", "&", "for"}]
    return "".join(w[0] for w in words).upper() if len(words) >= 2 else ""


def _fund_brand_match(a: dict, b: dict) -> bool:
    """Two fund-raise reports name the same house: a shared distinctive word ("Kuramo"), an abbreviation
    ("CFM" for Climate Fund Managers, "DPI" for Development Partners International), or one record's name
    appearing in the other's headline ("Ninety One secures $404m for Africa Credit Opps Fund 3")."""
    ta, tb = a.get("target") or "", b.get("target") or ""
    ca, cb = _report_core(ta), _report_core(tb)
    if _distinctive(ca & cb):
        return True
    for x, y in ((ta, tb), (tb, ta)):
        if x.strip() and _acronym(y) == re.sub(r"[^A-Za-z]", "", x).upper() and len(x.strip()) >= 2:
            return True
    for name, core, other in ((ta, ca, b.get("headline")), (tb, cb, a.get("headline"))):
        text = f" {normalise_name(other or '')} "
        words = set(text.split())
        key = {t for t in core if len(t) >= 3 and t not in _GENERIC_TARGET_WORDS}
        phrase = normalise_name(name)
        if (key and key <= words) or (len(phrase) >= 6 and f" {phrase} " in text):   # "SA-H2 Fund"
            return True
    return False


def _same_fund_close(a: dict, b: dict, gap: int) -> Optional[bool]:
    """True or False when both reports describe a fund close; None to fall back to the general rules.

    One fund's close is reported by the manager, the fund and its investors, often weeks apart and under
    different names. Matching is by house (_fund_brand_match), the same close stage, compatible amounts and a
    window of up to 120 days when the amounts agree; the identical article republished is always one close."""
    ha, hb = normalise_name(a.get("headline")), normalise_name(b.get("headline"))
    if ha and ha == hb:
        return True
    # One LP's commitment ("Proparco commits $5m to Novastar fund", "Fund II secures $12m from Proparco") beside
    # the fund's own raise by the same house is part of that raise.
    la, lb = _lp_commitment(a.get("headline")), _lp_commitment(b.get("headline"))
    if la != lb:
        lp, fund = (a, b) if la else (b, a)
        ul, uf = lp.get("amount_usd"), fund.get("amount_usd")
        if ul and uf and uf >= ul * 1.5 and gap <= 120 and _fund_brand_match(a, b):
            return True
    sa, sb = _close_stage(a.get("headline")), _close_stage(b.get("headline"))
    if sa and sb and sa != sb:
        return False
    ua, ub = a.get("amount_usd"), b.get("amount_usd")
    # "DPI closes $112 million Nclude fund" and "Nclude Fund raises over $112M": the same house and the same amount
    # (within 1%) within a week are one close even when neither report names its stage.
    if not (sa and sb) and _fund_brand_match(a, b) and ua and ub and max(ua, ub) / min(ua, ub) <= 1.01 \
            and abs((date.fromisoformat(a["announced"][:10]) - date.fromisoformat(b["announced"][:10])).days) <= 7:
        return True
    if not (sa and sb) or not _fund_brand_match(a, b):
        return None
    if ua and ub and max(ua, ub) / min(ua, ub) > 1.5 and not _names_close_size(a, b):
        return False
    agree = bool(ua and ub) and max(ua, ub) / min(ua, ub) <= 1.1
    if gap > (120 if agree else 60 if not (ua and ub) else 14):
        return False
    xa, xb = set(a.get("countries") or [a.get("country")]) - {None}, set(b.get("countries") or [b.get("country")]) - {None}
    return not (xa and xb and not xa & xb)


def _names_close_size(a: dict, b: dict) -> bool:
    """One LP's commitment reported beside the fund's close: "EIB invests $37.5m in Tanmiya fund as it reaches $130m
    close" names the larger record's amount in its own headline, so both are the same close."""
    big, small = (a, b) if (a.get("amount_usd") or 0) >= (b.get("amount_usd") or 0) else (b, a)
    amount, cur = big.get("amount"), big.get("currency")
    return bool(amount) and any(c == cur and abs(v - amount) <= max(1.0, amount * 0.01)
                                for v, c in parse_amounts(small.get("headline") or ""))


# ── African scope ─────────────────────────────────────────────────────────────
# Africa-focused publishers also carry world business news ("DoorDash to acquire Instacart", "Proparco backs green
# finance in Türkiye"), and a few syndicate a global wire under an African edition ("... By Investing.com").
_AFRICAN_TEXT = re.compile(
    r"(?i)\b(?:afri\w*|afr[eé]xim\w*|sub-saharan|uemoa|umoa|cemac|ecowas|cedeao|sadc|comesa|eac|sahel|maghreb|"
    r"fcfa|cfa|naira|cedis?|kwacha|birr|ksh|kes|zar|ghs|ugx|tzs|nollywood|afdb|boad|bdeac|badea|ecobank|brvm|"
    r"bvmac|ngx|jse|nse|victoria\s+falls|[áa]frica\w*|"
    r"lagos|abuja|nairobi|mombasa|cairo|alexandria|accra|kumasi|johannesburg|cape\s+town|durban|casablanca|rabat|"
    r"tangier|abidjan|dakar|kigali|kampala|lusaka|harare|bulawayo|addis|windhoek|gaborone|maputo|luanda|kinshasa|"
    r"douala|yaound[eé]|tunis|algiers|tripoli|khartoum|mogadishu|djibouti|antananarivo|port\s+louis|lom[eé]|"
    r"cotonou|ouagadougou|bamako|niamey|conakry|freetown|monrovia|banjul|libreville|brazzaville|n'djamena|"
    r"sud-africain\w*|nig[eé]rian\w*|k[eé]nyan\w*|marocain\w*|s[eé]n[eé]galais\w*|ivoirien\w*|camerounais\w*|"
    r"[eé]gyptien\w*|tunisien\w*|alg[eé]rien\w*|congolais\w*|ghan[eé]en\w*|b[eé]ninois\w*|togolais\w*)\b")
_FOREIGN_NAMES = (r"(?:the\s+)?(?:US|U\.S\.|United\s+States|Canada|Japan|India|Brazil|T[üu]rkiye|Turkey|Saudi(?:\s+Arabia)?|UAE|"
                  r"Dubai|China|UK|United\s+Kingdom|Britain|Germany|Spain|Italy|Portugal|Sweden|Norway|Denmark|Finland|"
                  r"Australia|Singapore|Indonesia|Pakistan|Vietnam|Philippines|Mexico|Colombia|Argentina|Chile|Peru|"
                  r"Ukraine|Russia|Korea|Europe|Latin\s+America|LatAm|Asia)")
# Where the deal happens, not who takes part: "green finance in Türkiye", "footprint into Canada", "Japan's Umios".
# "US$", "British DFI" and "Canadian entrepreneur" describe money or an investor and do not count.
_FOREIGN_PLACE = re.compile(rf"\b(?:in|into|across)\s+{_FOREIGN_NAMES}\b(?!\$)|\b{_FOREIGN_NAMES}[’']s\s+[A-Z]")
_GLOBAL_WIRES = re.compile(r"(?i)investing\.com")


def _deal_titles(deal: dict) -> list[str]:
    return [deal.get("headline") or ""] + [s.get("title") or "" for s in deal.get("sources") or []]


def african_text_link(deal: dict) -> bool:
    """Any of the deal's headlines names an African country, city, currency, region or institution."""
    return any(_AFRICAN_TEXT.search(t) or re.search(r"\bN\$|\bR\s?\d", t) or countries_in_text(t.replace("-", " "))
               for t in _deal_titles(deal))


def foreign_only(deal: dict) -> bool:
    """Nothing in the reports places the deal in Africa, and they place it elsewhere: a foreign country named, or
    only a global wire carried it. Callers still keep it when a party is a known African company."""
    if african_text_link(deal):
        return False
    titles = _deal_titles(deal)
    publishers = [f"{s.get('publisher') or ''} {s.get('url') or ''}" for s in deal.get("sources") or []]
    wire_only = bool(publishers) and all(_GLOBAL_WIRES.search(p) or _GLOBAL_WIRES.search(t)
                                         for p, t in zip(publishers, titles[1:] or titles))
    return wire_only or any(_FOREIGN_PLACE.search(t) for t in titles)


_ABBR_SKIP = {"of", "and", "the", "&", "for", "de", "la", "du", "des", "et"}


def abbreviates(short: Optional[str], full: Optional[str]) -> bool:
    """`short` is an abbreviation of `full` made from the start of each word, in order: "ShafDB" for
    "Shelter Afrique Development Bank", "CFM" for "Climate Fund Managers", "Afrexim" for "African Export-Import"."""
    s = re.sub(r"[^a-z0-9]", "", (short or "").lower())
    words = [w for w in re.split(r"[\s-]+", re.sub(r"[^\w\s-]", "", (full or "").lower())) if w and w not in _ABBR_SKIP]
    if len(s) < 3 or len(words) < 2 or " " in (short or "").strip() or len(s) >= len("".join(words)):
        return False

    def fits(i: int, j: int) -> bool:          # s[i:] from words[j:], each word giving a non-empty prefix
        if j == len(words):
            return i == len(s)
        w = words[j]
        return any(s[i:i + k] == w[:k] and fits(i + k, j + 1) for k in range(1, min(len(w), len(s) - i) + 1))
    return fits(0, 0)


# Instruments a company issues again and again for the same sum (commercial paper series, bond tranches): a repeat
# months later is a new issue, not a late report of the first.
_REPEAT_ISSUE = re.compile(r"(?i)\b(?:commercial\s+papers?|cps?|bonds?|notes|sukuk|eurobond|tranche|series\s+\d|"
                           r"treasury|rights\s+issue|placing|placement|syndicated)\b")
_REPORT_NOISE = {"million", "billion", "thousand", "raises", "raised", "raise", "secures", "secured", "funding",
                 "round", "investment", "invests", "invest", "expand", "expands", "expansion", "scale", "grow",
                 "to", "for", "in", "its", "the", "a", "an", "and", "of", "with", "as", "from", "across", "into",
                 "africa", "african", "startup", "fintech", "company", "firm", "new", "us", "usd", "m", "mn", "bn"}
LATE_REPORT_WINDOW_DAYS = 365
DEBT_LATE_REPORT_WINDOW_DAYS = 300  # shorter for loans: a borrower often signs the same facility again a year later
REPUBLISHED_WINDOW_DAYS = 120


def _investor_sets(d: dict) -> list[str]:
    names = [n for n in (d.get("investors") or []) if not _junk_party(n)]
    if not names and not _junk_party(d.get("buyer")) and d.get("deal_type") == "equity_funding":
        names = [d["buyer"]]
    return names


def _headline_words(d: dict) -> set[str]:
    words = set(normalise_name(d.get("headline")).split()) - _report_core(d.get("target")) - _REPORT_NOISE
    return {w for w in words if len(w) >= 4 and not any(ch.isdigit() for ch in w)}


def _markets_disagree(a: dict, b: dict) -> bool:
    """Reports placed in different markets, by their stored countries or by the countries their headlines name
    (Access Bank buying Standard Chartered in Tanzania, then in The Gambia)."""
    sa, sb = set(a.get("countries") or [a.get("country")]) - {None}, set(b.get("countries") or [b.get("country")]) - {None}
    if sa and sb and not sa & sb:
        return True
    ha = {c.iso2 for c in countries_in_text(a.get("headline") or "")}
    hb = {c.iso2 for c in countries_in_text(b.get("headline") or "")}
    return bool(ha and hb and not ha & hb)


def _late_re_report(a: dict, b: dict, gap: int) -> bool:
    """One round or deal reported again months later ("Swoop raises $7.3 million seed" in April, "Swoop Raises
    $7.3M, Builds Super App" in October): the same target, the same figure, and something that ties the reports
    together, a shared investor, the same round, or the same story in the headline. Reports naming different
    investors (BII's $5m and IFC's $5m in ARC Ride) or a different round, and repeat issues such as commercial
    paper series, stay separate. A loan is treated the same way ("Veenocks secures $81.9m Afreximbank loan" in
    February and again in November), from $1m and within 300 days."""
    if gap <= 14 or gap > LATE_REPORT_WINDOW_DAYS or a.get("deal_type") != b.get("deal_type"):
        return False
    if a.get("deal_type") not in {"equity_funding", "acquisition", "merger", "exit", "debt_financing"}:
        return False
    ua, ub = a.get("amount_usd"), b.get("amount_usd")
    if not (ua and ub) or max(ua, ub) / min(ua, ub) > 1.02:
        return False
    if a.get("deal_type") == "debt_financing" and (min(ua, ub) < 1_000_000 or gap > DEBT_LATE_REPORT_WINDOW_DAYS):
        return False                                    # small figures repeat by chance; loans renew each year
    ca, cb = _report_core(a.get("target")), _report_core(b.get("target"))
    # "Jem" and "Jem HR": one name inside the other, the same round and figure, is the same company.
    if not ca or not cb or not (ca <= cb or cb <= ca) or not _distinctive(ca & cb):
        return False
    if _REPEAT_ISSUE.search(a.get("headline") or "") or _REPEAT_ISSUE.search(b.get("headline") or ""):
        return False
    ra, rb = (str(a.get("round") or "").lower().strip(), str(b.get("round") or "").lower().strip())
    if ra and rb and ra != rb:
        return False
    if _stakes_differ(a, b):
        return False
    for f in ("buyer", "seller"):
        if a.get("deal_type") != "equity_funding" and not _junk_party(a.get(f)) and not _junk_party(b.get(f)) \
                and not _party_match(a.get(f), b.get(f)):
            return False
    ia, ib = _investor_sets(a), _investor_sets(b)
    shared_investor = any(_party_match(x, y) for x in ia for y in ib) or any(
        _report_core(n) and _report_core(n) <= set(normalise_name(other.get("headline")).split())
        for names, other in ((ia, b), (ib, a)) for n in names)
    if ia and ib and not shared_investor and not (ra and ra == rb):
        return False                                    # different named backers: different rounds
    if shared_investor or (ra and ra == rb):
        return True
    if a.get("deal_type") != "equity_funding" and any(
            not _junk_party(a.get(f)) and _party_match(a.get(f), b.get(f)) for f in ("buyer", "seller")):
        return True
    return len(_headline_words(a) & _headline_words(b)) >= 2


def _fund_vehicle_re_report(a: dict, b: dict, gap: int) -> bool:
    """One close of a fund or funding vehicle stored once as a fund raise and once, from a later article, as the
    company's equity round ("Sistema.bio secures USD 53 M for FarmCarbon Climate Finance Fund" in March, "Sistema.bio
    raises $53m to make cheap clean energy affordable" in July). The same company name, a figure that agrees to within
    two percent and is at least $10M, the same market, and no different named backers. Smaller figures are left alone,
    because a company can raise the same small amount twice."""
    if {a.get("deal_type"), b.get("deal_type")} != {"fund_raise", "equity_funding"} or gap > LATE_REPORT_WINDOW_DAYS:
        return False
    ua, ub = a.get("amount_usd"), b.get("amount_usd")
    if not (ua and ub) or min(ua, ub) < 10_000_000 or max(ua, ub) / min(ua, ub) > 1.02:
        return False
    ca, cb = _report_core(a.get("target")), _report_core(b.get("target"))
    if not ca or not cb or not (ca <= cb or cb <= ca) or not _distinctive(ca & cb):
        return False
    if _markets_disagree(a, b) or _stakes_differ(a, b):
        return False
    if _REPEAT_ISSUE.search(a.get("headline") or "") or _REPEAT_ISSUE.search(b.get("headline") or ""):
        return False
    ia, ib = _investor_sets(a), _investor_sets(b)
    if ia and ib and not any(_party_match(x, y) for x in ia for y in ib):
        return False                                    # different named backers: different closes
    return True


def _republished(a: dict, b: dict, gap: int) -> bool:
    """The same article indexed again under a later date: identical headline, same kind of deal, within months."""
    if gap > REPUBLISHED_WINDOW_DAYS or a.get("deal_type") != b.get("deal_type"):
        return False
    ha, hb = normalise_name(a.get("headline")), normalise_name(b.get("headline"))
    if not ha or ha != hb or len(ha.split()) < 5:
        return False
    ua, ub = a.get("amount_usd"), b.get("amount_usd")
    return not (ua and ub and max(ua, ub) / min(ua, ub) > 1.02)


def _buyer_names_target(a: dict, b: dict, gap: int) -> bool:
    """One acquisition reported under the business bought and under its owner ("Uber Buys Out Glovo" and "Uber to
    Acquire Delivery Hero's Food Delivery Business ... Including Glovo Kenya"): the same buyer within a week, and
    one report's target named in the other's headline."""
    ma = {"acquisition", "merger"}
    if gap > 7 or a.get("deal_type") not in ma or b.get("deal_type") not in ma:
        return False
    if _junk_party(a.get("buyer")) or _junk_party(b.get("buyer")) or not _party_match(a.get("buyer"), b.get("buyer")):
        return False
    if _stakes_differ(a, b):
        return False
    ua, ub = a.get("amount_usd"), b.get("amount_usd")
    if ua and ub and max(ua, ub) / min(ua, ub) > 1.2:
        return False
    for x, y in ((a, b), (b, a)):
        core = _report_core(x.get("target")) - _GENERIC_ASSET_WORDS
        if core and _distinctive(core) and core <= set(normalise_name(y.get("headline")).split()):
            return True
    return False


def _buyer_through_its_owner(a: dict, b: dict, gap: int) -> bool:
    """One acquisition credited to a company in one report and to its unit in another ("Payaza acquires Seesail" and
    "Payaza's ShopAza Acquires ... Seesail"): the same target within a week, different buyers, and one report's buyer
    named in the other's headline."""
    ma = {"acquisition", "merger"}
    if gap > 7 or a.get("deal_type") not in ma or b.get("deal_type") not in ma:
        return False
    if not _party_match(a.get("target"), b.get("target")) or _junk_party(a.get("target")):
        return False
    if _junk_party(a.get("buyer")) or _junk_party(b.get("buyer")) or _party_match(a.get("buyer"), b.get("buyer")):
        return False
    if _stakes_differ(a, b):
        return False
    ua, ub = a.get("amount_usd"), b.get("amount_usd")
    if ua and ub and max(ua, ub) / min(ua, ub) > 1.2:
        return False
    for x, y in ((a, b), (b, a)):
        core = _report_core(x.get("buyer"))
        if core and _distinctive(core) and core <= set(normalise_name(y.get("headline")).split()):
            return True
    return False


def _same_facility(a: dict, b: dict, gap: int) -> bool:
    """One loan reported under two names: the lender, the project company or the sponsor as the target ("Afreximbank" and
    "AMUFERT" for one $1.45bn financing). The figure must agree to within half a percent, the reports fall within a
    week, and the market and sector do not disagree. Then either a party ties them (one record's target is the other's
    buyer or investor, or they share an investor) or the figure is $100M or more, in one sector, and nothing contradicts it. Two
    facilities of the same size from different lenders ("NEXIM and Afreximbank" against "Sterling Bank and Proparco",
    each $30M) have no party in common and stay separate."""
    if a.get("deal_type") != "debt_financing" or b.get("deal_type") != "debt_financing" or gap > 7:
        return False
    ua, ub = a.get("amount_usd"), b.get("amount_usd")
    if not ua or not ub or min(ua, ub) < 10_000_000 or abs(ua - ub) / max(ua, ub) > 0.005:
        return False
    if _markets_disagree(a, b):
        return False
    if a.get("country") and b.get("country") and a["country"] != b["country"]:
        return False
    backers = lambda d: [n for n in (d.get("investors") or []) + [d.get("buyer")] if n and not _junk_party(n)]
    ba, bb = backers(a), backers(b)
    tied = (any(_party_match(a.get("target"), n) for n in bb) or any(_party_match(b.get("target"), n) for n in ba)
            or any(_party_match(x, y) for x in ba for y in bb))
    if tied:
        return True
    if ba and bb:
        return False                     # each names lenders and they differ: two facilities
    if a.get("sector") and b.get("sector") and a["sector"] != b["sector"]:
        return False
    return min(ua, ub) >= 100_000_000


def _squash(name: Optional[str]) -> str:
    return re.sub(r"[^a-z0-9]", "", normalise_name(name))


def _same_target_name(a: dict, b: dict) -> bool:
    """The two records name one target: the same distinctive words, or the same letters ("MonRemit", "Mon Remit")."""
    sa, sb = _squash(a.get("target")), _squash(b.get("target"))
    if len(sa) >= 5 and sa == sb:
        return True
    ca, cb = _report_core(a.get("target")), _report_core(b.get("target"))
    return bool(ca and cb and (ca <= cb or cb <= ca) and _distinctive(ca & cb))


def _shared_report_same_target(a: dict, b: dict) -> bool:
    """One article cited by both records for one kind of deal and one target: two records of one report, whatever
    date or buyer name each carries ("Payaza" and its brand "Shopaza" for Seesail)."""
    if a.get("deal_type") != b.get("deal_type") or not _same_target_name(a, b):
        return False
    ua, ub = a.get("amount_usd"), b.get("amount_usd")
    if ua and ub and max(ua, ub) / min(ua, ub) > 1.1:
        return False                                    # two figures for one target are two deals
    urls = lambda d: {s.get("url") for s in d.get("sources") or [] if s.get("url")}   # noqa: E731
    return bool(urls(a) & urls(b))


def _buyer_named_in_other_headline(a: dict, b: dict, gap: int) -> bool:
    """Two buyers for one target where each record's headline names the other's buyer ("Afreximbank's CANEX Creations
    invests in C.R.E.A.M." beside "Afreximbank acquires a stake in C.R.E.A.M."): a parent and its unit, one deal."""
    if a.get("deal_type") != b.get("deal_type") or gap > 7 or not _same_target_name(a, b):
        return False
    ba, bb = normalise_name(a.get("buyer")), normalise_name(b.get("buyer"))
    if not ba or not bb or ba == bb or len(ba) < 4 or len(bb) < 4:
        return False
    ha, hb = normalise_name(a.get("headline")), normalise_name(b.get("headline"))
    return (bb in ha or ba in hb) and not _junk_party(a.get("buyer")) and not _junk_party(b.get("buyer"))


def strong_same_report(a: dict, b: dict) -> bool:
    try:
        gap = abs((date.fromisoformat(a["announced"][:10]) - date.fromisoformat(b["announced"][:10])).days)
    except Exception:
        return False
    if _shared_report_same_target(a, b) or _buyer_named_in_other_headline(a, b, gap):
        return True
    if not _markets_disagree(a, b) and (_republished(a, b, gap) or _late_re_report(a, b, gap) or _buyer_names_target(a, b, gap)
                                        or _buyer_through_its_owner(a, b, gap)):
        return True
    ma = {"acquisition", "merger", "exit"}
    ta, tb = a.get("deal_type"), b.get("deal_type")
    if _fund_vehicle_re_report(a, b, gap):
        return True
    if ta == tb == "fund_raise" and (verdict := _same_fund_close(a, b, gap)) is not None:
        return verdict
    listing = ta == tb == "ipo" and same_listing_company(a, b)      # launch, subscription and listing reports of one IPO
    if ta == tb:
        if gap > (45 if listing else 14):
            return False
    elif ta in ma and tb in ma:
        if gap > 3:
            return False
    elif {ta, tb} == {"equity_funding", "debt_financing"}:
        # A round mixing equity and debt is often reported once as each; only with near-identical amounts.
        ua0, ub0 = a.get("amount_usd"), b.get("amount_usd")
        if gap > 3 or not (ua0 and ub0) or max(ua0, ub0) / min(ua0, ub0) > 1.1:
            return False
    else:
        return False
    if ta == tb == "debt_financing" and gap <= 7 and (is_beneficiary(a.get("target")) or is_beneficiary(b.get("target"))):
        ua1, ub1 = a.get("amount_usd"), b.get("amount_usd")
        if ua1 and ub1 and max(ua1, ub1) / min(ua1, ub1) <= 1.02 and not _junk_party(a.get("buyer")) \
                and not _junk_party(b.get("buyer")) and _party_match(a.get("buyer"), b.get("buyer")):
            return True                  # "Afreximbank backs Nigerian Exporters with $30m" = its $30m NEXIM facility
    if ta == tb == "debt_financing" and _same_facility(a, b, gap):
        return True
    ca, cb = _report_core(a.get("target")), _report_core(b.get("target"))
    alias = abbreviates(a.get("target"), b.get("target")) or abbreviates(b.get("target"), a.get("target")) \
        or (len(_squash(a.get("target"))) >= 5 and _squash(a.get("target")) == _squash(b.get("target"))
            and normalise_name(a.get("target")) != normalise_name(b.get("target")))
    if not alias and (not ca or not cb or not (ca <= cb or cb <= ca) or not _distinctive(ca & cb)):
        return False
    if "ipo" in (ta, tb) and ca != cb and not alias and not listing:
        return False
    for f in ("buyer", "seller"):
        x, y = a.get(f), b.get(f)
        if ta != tb and f == "buyer":
            continue                     # an exit's "buyer" field and an acquisition's are not comparable
        if not _junk_party(x) and not _junk_party(y) and not _party_match(x, y):
            return False
    ua, ub = a.get("amount_usd"), b.get("amount_usd")
    if ua and ub and max(ua, ub) / min(ua, ub) > 1.5 and not (ta == tb == "fund_raise" and _names_close_size(a, b)):
        return False
    # Same target and date alone are not enough: something else must corroborate it (a named party on both
    # reports, matching amounts, or both headlines reporting that kind of transaction).
    party_both = any(not _junk_party(a.get(f)) and not _junk_party(b.get(f)) for f in ("buyer", "seller"))
    words = _TXN_WORDS["fund_raise" if "fund_raise" in (ta, tb) else "ma" if ta in ma else "funding"]
    if not (party_both or (ua and ub) or (words.search(a.get("headline") or "") and words.search(b.get("headline") or ""))):
        return False
    if _stakes_differ(a, b):
        return False
    sa, sb = set(a.get("countries") or [a.get("country")]) - {None}, set(b.get("countries") or [b.get("country")]) - {None}
    if sa and sb and not sa & sb:
        return False
    ha = {c.iso2 for c in countries_in_text(a.get("headline") or "")}
    hb = {c.iso2 for c in countries_in_text(b.get("headline") or "")}
    if ha and hb and not ha & hb:
        return False
    return True


# ── Company names ─────────────────────────────────────────────────────────────
# A transaction's target, or a company a headline names, is often read with words around it: a description
# ("Kenyan Re-Commerce Startup Badili"), an owner ("Arthur Eze's Oranto Petroleum"), an asset ("Africell Uganda
# Assets", "Stake In First Mutual Holdings") or a verb ("Acquire Avanz Capital"). clean_company_name keeps the
# company; is_company_name says whether what is left names one at all.

_NAME_ROLE_WORDS = (r"Startup|Start-up|Fintech|FinTech|Insurtech|InsurTech|Femtech|FemTech|Edtech|EdTech|Agritech|AgriTech|"
               r"Healthtech|HealthTech|Proptech|Platform|Firm|Maker|Manufacturer|Provider|Operator|Producer|Retailer|"
               r"Lender|Company|Comapny|Group|Neobank|ISP|App|Biotech|Giant|Agency|Automaker|Investor|Innovator|"
               r"Shoemaker|Enterprise|Alum|Bottler|Trader|Seller|Promoter|Broker|Publisher|Bank(?=\s+[A-Z][a-z]+[A-Z])")
_LEGAL = re.compile(r"(?i)^(?:ltd|limited|plc|inc|llc|sa|s\.a\.?|s\.a\.s|pty|co|corp|corporation|holdings?|group)\.?$")
_LEADING_VERB = re.compile(r"(?i)^(?:acquire|acquires|buy|buys|sell|sells|to|ceo|chairman|md|full\s+ownership\s+of|"
                           r"(?:sell\s+)?stake\s+(?:in|to)|additional\s+shares\s+in|unit\s+of|subsidiary\s+of|"
                           r"(?:last\s+)?tranche\s+of|proportion\s+of)\s+(?=\S)")
_ASSET_TAIL = re.compile(r"\s+(?:Assets?|Business|Unit|Subsidiary|Shares|Arm|Operations|Portfolio|Division)$")
# What is left after the tail must name an owner: "Overseas Assets" is not "Overseas".
_GENERIC_OWNER = {"overseas", "local", "foreign", "domestic", "international", "regional", "other", "offshore",
                  "onshore", "its", "his", "her", "their", "non-core", "core", "remaining", "african"}
_CORPORATE_TAIL = re.compile(r"(?i)\b(?:group|holdings?|bank|petroleum|cement|ltd|limited|plc|energy|industries|"
                             r"education|capital|telecom|insurance|airways|mining|resources|foods?|breweries|motors)$")
# Words that make a phrase a sentence whatever else it holds ("... amid rising demand", "vows investment").
_SENTENCE_WORDS = {"amid", "vows", "pledges", "reforms", "agenda", "push", "diagnosis", "welfare", "paywall",
                   "reportedly", "urges", "cites", "deepens", "targets", "budget", "prioritise", "mired"}
# Words that make a phrase a project, place or programme unless a corporate word anchors it ("Coris Investment
# Group", "TIB Development Bank", "Dangote Petroleum Refinery" are companies; "Arua Airport Upgrade Project" is not).
_PROJECT_WORDS = {"investment", "investments", "partnership", "plan", "project", "projects", "tournament", "league",
                  "forum", "summit", "conference", "prize", "drive", "economy", "hub", "rehabilitation",
                  "rehabilitate", "integration", "priority", "bid", "block", "fields", "connectivity",
                  "transaction", "sector", "industry", "road", "refinery", "growth", "development",
                  "privatização", "abastecimento", "adaption", "adaptation", "consultancy", "player", "miner",
                  "speakers", "programme", "program", "revival"}
# A name that ends in one of these describes a person ("Nigerian Billionaire"); in the middle of a name it is a brand word.
_PERSON_DESCRIPTOR_LAST = {"billionaire", "billionaires", "tycoon", "tycoons", "mogul", "moguls", "magnate", "magnates"}
# A single word that names no company on its own, whatever the headline's verb ("World Raises Ksh240M For Ailing Kenyan Baby").
_GENERIC_ONE_WORD = {"world"}
_FIGURE_NAME = re.compile(r"(?i)^\d[\d.,]*\s*(?:pc|%|mw|gw|kw|mhz)\b|^(?:shs?|ksh|ugx|mwk|rwf|mk|p|n|sh)[\s.]*\d"
                          r"|^\d[\d.,]*\s*(?:mw|gw)\s|^(?:ugx|shs?|ksh|mwk|rwf|sh)\.?$")
_LICENCE_NAME = re.compile(r"(?i)^(?:(?:two|three|four|five)\s+)?(?:OMLs?|OPLs?|PELs?|PEL\s?\d+|OPL\s?\d+|OML\s?\d+)\b")
_REGION_NAME = re.compile(r"\s(?:State|Region|Province|County|Basin|Corridor|Copperbelt)$")
_WATER_OR_MOUNTAIN = re.compile(r"^(?:Lake|Mt\.?|Mount)\s+(?P<rest>.+)$")
_NATIONALITIES = {"australian", "aussie", "brazilian", "danish", "german", "italian", "spanish", "south-african",
                  "american", "british", "french", "chinese", "indian", "japanese", "canadian", "swiss", "dutch",
                  "norwegian", "swedish", "finnish", "turkish", "russian", "portuguese", "emirati", "saudi",
                  # the same words in Portuguese and French headlines ("Fintech Sul-Africana Capta 6 M$")
                  "sul-africana", "sul-africano", "sul-africanas", "sul-africanos", "sud-africain", "sud-africaine",
                  "sud-africains", "sud-africaines", "nigeriana", "nigeriano", "angolana", "angolano", "moçambicana",
                  "moçambicano", "marocain", "marocaine", "nigérian", "nigériane", "égyptien", "égyptienne",
                  "ghanéen", "ghanéenne", "kényan", "kényane", "ivoirien", "ivoirienne", "sénégalais", "sénégalaise"}
_NATIONAL_COMPANY_WORDS = {"telecom", "telecoms", "airways", "airlines", "railways", "breweries", "cement", "power",
                           "post", "ports", "petroleum", "insurance", "re"}
_ANCHOR_WORDS = {"bank", "group", "holdings", "holding", "management", "ltd", "limited", "plc", "insurance",
                 "corporation", "petroleum", "investments", "company", "finance", "fund", "capital", "ventures",
                 "partners"}
_EMPTY_WORDS = {"shares", "share", "stake", "operations", "additional", "assets", "asset", "business", "unit",
                "subsidiary", "portfolio", "division", "arm", "fund", "funds", "oil", "gas", "pipeline", "partners",
                "development", "startup", "firm", "company", "companies", "platform", "group", "bank", "mega",
                "retailer", "maker", "provider", "operator", "producer", "manufacturer", "lender", "fintech",
                "insurtech", "edtech", "agritech", "the", "and", "of", "a", "an", "new", "home", "appliances", "drone",
                "breakfast", "cereal", "avocado", "packaging", "mobile", "money", "brand", "highly", "prospective",
                "high", "grade", "lithium", "uranium", "hydropower", "marginal", "field", "advanced", "critical",
                "metal", "capital", "telecom", "energy", "insurance", "resources", "mining", "industries",
                "technologies", "solutions", "services", "investment", "investments", "africa", "african", "south",
                "north", "east", "west", "central", "southern", "northern", "eastern", "western", "proportion",
                "tranche", "last", "retail", "payment", "payments", "agribusiness", "b2b", "ai", "steel", "prize"}


def clean_company_name(name: Optional[str]) -> Optional[str]:
    """The company inside a name read with words around it; None when nothing is left."""
    if not name:
        return name
    n = re.split(r"\s+[—|]\s+", name.strip())[0].strip(" ,.;:-–—'’\"")      # "... — article includes a paywall"
    n = re.sub(r"(?i)\s+(?:reportedly|officially|formally)$", "", n)
    n = re.sub(r"(?i)^\d+(?:\.\d+)?\s*(?:pc|%|per\s*cent)\s+of\s+", "", n)            # "60pc of UUNET Kenya"
    n = re.sub(r"^(?:[A-Z][\w.-]*\s+){0,2}?[A-Za-z]+(?:[- ][Bb]ased|-[Bb]orn)\s+(?=[A-Z])", "", n)    # "Kenya-based Charm Industries", "Nigerian-born Moove"
    n = re.sub(r"^(?:Le\s+Consortium|Management\s+Buy-Out\s+of|Yas\s+Parent|Out|Off|Inside|System|La|Le)\s+(?=[A-Z])", "", n)
    n = re.sub(r"^[A-Z][\w-]*\s+Helps\s+(?=[A-Z])", "", n)                               # "Capital Helps Busbud"
    n = re.sub(r"^(?:Iconic|Historic|Landmark|Famous|Popular|Troubled|Struggling|Defunct)\s+(?=[A-Z])", "", n)
    n = re.split(r"\s+(?:Amid|Despite|After)\s+", n)[0]                                    # "Precision Air Amid Mounting Losses"
    n = re.sub(r"^(?:L[’']\s*)?(?:espagnol|équato-guinéen|Canadien|Canadienne|Camerounais|Marocaine?|"
               r"Sénégalais|Ivoirien)\s+(?=[A-Z])", "", n)                                 # "L'espagnol Adam Foods"
    n = re.sub(r"(?i)\s+(?:back|aiming|ceo|ipo|bond|deal|stocks|forced\s+directors|entire\s+interests|parent\s+company|"
               r"competitor|share|listing\s+of\s+.*)$", "", n)
    n = re.sub(r"(?i)\s+and\s+(?:appoints?|hires?)\s+.*$", "", n)       # "Ajiraworks and Appoints Founder ..."                            # "Quickmart IPO", "Airtel Africa Aiming"
    n = re.sub(r"^([A-Z][\w&-]*(?:\s+[A-Z][\w&-]*)*?)s?[’']\s+(?=[A-Z])", lambda m: "" if _is_place(m.group(1)) else m.group(0), n)
    for _ in range(2):
        n = _LEADING_VERB.sub("", n).strip()
    # "Arthur Eze's Oranto Petroleum", "Kenya's Credit Bank": the owner's or the country's company.
    m = re.match(r"^(?P<owner>[^’']{1,40})[’']s\s+(?P<co>.+)$", n)
    if m and (_is_place(m.group("owner")) or (len(m.group("co").split()) >= 2 and _CORPORATE_TAIL.search(m.group("co")))):
        n = m.group("co")
    # "Kenyan Re-Commerce Startup Badili", "PAYG Solar Company PEG Africa", "SA Fintech Yoco": the name after
    # the last role word, when one follows and it is not a legal suffix ("Guarantee Company Limited" stays).
    parts = re.split(rf"\b(?:{_NAME_ROLE_WORDS})\b", n)
    if len(parts) > 1:
        tail = parts[-1].strip(" ,'’")
        words = tail.split()
        # The tail must itself name something: not "Companies", "Prize" or a place ("... Company South Africa").
        if words and words[0][:1].isupper() and not _LEGAL.match(words[0]) and words[0].lower() not in ("of", "and") \
                and is_company_name(tail) and not _is_place(tail):
            n = tail
    if (cut := _ASSET_TAIL.sub("", n)) != n and is_company_name(cut) and cut.strip().lower() not in _GENERIC_OWNER:
        n = cut                                                              # "Africell Uganda Assets"
    return n.strip() or None


def is_company_name(name: Optional[str]) -> bool:
    """Whether a (cleaned) name names a company rather than a place, a generic word, an asset or a sentence."""
    n = (name or "").strip()
    if not n or _not_a_party(n) or _is_place_only(n):
        return False
    words = n.split()
    if n[:1].islower() and (" " in n or not re.search(r"[A-Z.\d]", n)):    # "gold miner", not "iKhokha" or "icolo.io"
        return False
    lowered = [re.sub(r"[^\w-]", "", w.lower()) for w in words]
    if any(w in _SENTENCE_WORDS for w in lowered):
        return False
    if _FIGURE_NAME.search(n) or _LICENCE_NAME.match(n) or _REGION_NAME.search(n):
        return False                                     # "25pc", "100MW", "Shs17.8bn", "OPL257", "Ogun State"
    if (wm := _WATER_OR_MOUNTAIN.match(n)) and _is_place(wm.group("rest")):
        return False                                     # "Lake Malawi", not "Lake Harvest"
    if len(words) == 1 and (lowered[0] in _NATIONALITIES or lowered[0] in _GENERIC_ONE_WORD):
        return False                                     # "Australian", "Danish", "South-African", "World"
    if len(words) >= 2 and lowered[-1] in _PERSON_DESCRIPTOR_LAST:
        return False                                     # "Nigerian Billionaire", not "Tycoon Brands"
    if len(words) >= 3 and sum(1 for w in words if w[:1].islower() and w not in ("and", "of", "de", "du", "la", "et")) >= 2:
        return False                                                         # "Kenyan water and recycling company"
    owned_asset = len(words) == 2 and lowered[1] in ("refinery", "refineries") and words[0][:1].isupper() \
        and not _is_place(words[0])                                         # "Dangote Refinery", not "Cabinda Refinery"
    if owned_asset:
        return True
    if any(w in _PROJECT_WORDS for w in lowered) and not any(w in _ANCHOR_WORDS for w in lowered):
        return False
    # "Kenya Pipeline Company", "Nigerian National Petroleum Corporation": three or more capitalised words ending in a
    # legal form name a company, even when the other words are a place and a sector.
    if len(words) >= 3 and all(w[:1].isupper() for w in words) and lowered[-1] in ("company", "corporation", "plc",
                                                                               "limited", "ltd"):
        return True
    # "West African Energy", "Sahara Power Group"-style names: capitalised words ending in a sector noun companies
    # use in their names, as the object of a takeover verb.
    if len(words) >= 2 and all(w[:1].isupper() for w in words) and lowered[-1] in ("energy", "power", "resources",
                                                                               "minerals", "mining", "petroleum", "gas"):
        return not all(_is_place(w) or w.lower() in _NATIONALITIES or w.lower() in ("south", "north", "east", "west",
                                                                                     "central", "southern")
                       for w in words[:-1]) or words[0].lower() in ("west", "east", "north", "south") and len(words) >= 3 \
            and words[1].lower() in ("african", "africa")
    meaningful = [w for w in lowered if w and w not in _EMPTY_WORDS and not _is_place(w) and not _is_descriptor(w)
                  and not _LEGAL.match(w)]
    if meaningful:
        return True
    # "First Bank", "Credit Bank": a capitalised word before Bank/Group/Holdings names a company, unless the word is
    # a place or a demonym ("Nigerian Bank", "Malawi Bank").
    if len(words) != 2 or not words[0][:1].isupper():
        return False
    if _is_place(words[0]):
        # "Malawi Telecom", "Tunisie Telecom", "Uganda Airlines": a country's national company.
        return lowered[1] in _NATIONAL_COMPANY_WORDS
    if _is_place(words[1]) and lowered[0] in _NATIONAL_COMPANY_WORDS:
        return True                                      # "Telecom Egypt"
    return (lowered[1] in _ANCHOR_WORDS or lowered[1] == "industries") \
        and lowered[0] not in ("mega", "the", "south", "north", "east", "west", "nigerian", "kenyan", "ghanaian",
                               "additional", "major", "full", "new", "investment", "development", "private")


_NAME_REVIEW_FILE = Path(__file__).resolve().parents[1] / "data" / "company_name_review.json"
_NAME_REVIEW: Optional[dict] = None


def _name_review() -> dict:
    global _NAME_REVIEW
    if _NAME_REVIEW is None:
        try:
            raw = json.loads(_NAME_REVIEW_FILE.read_text())
        except (OSError, ValueError):
            raw = {}
        cats = raw.get("not_companies") or {}
        _NAME_REVIEW = {"rename": raw.get("rename") or {},
                        "parents": {k.casefold(): [b.casefold() for b in v] for k, v in (raw.get("parent_brands") or {}).items()},
                        "aliases": {k.casefold(): [b.casefold() for b in v] for k, v in (raw.get("target_aliases") or {}).items()},
                        "headline": {k.casefold(): v for k, v in (raw.get("target_from_headline") or {}).items()},
                        "category": {n.casefold(): cat for cat, names in cats.items() for n in names}}
    return _NAME_REVIEW


def related_targets(a: Optional[str], b: Optional[str]) -> Optional[tuple[str, str]]:
    """How two target names relate on the reviewed lists: ("a" or "b", "brand") when that one is the parent company of
    the other ("Food Concepts" owns "Chicken Republic"), or ("a" or "b", "alias") when that one is the main name the
    other is also reported under (an asset or a spelling). None when the lists say nothing."""
    review = _name_review()
    x, y = (a or "").casefold().strip(), (b or "").casefold().strip()
    for kind, table in (("brand", review["parents"]), ("alias", review["aliases"])):
        if y in table.get(x, []):
            return "a", kind
        if x in table.get(y, []):
            return "b", kind
    # Two aliases of one main name are the same target as each other.
    for main, names in review["aliases"].items():
        if x in names and y in names and x != y:
            return "a", "alias"
    return None


def reviewed_name(name: Optional[str]) -> tuple[Optional[str], Optional[str]]:
    """(corrected name, None) or (name, category) from the reviewed list in data/company_name_review.json, where
    category is "people", "places_and_assets" or "phrases_products_and_generic" for names that are not companies."""
    if not name:
        return name, None
    review = _name_review()
    fixed = review["rename"].get(name.strip(), name.strip())
    return fixed, review["category"].get(fixed.casefold())


def resolve_company(name: Optional[str]) -> tuple[Optional[str], Optional[str]]:
    """(company name, None), or (name, reason) when it is not a company: "people", "places_and_assets",
    "phrases_products_and_generic" (from the reviewed list, checked on the name as read and as cleaned) or
    "not_a_company" (the general checks)."""
    raw, category = reviewed_name(name)
    if category:
        return raw, category
    cleaned, category = reviewed_name(clean_company_name(raw))
    if category:
        return cleaned, category
    return (cleaned, None) if is_company_name(cleaned) else (cleaned, "not_a_company")
