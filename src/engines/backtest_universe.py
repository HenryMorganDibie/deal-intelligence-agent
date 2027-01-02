"""
The backtest universe: about 2,000 listed companies, built from public, reproducible sources.

  United States   the largest SEC filers by public float (EDGAR XBRL frames, dei:EntityPublicFloat
                  for mid-2024), mapped to tickers with EDGAR's company_tickers.json.
  Africa          every company listed on the JSE, NGX, Egyptian Exchange, Casablanca, NSE Kenya,
                  BRVM and Ghana Stock Exchange, from African Markets' listed-company tables.
  United Kingdom  the FTSE 100 and FTSE 250 constituents (Wikipedia, CC BY-SA), replayed on announcements
                  from the FCA National Storage Mechanism. Added to the committed file with --universe-uk,
                  which leaves every other row as it is.
  Original 46     the hand-picked universe, kept so earlier results remain comparable.

    python main.py backtest --universe       # rebuilds docs/backtest_universe.csv

The CSV is committed, so the universe a result was computed on is always on record.
"""
from __future__ import annotations

import csv
import io
import logging
import re
from pathlib import Path
from typing import Optional

import httpx

log = logging.getLogger(__name__)

UNIVERSE_PATH = Path(__file__).resolve().parents[2] / "docs" / "backtest_universe.csv"
# The African names alone, bundled with the service (docs/ is not): the corporate-event filter and Corporate
# of the Week recognise a listed company by them.
LISTED_NAMES_PATH = Path(__file__).resolve().parents[1] / "data" / "african_listed_companies.json"
N_US = 1000
SEC_HEADERS = {"User-Agent": "DealIntelligence research info@deal-intelligence.app"}
BROWSER = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 Chrome/120 Safari/537.36"}
# African Markets exchange code -> (Yahoo-style suffix our tools understand, label)
AFRICAN_EXCHANGES = {
    "jse": (".JO", "JSE"), "ngse": (".LG", "NGX"), "egx": (".CA", "EGX"), "bvc": (".CS", "Casablanca"),
    "nse": (".NR", "NSE Kenya"), "brvm": (".BV", "BRVM"), "gse": (".GH", "GSE"),
}
_SUFFIX = re.compile(r"(,?\s+(inc\.?|incorporated|corp\.?|corporation|co\.?|company|ltd\.?|limited|plc|p\.l\.c\.|"
                     r"n\.v\.|s\.a\.|ag|se|holdings?\s+inc\.?|[/\\][a-z]{2}[/\\]|\(the\)))+$", re.IGNORECASE)
_SMALL = {"of", "and", "the", "for", "de", "du", "la", "le", "et", "des", "in", "on", "at"}
COLUMNS = ["company", "ticker", "cik", "market", "exchange", "source", "public_float_usd", "sector"]


def query_name(name: str) -> str:
    """'Apple Inc.' -> 'Apple', 'NVIDIA CORP' -> 'Nvidia': the form a headline uses."""
    n = re.sub(r"\s*[/\\][A-Za-z]{2}[/\\]?\s*$", "", name.strip())
    n = re.sub(r"\s*[/\\][A-Za-z]{2}[/\\]\s*", " ", n)
    n = _SUFFIX.sub("", n).strip(" ,.&")
    n = re.sub(r"\s+(com|&)$", "", n, flags=re.IGNORECASE)
    if n.isupper() and len(n) > 4:
        n = " ".join(w.lower() if w.lower() in _SMALL else w if len(w) <= 3 else w.capitalize() for w in n.split())
    return re.sub(r"\s+", " ", n).strip()


MAX_PLAUSIBLE_FLOAT = 4e12     # above any US company's public float: a filer tagged the wrong scale


def _frame(client: httpx.Client, concept: str, unit: str, period: str) -> list[dict]:
    try:
        return client.get(f"https://data.sec.gov/api/xbrl/frames/dei/{concept}/{unit}/{period}.json").json()["data"]
    except (httpx.HTTPError, ValueError, KeyError):
        return []


def _rescale(value: float, shares: Optional[float]) -> Optional[float]:
    """Fix floats tagged at the wrong scale: an implied price above $10,000 a share means thousands were
    entered as units (repeatedly, for some filers). Without a share count, only the hard ceiling applies."""
    if shares:
        while value / shares > 10_000:
            value /= 1000
    return value if 0 < value <= MAX_PLAUSIBLE_FLOAT else None


