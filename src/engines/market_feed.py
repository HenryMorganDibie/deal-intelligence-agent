"""
Daily market feed: African business headlines turned into deals and corporate events.

Sources, every run:
  * the African business and private-capital RSS feeds in africa_tool;
  * Google News deal searches in every one of the 54 countries' editions, in
    each country's working languages;
  * pan-African deal searches (venture, private equity, DFI lending, fund closes).

Each headline goes through two deterministic extractors:
  * deals.extract_deal: transactions for the deals database;
  * the signal rules: corporate events (M&A, credit, distress, leadership,
    regulatory, earnings, restructuring, insider) for monitoring and alerts.

Historical backfill uses Google News date-restricted searches (after:/before:).
"""
from __future__ import annotations

import asyncio
import hashlib
import html
import logging
import re
from datetime import date, datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from typing import Iterable, Optional
from urllib.parse import quote

import httpx

from src.data.africa_countries import COUNTRIES, Country, countries_in_text, get as get_country
from src.engines import deals as deals_mod
from src.engines.alpha_scorer import evidence_direction
from src.engines.deterministic_engine import _match_rules, _source_credibility
from src.engines.event_filters import is_corporate_event

log = logging.getLogger(__name__)

# Query words per language: any of them makes a headline worth reading.
DEAL_TERMS = {
    "en": '(acquires OR acquisition OR raises OR invests OR backs OR backed OR "stake in" OR "minority stake" OR "equity investment" OR loan OR "fund close" OR merger)',
    "fr": '(rachat OR acquisition OR "lève" OR "levée de fonds" OR investit OR "prise de participation" OR "prêt")',
    "pt": '(aquisição OR adquire OR investimento OR financiamento OR "capta")',
    "ar": '(استحواذ OR تمويل OR صفقة OR اندماج)',
    "es": '(adquisición OR inversión OR financiación)',
}
EVENT_TERMS = {
    "en": '(default OR downgrade OR resigns OR fine OR suspended OR restructuring OR "profit warning" OR probe OR receivership OR liquidation OR "business rescue" OR "negative outlook")',
    "fr": '(défaut OR dégradation OR démission OR sanction OR restructuration OR "avertissement sur résultats")',
    "pt": '(incumprimento OR rebaixamento OR demissão OR multa OR reestruturação)',
}
# Property deals use their own words (REITs, malls, developers, housing finance): the general deal terms miss them,
# so markets with active property sectors get a property search of their own.
PROPERTY_TERMS = {
    "en": '(REIT OR "real estate" OR property OR housing OR mall OR hotel OR developer) '
          '(acquires OR acquisition OR sells OR buys OR stake OR financing OR loan OR invests OR "joint venture")',
    "fr": '(immobilier OR "promoteur immobilier" OR logements OR hôtel OR "centre commercial") '
          '(rachat OR acquisition OR cède OR vend OR financement OR investit OR "prise de participation")',
}
# Agriculture, energy and infrastructure finance is reported with development-finance words (IFC, AfDB, grants,
# facilities, credit lines) that the general deal terms miss; thinly covered markets get a search of their own.
AGRI_FINANCE_TERMS = {
    "en": '(agriculture OR agribusiness OR farm OR farmers OR irrigation OR solar OR "mini-grid" OR energy OR infrastructure OR hemp) '
          '(financing OR loan OR grant OR invests OR investment OR facility OR "credit line" OR "blended finance" OR IFC OR AfDB '
          'OR "British International Investment" OR AgDevCo OR "Sahel Capital" OR Proparco OR "World Bank" OR IFAD)',
    "fr": '(agriculture OR agro-industriel OR agribusiness OR ferme OR irrigation OR solaire OR énergie OR infrastructure) '
          '(financement OR prêt OR don OR investit OR investissement OR "ligne de crédit" OR SFI OR BAD OR "Banque mondiale")',
}
AGRI_FINANCE_MARKETS = {"UG", "CD", "SS"}
PROPERTY_MARKETS = {"KE", "NG", "ZA", "EG", "MA", "GH", "CI", "SN", "RW", "TZ", "UG", "MU", "ET", "ZM", "NA", "BW"}
PAN_AFRICAN_QUERIES = (
    "Africa startup raises", "African fintech raises Series", "Africa private equity acquires",
    "Africa fund final close", "Africa fund first close", "IFC invests Africa", "British International Investment Africa",
    "Proparco Africa investment", "Afreximbank facility", "AfDB loan approves", "Africa acquisition completes",
    "Africa exits stake", "Africa venture debt", "Africa IPO listing", "Africa joint venture",
    # Property: REITs, developers, malls and housing finance.
    "Africa REIT acquires", "Africa real estate private equity", "Africa property developer financing",
    "Africa hotel acquisition", "Africa affordable housing financing", "Shelter Afrique",
    # Credit risk: rating actions (agencies and Africa's own), missed payments, insolvency and bad loans.
    "Fitch downgrades Africa", "Moody's downgrades Africa", "S&P downgrades Africa", "GCR downgrades",
    "Agusto downgrade", "\"rating watch negative\" Africa", "\"outlook to negative\" Africa",
    "Eurobond default Africa", "missed coupon payment Africa", "\"business rescue\" South Africa",
    "receivership Nigeria company", "liquidation company Kenya OR Ghana OR Nigeria", "non-performing loans Africa bank",
    # Creative economy: music, film and television, media, ticketing, gaming and creator platforms. None of the queries
    # above reach these sectors, so most of their transactions never entered the database (a review of one public
    # creative-economy directory found the database held 6 of its 18 company-level events for 2025 and 2026).
    "African music company raises funding", "Africa record label acquires stake", "Africa music streaming investment",
    "Nollywood film studio investment", "African film fund invests", "Africa film company acquires",
    "Africa media company acquires stake", "Africa broadcaster stake sale", "Africa radio station acquired",
    "Africa newspaper publisher acquired", "Africa ticketing platform acquires", "Africa live events company investment",
    "African gaming studio raises", "African game developer funding", "Africa creator economy startup raises",
    "Africa entertainment company raises seed", "Africa animation studio investment", "Africa podcast company acquired",
)