def us_companies(client: httpx.Client, n: int = N_US) -> list[dict]:
    """Largest US filers by public float: each company's median across mid-2023, 2024 and 2025, with
    mis-scaled values corrected against shares outstanding."""
    import statistics
    floats: dict[int, list[float]] = {}
    names: dict[int, str] = {}
    for period in ("CY2023Q2I", "CY2024Q2I", "CY2025Q2I"):
        shares = {int(f["cik"]): float(f["val"]) for f in _frame(client, "EntityCommonStockSharesOutstanding", "shares", period)
                  if f.get("val")}
        for f in _frame(client, "EntityPublicFloat", "USD", period):
            cik = int(f["cik"])
            v = _rescale(float(f.get("val") or 0), shares.get(cik))
            if v:
                floats.setdefault(cik, []).append(v)
            if any(ch.islower() for ch in f.get("entityName", "")):
                names[cik] = f["entityName"]
    frames = [{"cik": cik, "val": statistics.median(v)} for cik, v in floats.items()]
    tickers = client.get("https://www.sec.gov/files/company_tickers.json").json().values()
    by_cik: dict[int, dict] = {}
    for t in tickers:
        by_cik.setdefault(int(t["cik_str"]), t)          # first listed ticker is the primary class
    rows = []
    for f in sorted(frames, key=lambda f: -float(f.get("val") or 0)):
        t = by_cik.get(int(f["cik"]))
        if not t or not re.fullmatch(r"[A-Z]{1,5}", t["ticker"]):
            continue
        rows.append({"company": query_name(names.get(int(f["cik"]), t["title"])), "ticker": t["ticker"],
                     "cik": f"{int(f['cik']):010d}", "market": "us", "exchange": "US",
                     "source": "SEC EDGAR public float, median of mid-2023 to mid-2025",
                     "public_float_usd": round(float(f["val"])), "sector": ""})
        if len(rows) >= n:
            break
    return rows


def african_companies(client: httpx.Client) -> list[dict]:
    """JSE from its listed-companies table; the other exchanges from the company index each page embeds."""
    import pandas as pd
    rows = []
    r = client.get("https://www.african-markets.com/en/stock-markets/jse/listed-companies")
    r.raise_for_status()
    table = next(t for t in pd.read_html(io.StringIO(r.text)) if {"Company", "Symbol"} <= set(t.columns))
    for _, x in table.iterrows():
        sym = re.sub(r"[^A-Z0-9]", "", str(x["Symbol"]).upper())
        if sym:
            rows.append({"company": query_name(str(x["Company"])), "ticker": sym + ".JO", "cik": "", "market": "africa",
                         "exchange": "JSE", "source": "African Markets listed companies", "public_float_usd": "",
                         "sector": str(x.get("Sector") or "")})
    index = re.findall(r'"ticker":\s*"([^"]+)",\s*"isin":\s*"[^"]*",\s*"company":\s*"([^"]+)",\s*"lien":\s*"[^"]*?/stock-markets/([a-z]+)/',
                       r.text)
    for ticker, company, code in index:
        if code not in AFRICAN_EXCHANGES or code == "jse":
            continue
        suffix, label = AFRICAN_EXCHANGES[code]
        sym = re.sub(r"[^A-Z0-9]", "", ticker.upper())
        if sym:
            rows.append({"company": query_name(company), "ticker": sym + suffix, "cik": "", "market": "africa",
                         "exchange": label, "source": "African Markets listed companies", "public_float_usd": "", "sector": ""})
    return rows


UK_INDEXES = ("FTSE_100_Index", "FTSE_250_Index")
UK_SOURCE = "Wikipedia FTSE 100 and FTSE 250 constituents (CC BY-SA)"
WIKI_HEADERS = {"User-Agent": "DealIntelligenceResearch/1.0 (+https://deal-intelligence.app)"}