_ITEM = re.compile(r"<item>(.*?)</item>", re.S)
_ENTRY = re.compile(r"<entry>(.*?)</entry>", re.S)


def _tag(block: str, name: str) -> str:
    m = re.search(rf"<{name}[^>]*>(.*?)</{name}>", block, re.S)
    if not m:
        return ""
    return html.unescape(re.sub(r"<!\[CDATA\[|\]\]>", "", m.group(1))).strip()


def _strip_html(text: str) -> str:
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", text or ""))).strip()


def parse_feed(text: str, default_publisher: str = "") -> list[dict]:
    """RSS or Atom items as {title, publisher, url, date, snippet}."""
    out = []
    for block in _ITEM.findall(text) or _ENTRY.findall(text):
        title = _strip_html(_tag(block, "title"))
        if not title:
            continue
        publisher = _strip_html(_tag(block, "source")) or default_publisher
        if publisher and title.endswith(" - " + publisher):
            title = title[: -len(publisher) - 3]
        source_tag = re.search(r"<source\b[^>]*>", block, re.IGNORECASE)
        source_url = ""
        if source_tag:
            url_attribute = re.search(r"\burl\s*=\s*(['\"])(.*?)\1", source_tag.group(0), re.IGNORECASE)
            if url_attribute:
                source_url = html.unescape(url_attribute.group(2)).strip()
        link = _tag(block, "link") or (re.search(r'<link[^>]+href="([^"]+)"', block) or [None, ""])[1]
        raw_date = _tag(block, "pubDate") or _tag(block, "published") or _tag(block, "updated") or _tag(block, "dc:date")
        day = None
        try:
            day = parsedate_to_datetime(raw_date).date().isoformat()
        except (TypeError, ValueError):
            m = re.match(r"\d{4}-\d{2}-\d{2}", raw_date)
            day = m.group(0) if m else None
        out.append({"title": title, "publisher": publisher, "url": link.strip(), "publisher_url": source_url,
                    "date": day, "snippet": _strip_html(_tag(block, "description"))[:400]})
    return out


# A news search for each exchange-listed company, so a listed company's own deal is read even when no general query
# catches it (CMFC's November and December financings never reached the feeds). Names are batched into OR searches.
LISTED_DEAL_WORDS = ('(acquires OR acquisition OR "stake in" OR invests OR investment OR financing OR finance OR loan OR '
                     'funding OR injects OR "share purchase" OR "capital raise" OR "private placement" OR "rights issue")')
LISTED_QUERY_COUNTRIES = ("NG",)          # the exchanges with a week in review; extend with that list
LISTED_NAMES_PER_QUERY = 6


def _listed_search_names(country: str) -> list[str]:
    """Names to search: the listed companies of a country, plus known abbreviations and former names. A listed name of
    one short word ("CAP", "Juli") is left out because it matches everyday text rather than the company; the
    abbreviations are checked by hand (ngx_week.ALIASES) and kept."""
    import json
    from pathlib import Path
    from src.engines import ngx_week
    path = Path(__file__).resolve().parents[1] / "data" / "african_listed_companies.json"
    listed = json.loads(path.read_text(encoding="utf-8"))
    names = {n.strip() for n, c in listed.items() if c == country and n.strip()}
    names = {n for n in names if len(n.split()) > 1 or len(n) >= 5}
    if country == "NG":
        names |= {a.upper() if len(a.split()) == 1 else a.title() for a in ngx_week.ALIASES if len(a.split()) <= 2}
        names.add("UBA")
    return sorted(n for n in names if '"' not in n)


def listed_company_queries(window: str = "when:2d", countries: Iterable[str] = LISTED_QUERY_COUNTRIES,
                           per_query: int = LISTED_NAMES_PER_QUERY) -> list[tuple[str, str, Optional[Country]]]:
    """(url, label, None) Google News searches that name listed companies, batched. No country hint is given: a
    listed company's deal can be anywhere, and the extractor reads the country from the headline."""
    out = []
    for country in countries:
        names = _listed_search_names(country)
        for i in range(0, len(names), per_query):
            group = names[i:i + per_query]
            q = "(" + " OR ".join(f'"{n}"' for n in group) + ") " + LISTED_DEAL_WORDS + " " + window
            out.append((f"https://news.google.com/rss/search?q={quote(q)}&hl=en-GB&gl=GB&ceid=GB:en",
                        f"listed {country} {i // per_query + 1}", None))
    return out


def country_queries(window: str = "when:2d", events: bool = True) -> list[tuple[str, str, Country]]:
    """(url, label, country) Google News searches: deal terms (and event terms) per country and language."""
    urls = []
    for c in COUNTRIES:
        for lang in c.languages[:2]:
            terms = DEAL_TERMS.get(lang)
            if terms:
                urls.append((c.news_url(f"{_query_name(c, lang)} {terms} {window}", lang), f"{c.name} deals ({lang})", c))
            if events and lang in EVENT_TERMS:
                urls.append((c.news_url(f"{_query_name(c, lang)} {EVENT_TERMS[lang]} {window}", lang),
                             f"{c.name} events ({lang})", c))
            if c.iso2 in AGRI_FINANCE_MARKETS and lang in AGRI_FINANCE_TERMS:
                urls.append((c.news_url(f"{_query_name(c, lang)} {AGRI_FINANCE_TERMS[lang]} {window}", lang),
                             f"{c.name} agri and energy finance ({lang})", c))
            if c.iso2 in PROPERTY_MARKETS and lang in PROPERTY_TERMS:
                urls.append((c.news_url(f"{_query_name(c, lang)} {PROPERTY_TERMS[lang]} {window}", lang),
                             f"{c.name} property ({lang})", c))
    return urls


_LOCAL_NAMES = {"fr": {"Côte d'Ivoire": "Côte d'Ivoire", "Senegal": "Sénégal", "Cameroon": "Cameroun", "Chad": "Tchad",
                       "Guinea": "Guinée", "Morocco": "Maroc", "Algeria": "Algérie", "Tunisia": "Tunisie",
                       "Mauritania": "Mauritanie", "Benin": "Bénin", "Comoros": "Comores",
                       "Democratic Republic of the Congo": "RDC", "Republic of the Congo": "Congo-Brazzaville",
                       "Central African Republic": "Centrafrique", "Equatorial Guinea": "Guinée équatoriale",
                       "Mauritius": "Maurice"},
                "pt": {"Mozambique": "Moçambique", "Cabo Verde": "Cabo Verde", "Guinea-Bissau": "Guiné-Bissau",
                       "São Tomé and Príncipe": "São Tomé"},
                "ar": {"Egypt": "مصر", "Morocco": "المغرب", "Algeria": "الجزائر", "Tunisia": "تونس", "Libya": "ليبيا",
                       "Sudan": "السودان", "Mauritania": "موريتانيا"}}


def localized_country_name(c: Country, lang: str) -> str:
    """Country name in a supported search language, when a translation is known."""
    return _LOCAL_NAMES.get(lang, {}).get(c.name, c.name)


def _query_name(c: Country, lang: str) -> str:
    name = localized_country_name(c, lang)
    return f'"{name}"' if " " in name or "'" in name else name


def pan_african_queries(window: str = "when:2d") -> list[tuple[str, str, Optional[Country]]]:
    return [(f"https://news.google.com/rss/search?q={quote(q + ' ' + window)}&hl=en-GB&gl=GB&ceid=GB:en", q, None)
            for q in PAN_AFRICAN_QUERIES]


async def _fetch(client: httpx.AsyncClient, sem: asyncio.Semaphore, url: str, label: str,
                 country: Optional[Country], africa_source: bool, failures: list[str]) -> list[dict]:
    async with sem:
        try:
            r = await client.get(url)
            r.raise_for_status()
        except Exception as e:
            failures.append(label)
            log.warning("feed %s unavailable: %s", label, e)
            return []
    return _label_items(parse_feed(r.text, default_publisher=label if "news.google" not in url else ""),
                        label, country, africa_source)


def _label_items(items: list[dict], label: str, country: Optional[Country], africa_source: bool) -> list[dict]:
    for it in items:
        if not it.get("publisher") and label:
            it["publisher"] = label
        it["country_hint"] = country.iso2 if country else None
        it["africa_source"] = africa_source or is_africa_outlet(it.get("publisher", ""))
        it["feed"] = label
    return items