def yahoo_uk_symbol(epic: str) -> Optional[str]:
    """London EPIC -> Yahoo Finance symbol: 'VOD' -> 'VOD.L', 'BT.A' -> 'BT-A.L', 'BP.' -> 'BP.L'; None if it is not one."""
    e = re.sub(r"\[.*?\]", "", str(epic)).strip().upper().rstrip(".").replace(".", "-")
    return e + ".L" if re.fullmatch(r"[A-Z0-9]{1,6}(-[A-Z])?", e) else None


def _wiki_page(client: httpx.Client, page: str) -> str:
    """Rendered HTML of a Wikipedia page through its API. A 429 is a temporary throttle: wait as long as the
    server asks (at most 60 s) and try again, twice. Any other error is raised."""
    import time
    for attempt in range(3):
        r = client.get("https://en.wikipedia.org/w/api.php",
                       params={"action": "parse", "page": page, "prop": "text", "format": "json"})
        if r.status_code == 200:
            return r.json()["parse"]["text"]["*"]
        if r.status_code != 429 or attempt == 2:
            r.raise_for_status()
        time.sleep(min(60, float(r.headers.get("retry-after") or 10 * (attempt + 1))))
    raise RuntimeError("unreachable")


def uk_companies(client: httpx.Client) -> list[dict]:
    """FTSE 100 and FTSE 250 constituents with their London tickers, from Wikipedia's constituent tables."""
    import time

    import pandas as pd
    rows: list[dict] = []
    for i, page in enumerate(UK_INDEXES):
        if i:
            time.sleep(2)
        tables = pd.read_html(io.StringIO(_wiki_page(client, page)))
        table = next(t for t in tables if any("Ticker" in str(c) for c in t.columns) and "Company" in map(str, t.columns))
        tick = next(c for c in table.columns if "Ticker" in str(c))
        sector = next((c for c in table.columns if "sector" in str(c).lower()), None)
        for _, x in table.iterrows():
            sym = None if pd.isna(x[tick]) else yahoo_uk_symbol(x[tick])
            name = query_name(re.sub(r"\[.*?\]", "", str(x["Company"])))
            if sym and len(name) >= 2:          # two letters is enough here: BP, BT
                rows.append({"company": name, "ticker": sym, "cik": "", "market": "uk", "exchange": "LSE",
                             "source": UK_SOURCE, "public_float_usd": "",
                             "sector": re.sub(r"\[.*?\]", "", str(x[sector])) if sector is not None else ""})
    return rows


_NAME_FILLER = {"group", "holdings", "holding", "the", "of", "and", "plc", "ord", "ltd", "limited", "company", "co",
                "corporation", "corp", "inc", "international", "global", "trust", "investment", "investments", "fund",
                "capital", "uk", "nv", "sa", "ag", "se"}


def _name_words(name: str) -> list[str]:
    return [w for w in re.sub(r"[^a-z0-9 ]+", " ", (name or "").lower()).split() if w not in _NAME_FILLER]


def names_agree(listed: str, *yahoo_names: Optional[str]) -> bool:
    """True when Yahoo's name for a ticker shares the listed company's first distinctive word, so a ticker that
    Wikipedia (or anyone) mapped to the wrong company is caught. A name with no distinctive word cannot be
    checked and is accepted."""
    mine = _name_words(listed)
    if not mine:
        return True
    theirs = [w for n in yahoo_names for w in _name_words(n or "")]
    joined_theirs, joined_mine = "".join(theirs), "".join(mine)
    if joined_mine and (joined_mine in joined_theirs or (joined_theirs and joined_theirs in joined_mine)):
        return True                                   # 'WHSmith' and 'WH Smith'
    return any(len(w) >= 3 and (w in theirs or w.rstrip("s") in joined_theirs) for w in mine)   # 'Wetherspoons'/'Wetherspoon'


def unverified_uk(rows: list[dict], quotes=None) -> list[dict]:
    """The UK rows whose ticker Yahoo names as a different company. Rows Yahoo has no name for are not flagged."""
    if quotes is None:
        from src.engines import yahoo
        quotes = yahoo.quotes
    q = quotes([r["ticker"] for r in rows])
    bad = []
    for r in rows:
        v = q.get(r["ticker"]) or {}
        names = (v.get("longName"), v.get("shortName"))
        if any(names) and not names_agree(r["company"], *names):
            bad.append({**r, "yahoo_name": v.get("longName") or v.get("shortName")})
    return bad