async def _replace_failed_outlets(client: httpx.AsyncClient, failed: dict[str, str], africa: dict[str, bool],
                                  limit: int = 12) -> list[list[dict]]:
    """Read each failed outlet from a replacement found on the spot, so no headlines are lost while a feed is down.
    The daily health job saves lasting replacements; this only covers the gap."""
    from src.engines.feed_healing import find_replacement
    sem = asyncio.Semaphore(6)

    async def one(name: str, url: str) -> list[dict]:
        async with sem:
            try:
                new_url, items = await find_replacement(client, name, url, exclude=(url,))
            except Exception as exc:  # noqa: BLE001 - a failed replacement leaves the outlet out of this run
                log.warning("replacement search for %s failed: %s", name, type(exc).__name__)
                return []
        if new_url:
            log.warning("feed %s replaced for this run by %s (%d items)", name, new_url, len(items))
        return _label_items(items, name, None, africa.get(name, False))

    chosen = list(failed.items())[:limit]
    return await asyncio.gather(*(one(n, u) for n, u in chosen)) if chosen else []


# Outlets that publish only African business and deal news: their headlines need no country named.
AFRICA_ONLY_OUTLETS = {"africa private equity news", "disrupt africa", "agence ecofin", "financial afrik",
                       "financial afrik (fr)", "the big deal", "launch base africa", "benjamindada", "techmoran",
                       "apo group", "apo group (fr)", "apo group (pt)"}


def is_africa_outlet(publisher: str) -> bool:
    return (publisher or "").strip().lower() in AFRICA_ONLY_OUTLETS


async def collect(window: str = "when:2d", include_feeds: bool = True, include_countries: bool = True,
                  concurrency: int = 12, timeout: float = 20) -> list[dict]:
    """Headlines from every source for the window, de-duplicated by title."""
    from src.engines.feed_healing import effective_feeds, is_site_news
    outlets = effective_feeds() if include_feeds else {}
    jobs: list[tuple[str, str, Optional[Country], bool]] = []
    jobs += [(url, name, None, is_africa_outlet(name)) for name, url in outlets.items()]
    jobs += [(u, label, c, False) for u, label, c in pan_african_queries(window)]
    if include_countries:
        jobs += [(u, label, c, False) for u, label, c in country_queries(window)]
        jobs += [(u, label, c, False) for u, label, c in listed_company_queries(window)]
    sem = asyncio.Semaphore(concurrency)
    headers = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) deal-intelligence-agent/1.0"}
    failures: list[str] = []
    async with httpx.AsyncClient(timeout=timeout, follow_redirects=True, headers=headers) as client:
        batches = await asyncio.gather(*(_fetch(client, sem, u, label, c, a, failures) for u, label, c, a in jobs))
        # An outlet whose feed failed, or a direct feed that came back empty, is read from a replacement instead.
        dead = {label: u for (u, label, _, _), batch in zip(jobs[:len(outlets)], batches)
                if label in outlets and (label in failures or (not batch and not is_site_news(u)))}
        if dead:
            replaced = await _replace_failed_outlets(client, dead, {n: is_africa_outlet(n) for n in dead})
            batches = list(batches) + list(replaced)
            recovered = {n for n, b in zip(dead, replaced) if b}
            failures = [f for f in failures if f not in recovered]
    if jobs and len(failures) == len(jobs):
        raise RuntimeError(f"All {len(jobs)} market-news feeds failed; refusing to report a successful empty refresh.")
    if failures:
        log.warning("Market-news collection completed with %d/%d feeds unavailable", len(failures), len(jobs))
    seen, out = set(), []
    for batch in batches:
        for it in batch:
            key = re.sub(r"\W+", " ", it["title"].lower()).strip()
            if key in seen:
                continue
            seen.add(key)
            out.append(it)
    from src.engines import submitted_sources
    for it in submitted_sources.to_items(submitted_sources.load()):
        key = re.sub(r"\W+", " ", it["title"].lower()).strip()
        if key not in seen:
            seen.add(key)
            out.append(it)
    from src.engines.source_switches import without_disabled
    return without_disabled(out)                  # stories from a source switched off in admin never enter


def historical_queries(since: date, until: date) -> list[tuple[str, str, Optional[Country]]]:
    """Date-restricted deal searches for a backfill window (pan-African plus every country, primary language)."""
    window = f"after:{since.isoformat()} before:{(until + timedelta(days=1)).isoformat()}"
    urls = pan_african_queries(window)
    for c in COUNTRIES:
        lang = c.languages[0]
        if lang in DEAL_TERMS:
            urls.append((c.news_url(f"{_query_name(c, lang)} {DEAL_TERMS[lang]} {window}", lang), f"{c.name} deals", c))
    return urls


async def collect_historical(since: date, until: date, concurrency: int = 6) -> list[dict]:
    """Collect date-restricted headlines for a bounded historical backfill window."""
    if until < since:
        raise ValueError("Historical collection end date must not precede its start date.")
    if (until - since).days > 31:
        raise ValueError("Historical collection is limited to 32 days per request.")
    sem = asyncio.Semaphore(concurrency)
    failures: list[str] = []
    jobs = historical_queries(since, until)
    headers = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) deal-intelligence-agent/1.0"}
    async with httpx.AsyncClient(timeout=30, follow_redirects=True, headers=headers) as client:
        batches = await asyncio.gather(*(_fetch(client, sem, u, label, c, False, failures)
                                         for u, label, c in jobs))
    if jobs and len(failures) == len(jobs):
        raise RuntimeError(f"All {len(jobs)} historical market-news feeds failed for {since} to {until}.")
    if failures:
        log.warning("Historical market-news collection completed with %d/%d feeds unavailable", len(failures), len(jobs))
    seen, out = set(), []
    for batch in batches:
        for it in batch:
            # Keep only dated items inside the requested period; date-restricted
            # searches can still return undated results that must not be assigned to 2026.
            if it.get("date") and since.isoformat() <= it["date"] <= until.isoformat() and it["title"] not in seen:
                seen.add(it["title"])
                out.append(it)
    return out


async def collect_company_history(company: str, since: date, until: date, country: Optional[str] = None) -> list[dict]:
    """Date-restricted headlines about one named company, for a targeted backfill of rounds the rolling feeds never saw.
    Only headlines that name the company are kept, so the backfill writes that company's reports and nothing else.
    The caller vouches that the company is African and gives its country (ISO 3166 alpha-2)."""
    if until < since:
        raise ValueError("Company history end date must not precede its start date.")
    if (until - since).days > 366:
        raise ValueError("Company history is limited to one year per request.")
    name = " ".join(company.split())
    window = f"after:{since.isoformat()} before:{(until + timedelta(days=1)).isoformat()}"
    jobs = []
    for terms in ("raises funding", "Series A seed round investment", "debt financing", "arrange capital project",
                  "acquires stake acquisition"):
        query = '"' + name + '" ' + terms + " " + window
        jobs.append((f"https://news.google.com/rss/search?q={quote(query)}&hl=en-GB&gl=GB&ceid=GB:en",
                     f"{name} {terms}", None))
    sem, failures = asyncio.Semaphore(3), []
    headers = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) deal-intelligence-agent/1.0"}
    async with httpx.AsyncClient(timeout=30, follow_redirects=True, headers=headers) as client:
        batches = await asyncio.gather(*(_fetch(client, sem, u, label, c, False, failures) for u, label, c in jobs))
    if len(failures) == len(jobs):
        raise RuntimeError(f"All company-history feeds failed for {name}.")
    seen, out = set(), []
    needle = re.compile(r"(?<![\w])" + re.escape(name) + r"(?![\w])", re.IGNORECASE)   # whole words: "Oye" is not "employee"
    for batch in batches:
        for it in batch:
            if (it.get("date") and since.isoformat() <= it["date"] <= until.isoformat()
                    and needle.search(str(it.get("title", ""))) and it["title"] not in seen):
                seen.add(it["title"])
                # The operator names the company and its country, so the headline need not name an African place.
                it["africa_source"] = True
                it["country_hint"] = country
                out.append(it)
    return out


_LOCAL_FORM = re.compile(r"(?i)\b(limited|ltd|plc|\(pty\)\s*ltd|nigeria|botswana)\.?$")


def _proper(name: str) -> str:
    """Regulators print names in capitals; restore case without mangling abbreviations (S.p.A, SA, AG)."""
    if not name.isupper():
        return name.strip()
    return " ".join(w if len(w) <= 2 or "." in w else w.capitalize() for w in name.split())


_NAMIBIAN_LINK = re.compile(r"(?i)\(?(?:proprietary|pty)\)?\s+(?:limited|ltd)|\bCC\b|\btrust\b|\bafric|namibia|windhoek|walvis")
_LEGAL_TAIL = re.compile(r"(?i)(?:[\s,]*\(rf\))?[\s,]*\(?\b(?:proprietary\s+limited|\(?pty\)?\s*ltd\.?|pty\s+ltd\.?)\)?\s*$|\s*\(rf\)\s*$")
_NOT_A_COMPANY = re.compile(r"\b(farm|erf|portion|nature reserve|participating interest|licen[cs]e|property|properties|"
                            r"plot|portfolio of|shares? in|assets? of|shelf\w*|propert(?:y|ies)|property fund)\b|^\d|"
                            r"\b(?:one|two|three|four|five|six|seven|eight|nine|ten|twenty|thirty|forty|fifty|hundred)\b",
                            re.I)


def _clean_company(name: str) -> str:
    """A regulator's company name without the "(Pty) Ltd" or "Proprietary Limited" tail, which the extractor would
    read as part of the name or reject."""
    name = _proper(str(name))
    name = _LEGAL_TAIL.sub("", name).strip(" ,")
    # "Mining Co., Ltd": the comma ends the name for the extractor, which then reads the buyer as "Ltd".
    name = re.sub(r",\s*(?=(?:Ltd|Limited|Inc|LLC|Plc|Corp|Co)\b)", " ", name)
    return name if re.search(r"\b[A-Za-z]\.[A-Za-z]\.$", name) else name.rstrip(".")