def add_uk(path: Optional[Path] = None, rows: Optional[list[dict]] = None, verify: bool = True) -> tuple[int, int]:
    """Add the UK names to the committed universe file, leaving every other row untouched. Idempotent: a company
    already in the file, by ticker or by name, is skipped. Each new ticker is checked against Yahoo's name for
    it, and a mismatch is left out and logged. Returns (added, total)."""
    p = path or UNIVERSE_PATH
    with p.open(newline="") as f:
        existing = list(csv.DictReader(f))
    if rows is None:
        with httpx.Client(timeout=60, headers=WIKI_HEADERS, follow_redirects=True) as c:
            rows = uk_companies(c)
    seen = {r["ticker"] for r in existing}
    names = {r["company"].lower() for r in existing}
    skip = set()
    if verify:
        fresh = [r for r in rows if r["ticker"] not in seen and r["company"].lower() not in names]
        for r in unverified_uk(fresh):
            log.warning("UK ticker %s is %s on Yahoo, not %s: left out", r["ticker"], r["yahoo_name"], r["company"])
            skip.add(r["ticker"])
    added = []
    for r in rows:
        if r["ticker"] in seen or r["company"].lower() in names or r["ticker"] in skip:
            continue
        seen.add(r["ticker"])
        names.add(r["company"].lower())
        added.append(r)
    with p.open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=COLUMNS)
        w.writeheader()
        w.writerows(existing + added)
    return len(added), len(existing) + len(added)


def build() -> list[dict]:
    from src.engines.historical_backtest import UNIVERSE
    sec = httpx.Client(timeout=60, headers=SEC_HEADERS, follow_redirects=True)
    web = httpx.Client(timeout=60, headers=BROWSER, follow_redirects=True)
    original = [{"company": e[0], "ticker": e[1], "cik": e[2] if len(e) > 2 else "",
                 "market": "us" if "." not in e[1] else "africa", "exchange": "", "source": "original 46",
                 "public_float_usd": "", "sector": ""} for e in UNIVERSE]
    seen = {r["ticker"] for r in original}
    names = {r["company"].lower() for r in original}
    rows = list(original)
    uk: list[dict] = []
    try:
        with httpx.Client(timeout=60, headers=WIKI_HEADERS, follow_redirects=True) as c:
            uk = uk_companies(c)
    except Exception as exc:  # noqa: BLE001 - the UK list is optional; the rest of the universe still builds
        log.warning("UK constituents not added: %s", exc)
    for r in us_companies(sec) + african_companies(web) + uk:
        if r["ticker"] in seen or r["company"].lower() in names or len(r["company"]) < 3:
            continue
        seen.add(r["ticker"])
        names.add(r["company"].lower())
        rows.append(r)
    write_listed_names(rows)
    UNIVERSE_PATH.parent.mkdir(parents=True, exist_ok=True)
    with UNIVERSE_PATH.open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=COLUMNS)
        w.writeheader()
        w.writerows(rows)
    return rows


def write_listed_names(rows: list[dict]) -> None:
    import json
    # Each name with its home market, from its exchange (BRVM listings are mostly Ivorian).
    by_exchange = {"JSE": "ZA", "NGX": "NG", "EGX": "EG", "Casablanca": "MA", "NSE Kenya": "KE", "GSE": "GH", "BRVM": "CI"}
    by_suffix = {sfx: by_exchange[label] for sfx, label in AFRICAN_EXCHANGES.values()}
    names = {r["company"]: by_exchange.get(r.get("exchange") or "") or next(
                 (iso for sfx, iso in by_suffix.items() if (r.get("ticker") or "").upper().endswith(sfx)), None)
             for r in rows if r.get("market") == "africa" and r.get("company")}
    LISTED_NAMES_PATH.write_text(json.dumps(dict(sorted(names.items())), ensure_ascii=False, indent=0) + "\n",
                                 encoding="utf-8")


def load(path: Optional[Path] = None) -> list[tuple]:
    """(company, ticker, cik or None) for every company in the committed universe file."""
    p = path or UNIVERSE_PATH
    if not p.exists():
        from src.engines.historical_backtest import UNIVERSE
        return list(UNIVERSE)
    with p.open() as f:
        return [(r["company"], r["ticker"], r["cik"] or None) for r in csv.DictReader(f)]