_BRAND_BY = re.compile(r"\s+by\s+[A-Z]\w*(?=\s)")
def _tidy_for_headline(name: str, *, brackets: bool = False) -> str:
    """A party's name as the headline extractor can read it: a buyer's bracketed word keeps its letters ("Chinalco
    (Xiong'an) Mining" otherwise yields the buyer "Co Ltd") and a hotel brand's "by Marriott" is not mistaken for the
    seller. A target's brackets are left alone ("Traxtion (Mauritius) Limited" reads fine)."""
    if brackets:
        name = re.sub(r"\(([^)]*)\)", r"\1", name)
    return re.sub(r"\s{2,}", " ", _BRAND_BY.sub("", name)).strip()


def _target_home(filing: dict) -> Optional[str]:
    """ISO2 of the country a COMESA notice says the target is incorporated in, when the party names show none."""
    found = countries_in_text(str(filing.get("target_home") or ""))
    return found[0].iso2 if len({c.iso2 for c in found}) == 1 else None


_COMESA_BY = re.compile(r"Proposed\s+(?:Acquisition|Merger)\s+(?:of\s+Control\s+of\s+)?(?:involving\s+)?"
                        r"(?:by\s+(?P<a1>.+?)\s+of\s+(?P<t1>.+?)|(?P<t2>.+?)\s+by\s+(?P<a2>.+?))"
                        r"(?:\s+via\b.*?)?\s*(?:\.\s|\.$|\bIt is hereby\b|\bECONOMIC SECTOR\b|$)", re.I | re.S)


def comesa_parties(excerpt: str) -> Optional[tuple[str, str]]:
    """(acquirer, target) from a COMESA notice or panel decision ("Proposed Acquisition by A of B" or "of B by A"),
    or None for a joint venture or any wording that does not name a buyer and a target."""
    text = " ".join((excerpt or "").split())
    if re.search(r"(?i)joint\s+control|joint\s+venture", text[:400]):
        return None
    m = _COMESA_BY.search(text)
    if not m:
        return None
    a, t = (m.group("a1"), m.group("t1")) if m.group("a1") else (m.group("a2"), m.group("t2"))
    a, t = (re.sub(r"\s+", " ", x or "").strip(" ,.") for x in (a, t))
    t = re.sub(r"(?i)^(?:of\s+)?(?:the\s+)?(?:entire\s+)?(?:issued\s+(?:and\s+to\s+be\s+issued\s+)?)?(?:share\s+capital\s+of\s+)?", "", t).strip()
    if not a or not t or len(a) > 90 or len(t) > 90 or re.search(r"(?i)\b(?:Limited|Ltd|Inc|SA|Plc)\s+and\s+\w", f"{a} {t}"):
        return None                                               # several buyers or targets: not one clean pair
    if re.search(r"\b(?:[A-Za-z]\.)+[A-Za-z]$", t):
        t += "."                                                  # "S.C." lost its last full stop to the sentence split
    return a, t


def _title_spelling(name: str, title_parties: list) -> str:
    """The notice title's spelling of a party's first word, where the decision text (scanned) reads I as l ("Sll Rail")."""
    fold = lambda w: re.sub(r"[l1I]", "i", w.lower())              # noqa: E731
    first, _, rest = name.partition(" ")
    for tp in title_parties or []:
        w = str(tp).split(" ")[0]
        if w and w != first and fold(w) == fold(first):
            return f"{w} {rest}".strip()
    return name


def regulatory_items(days: int = 90, today: Optional[date] = None) -> list[dict]:
    """Headline-shaped items for deals a competition authority has notified or decided (Kenya, Nigeria, Botswana, Namibia and COMESA),
    so they pass the same extraction, quality gates and de-duplication as press reports. Only filings that name
    both parties; the authority is the publisher and its document the source."""
    from src.engines import merger_filings as mf
    cutoff = ((today or today_utc()) - timedelta(days=days)).isoformat()
    out = []
    for f in mf.load().get("filings", []):
        if f.get("list") or (f.get("date") or "") < cutoff:
            continue
        authority = f.get("authority")
        acquirer, target = f.get("acquirer"), f.get("target")
        if authority == mf.COMESA and not (acquirer and target):
            pair = comesa_parties(f.get("excerpt", ""))
            acquirer, target = pair if pair else (None, None)
        if not (acquirer and target):
            continue
        market = (f.get("markets") or [None])[0]
        hint = market
        if authority == mf.KENYA:
            if not str(f.get("outcome") or "").startswith("approved"):
                continue
            verb, tail = "acquires", f"{authority} approves"
        elif authority in (mf.NIGERIA, mf.BOTSWANA) and market in ("NG", "BW"):
            verb = "to acquire"
            tail = "notified to Nigeria's FCCPC" if market == "NG" else "Botswana competition authority decision"
        elif authority == mf.NAMIBIA:
            verb, hint = "to acquire", "NA"
            tail = ("notified to Namibia's competition commission" if f.get("stage") == "under_review"
                    else "Namibian Competition Commission decision")
        elif authority == mf.COMESA:
            verb = "to acquire"
            tail = ("COMESA competition commission decision" if "Decision" in (f.get("excerpt") or "")[:200]
                    else "notified to the COMESA competition commission")
            hint = None                 # the notice covers 21 states; the extractor places the deal from the names
        else:
            continue
        acquirer, target = (_clean_company(str(x)) for x in (acquirer, target))
        acquirer = _title_spelling(acquirer, f.get("parties") or [])
        if len(acquirer) > 90 or len(target) > 90 or re.match(r"(?i)(the\s+)?(entire|issued|shares?|stake)\b", target):
            continue                                              # a parsed phrase, not a company name
        if re.match(r"([A-Za-z]\s|\d)", acquirer) or "(pty)" in f"{acquirer}{target}".lower():
            continue                                              # the extractor would drop a one-letter first word
        if authority in (mf.NAMIBIA, mf.COMESA) and (_NOT_A_COMPANY.search(target) or _NOT_A_COMPANY.search(acquirer)
                                                      or re.match(r"(?i)the\s", target)):
            continue                                              # a farm, a licence interest or an asset, not a company
        if authority == mf.COMESA:
            if not (deals_mod._african_party([acquirer, target]) or countries_in_text(f"{acquirer} {target}")
                    or re.search(r"(?i)\bafrica", f"{acquirer} {target}")):
                continue                                          # a global deal that merely filed with COMESA
            found = countries_in_text(f"{acquirer} {target}")
            hint = found[0].iso2 if len({c.iso2 for c in found}) == 1 else None
            home = None if hint else _target_home(f)
            if home:
                # The extractor does not place a deal on a hint alone, so the incorporation country the notice
                # gives for the target goes into the headline: "Stratton Africa Holdings Limited (Mauritius)".
                hint, target = home, f"{target} ({get_country(home).name})"
        elif authority == mf.NAMIBIA:
            if not (deals_mod._african_party([acquirer, target]) or _NAMIBIAN_LINK.search(
                    f"{f.get('acquirer')} {f.get('target')} {f.get('title')}")):
                continue                                          # a global deal that merely filed in Namibia
        elif authority != mf.KENYA and not (deals_mod._african_party([acquirer, target]) or
                                            all(_LOCAL_FORM.search(n) for n in (acquirer, target))):
            continue                                              # a global deal that merely filed here
        acquirer, target = _tidy_for_headline(acquirer, brackets=True), _tidy_for_headline(target)
        assets = re.search(r"(?i)\b(certain|the)\s+assets\s+of\b", f.get("excerpt", ""))
        if assets:
            target = f"{target} assets"
        when = min(f["date"], (today or today_utc()).isoformat())    # month-level dates are never in the future
        title = f"{acquirer} {verb} {target}, {tail}"
        if any(o["title"] == title for o in out):
            continue                                              # the same notice published twice
        snippet = f"{f.get('excerpt', '')} Target is active in {f['target_activity']}." if f.get("target_activity") else f.get("excerpt", "")
        out.append({"title": title, "snippet": snippet, "date": when,
                    "publisher": authority, "url": f.get("url", ""), "country_hint": hint, "africa_source": True,
                    "feed": "regulatory filings"})
    return out


# ── Extraction ────────────────────────────────────────────────────────────────

def to_deals(items: Iterable[dict]) -> list[dict]:
    out = []
    for it in items:
        d = deals_mod.extract_deal(it["title"], it.get("snippet", ""), published=it.get("date"),
                                   publisher=it.get("publisher", ""), url=it.get("url", ""),
                                   publisher_url=it.get("publisher_url", ""), country_hint=it.get("country_hint"), africa_source=it.get("africa_source", False))
        if d:
            out.append(d)
    return out


def event_id(title: str) -> str:
    return hashlib.sha1(re.sub(r"\W+", " ", title.lower()).strip().encode()).hexdigest()[:16]


# Countries outside Africa, in English, French and Portuguese spellings. A story that names one of these and no
# African country is foreign news a country search happened to return ("Paraguay's Ueno Bank" for a French-language
# Senegal query), so it must not inherit the search's country.
_FOREIGN_COUNTRIES = re.compile(r"(?i)\b(" + "|".join([
    "united states", "u\\.s\\.", "usa", "états-unis", "etats-unis", "estados unidos", "america", "amérique",
    "canada", "mexico", "mexique", "méxico", "brazil", "brésil", "brasil", "argentina", "argentine", "chile", "chili",
    "colombia", "colombie", "peru", "pérou", "paraguay", "paraguai", "uruguay", "uruguai", "bolivia", "bolivie",
    "venezuela", "ecuador", "équateur", "cuba", "haiti", "haïti", "jamaica", "jamaïque", "panama", "costa rica",
    "guatemala", "honduras", "nicaragua", "el salvador", "dominican republic", "république dominicaine",
    "united kingdom", "royaume-uni", "reino unido", "britain", "england", "angleterre", "scotland", "ireland",
    "irlande", "france", "germany", "allemagne", "alemanha", "spain", "espagne", "espanha", "portugal", "italy",
    "italie", "itália", "netherlands", "pays-bas", "belgium", "belgique", "switzerland", "suisse", "austria",
    "autriche", "sweden", "suède", "norway", "norvège", "denmark", "danemark", "finland", "finlande", "poland",
    "pologne", "russia", "russie", "rússia", "ukraine", "ucrânia", "turkey", "türkiye", "turquie", "greece",
    "grèce", "romania", "roumanie", "hungary", "hongrie", "czech republic", "serbia", "serbie",
    "china", "chine", "japan", "japon", "japão", "south korea", "corée du sud", "north korea", "corée du nord",
    "india", "inde", "índia", "pakistan", "bangladesh", "sri lanka", "indonesia", "indonésie", "malaysia", "malaisie",
    "singapore", "singapour", "thailand", "thaïlande", "vietnam", "viêt nam", "philippines", "taiwan", "taïwan",
    "hong kong", "australia", "australie", "austrália", "new zealand", "nouvelle-zélande", "saudi arabia",
    "arabie saoudite", "arábia saudita", "united arab emirates", "émirats arabes unis", "emirados árabes", "qatar",
    "kuwait", "koweït", "bahrain", "bahreïn", "oman", "iran", "irã", "iraq", "irak", "israel", "israël", "jordan",
    "jordanie", "lebanon", "liban", "syria", "syrie", "yemen", "yémen", "afghanistan", "kazakhstan", "uzbekistan",
]) + r")\b")


_AFRICA_WORD = re.compile(r"(?i)\b(africa|african|afrique|africain|africaine|áfrica|africano|africana)")


def names_only_foreign_countries(text: str) -> bool:
    """True when a headline names a country outside Africa and nothing African: no African country (hyphenated
    pairs such as "Zambia-Saudi" included) and no mention of Africa."""
    text = text or ""
    if not _FOREIGN_COUNTRIES.search(text) or _AFRICA_WORD.search(text):
        return False
    return not countries_in_text(text.replace("-", " "))


_CREDIT_SIGNALS = {"credit_risk", "distressed_asset", "debt_restructuring"}
_GLOBAL_AGENCY = re.compile(r"(?i)\b(moody'?s|moody’s|s&p|standard\s+&\s+poor'?s|fitch)\b")


def to_events(items: Iterable[dict], min_score: float = 0.7) -> list[dict]:
    """Corporate events: headlines that match a signal rule at min_score or above."""
    out = []
    for it in items:
        title = it["title"]
        hits = [(t, s) for t, _, s in _match_rules(title) if s >= min_score]
        if not hits:
            continue
        signal_type, score = max(hits, key=lambda h: h[1])
        if not is_corporate_event(title, signal_type.value):
            continue                                    # a fine, probe or resignation about people or politics
        # The publisher's own name says where it is published, not where the story is ("Investing.com South Africa"
        # on a Polish outlook cut), so it is left out of the text a country is read from.
        snippet = it.get("snippet", "") or ""
        if it.get("publisher"):
            snippet = snippet.replace(it["publisher"], " ")
        text = f"{title} {snippet}"
        countries = [c.iso2 for c in countries_in_text(text)]
        if not countries and it.get("country_hint") and not names_only_foreign_countries(text):
            countries.append(it["country_hint"])
        if not countries:
            from src.data.african_companies import countries_of_companies
            countries = countries_of_companies(text)      # "KETRACO faces liquidation petition": Kenya's grid company
        if not countries and re.search(r"(?i)\bbusiness\s+rescue\b", text) and not names_only_foreign_countries(text):
            countries.append("ZA")                      # a South African insolvency procedure (Companies Act, chapter 6)
        if not countries and signal_type.value in _CREDIT_SIGNALS and (
                names_only_foreign_countries(text) or _GLOBAL_AGENCY.search(title)):
            # A rating action or default placed nowhere in Africa (Fitch on Paraguay, Moody's on Hertz): the pan-African
            # credit searches return global coverage too. African agencies' actions (GCR, Agusto) are African by remit.
            continue
        out.append({
            "id": event_id(title),
            "day": it.get("date"),
            "headline": title,
            "publisher": it.get("publisher", ""),
            "url": it.get("url", ""),
            "publisher_url": it.get("publisher_url") or None,
            "signal_type": signal_type.value,
            "rule_score": score,
            "direction": evidence_direction(signal_type, title),
            "credibility": _source_credibility(it.get("publisher", "")),
            "country": countries[0] if countries else None,
            "countries": countries,
            "sector": deals_mod.classify_sector(f"{title} {it.get('snippet', '')}"),
        })
    return out


def run(window: str = "when:2d", **kw) -> tuple[list[dict], list[dict], int]:
    """(deals, events, headline count) for the window."""
    items = asyncio.run(collect(window, **kw))
    return to_deals(items), to_events(items), len(items)


def today_utc() -> date:
    return datetime.now(timezone.utc).date()
