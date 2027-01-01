"""
African equity markets: one daily snapshot of every listed share on 16 exchanges, their benchmark indices and
the dollar exchange rates, and the views built from it (exchange tiles, movers, sectors, screener, search).

Sources, all free and public:

  * african-markets.com listing tables: price, 1-day and year-to-date change, market capitalisation and the
    trade date of every share on NGX, EGX, Casablanca, BRVM, GSE, BSE, DSE, LuSE, MSE, NSX, RSE, SEM, ZSE and
    BVMT; and the 17 benchmark indices (level, 1-day change).
  * NGX's own daily price list (volume, value, trades), which supersedes the listing table for NGX prices.
  * myStocks for Nairobi (price, 1-day change, volume, sector; the NSE site sits behind a captcha).
  * Yahoo Finance's batch chart endpoint for Johannesburg (price, change, volume, year-to-date from the first
    close of the year). Yahoo quotes JSE shares in cents.
  * open.er-api.com for spot dollar rates and the currency-api archive on jsDelivr for 1 January's rates,
    which turn local year-to-date returns into dollar returns.

Each source fails on its own: a missing exchange is reported, never filled in. A quote whose trade date is more
than STALE_DAYS old is marked stale, and stale quotes are left out of movers, sector moves and exchange returns.
"""
from __future__ import annotations

import html as html_mod
import json
import logging
import re
import statistics
import time
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Iterable, Optional

import httpx

from src.utils.paths import DATA_DIR
from src.utils.storage import load_json, save_json

log = logging.getLogger(__name__)

AM_BASE = "https://www.african-markets.com/en/stock-markets/{slug}/listed-companies"
NGX_PRICE_LIST = "https://doclib.ngxgroup.com/REST/api/statistics/equities/?market=&sector=&orderby=&pageSize=500&pageNo=0"
NSE_PRICE_LIST = "https://live.mystocks.co.ke/m/pricelist"
YAHOO_SPARK = "https://query1.finance.yahoo.com/v7/finance/spark"
USE_PRICES = "https://www.use.or.ug/api/delayed-data"
USE_EQUITIES = "https://www.use.or.ug/securities/equities"
ESX_LISTED = "https://esx.et/equity-market/listed-companies/"
ZSEH_API = "https://ds88jcmqc11je.cloudfront.net/api/fetch/{kind}?exchange=VFEX"
BVMAC_API = "https://bosxch.bvm-ac.org/ws_api/"
BODIVA_SUMMARY = "https://www.bodiva.ao/reports/controllers/excel/Export/ResumoMercados.php"
SGBV_HOME = "https://www.sgbv.dz/"
SGBV_COMPANIES = "https://www.sgbv.dz/?page=ligne_societe&lang=fr"
ESE_HOME = "https://www.ese.co.sz/"
MERJ_PRICES = "https://www.merj.exchange/api/merj-prices"
MERJ_ISSUERS = "https://www.merj.exchange/api/issuers"
ILBOURSA_TUNIS = "https://www.ilboursa.com/marches/aaz"
NSX_COMPANIES = "https://nsx.com.na/listing/listed-companies/"
_BROWSER = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124 Safari/537.36"}
FX_LATEST = "https://open.er-api.com/v6/latest/USD"
FX_ON_DATE = "https://cdn.jsdelivr.net/npm/@fawazahmed0/currency-api@{day}/v1/currencies/usd.json"

STALE_DAYS = 7
SNAPSHOT_PATH = DATA_DIR / "market_snapshot.json"   # the local copy; the hosted API keeps snapshots in Supabase
_HEADERS = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 Chrome/120 Safari/537.36",
            "Accept": "text/html,application/json"}
# Yahoo throttles (429) a full browser user agent from datacentre addresses and serves a bare one.
_YAHOO_HEADERS = {"User-Agent": "Mozilla/5.0"}


@dataclass(frozen=True)
class Exchange:
    key: str
    name: str
    country: str            # ISO2; BRVM's home is Côte d'Ivoire (regional exchange of eight WAEMU states)
    currency: str
    slug: str               # african-markets.com path
    index: str              # the benchmark as the index table names it
    mcap: str = "local_bn"  # the listing table's M.Cap column: billions of local currency, or billions of shares
    source: str = "listing"


EXCHANGES: dict[str, Exchange] = {e.key: e for e in (
    Exchange("jse", "Johannesburg Stock Exchange", "ZA", "ZAR", "jse", "JSE ASI", source="yahoo"),
    Exchange("ngx", "Nigerian Exchange", "NG", "NGN", "ngse", "NGX ASI"),
    Exchange("egx", "Egyptian Exchange", "EG", "EGP", "egx", "EGX 30", mcap="shares_bn"),
    Exchange("nse", "Nairobi Securities Exchange", "KE", "KES", "nse", "NSE ASI", source="mystocks"),
    Exchange("bvc", "Casablanca Stock Exchange", "MA", "MAD", "bvc", "MASI"),
    Exchange("brvm", "BRVM (West African regional exchange)", "CI", "XOF", "brvm", "BRVM-CI"),
    Exchange("gse", "Ghana Stock Exchange", "GH", "GHS", "gse", "GSE-CI"),
    Exchange("sem", "Stock Exchange of Mauritius", "MU", "MUR", "sem", "SEM ASI"),
    Exchange("bvmt", "Bourse de Tunis", "TN", "TND", "bvmt", "TUNINDEX"),
    Exchange("bse", "Botswana Stock Exchange", "BW", "BWP", "bse", "BSE DCI"),
    Exchange("dse", "Dar es Salaam Stock Exchange", "TZ", "TZS", "dse", "DSE ASI"),
    Exchange("luse", "Lusaka Securities Exchange", "ZM", "ZMW", "luse", "LuSE ASI"),
    Exchange("mse", "Malawi Stock Exchange", "MW", "MWK", "mse", "MSE ASI"),
    Exchange("nsx", "Namibian Stock Exchange", "NA", "NAD", "nsx", "NSX OI"),
    Exchange("rse", "Rwanda Stock Exchange", "RW", "RWF", "rse", "RSE ASI"),
    Exchange("zse", "Zimbabwe Stock Exchange", "ZW", "ZWG", "zse", "ZSE ASI"),
    Exchange("use", "Uganda Securities Exchange", "UG", "UGX", "use", "USE ASI", source="use"),
    Exchange("esx", "Ethiopian Securities Exchange", "ET", "ETB", "esx", "", source="esx"),
    Exchange("vfex", "Victoria Falls Stock Exchange", "ZW", "USD", "vfex", "VFEX ASI", source="vfex"),
    Exchange("bvmac", "BVMAC (Central African regional exchange)", "GA", "XAF", "bvmac", "", source="bvmac"),
    Exchange("bodiva", "BODIVA (Angola)", "AO", "AOA", "bodiva", "", source="bodiva"),
    Exchange("sgbv", "Algiers Stock Exchange", "DZ", "DZD", "sgbv", "DZAIRINDEX", source="sgbv"),
    Exchange("ese", "Eswatini Stock Exchange", "SZ", "SZL", "ese", "ESE ASI", source="ese"),
    Exchange("merj", "MERJ Exchange (Seychelles)", "SC", "USD", "merj", "", source="merj"),
)}
_BY_SLUG = {e.slug: e for e in EXCHANGES.values()}


def _client() -> httpx.Client:
    return httpx.Client(timeout=30, follow_redirects=True, headers=_HEADERS)


# ── Parsing helpers ───────────────────────────────────────────────────────────

_TAG = re.compile(r"<[^>]+>")
_ROW = re.compile(r'<tr class="tabrow[^"]*">(.*?)</tr>', re.S)
_CELL = re.compile(r"<td[^>]*>(.*?)</td>", re.S)


def _text(cell: str) -> str:
    return html_mod.unescape(_TAG.sub("", cell)).replace("\xa0", " ").strip()


def _num(s: Optional[str]) -> Optional[float]:
    """'1,341.90' -> 1341.9; '-' or '' -> None."""
    s = (s or "").replace(",", "").strip()
    if not s or s in {"-", "—"}:
        return None
    try:
        return float(s)
    except ValueError:
        return None


def _pct(s: Optional[str]) -> Optional[float]:
    """'+9.80%' -> 0.098."""
    v = _num((s or "").replace("%", "").replace("+", ""))
    return None if v is None else round(v / 100, 6)


def _volume(s: Optional[str]) -> Optional[float]:
    """'2.75M' -> 2750000; '21,308' -> 21308."""
    s = (s or "").replace(",", "").strip()
    mult = {"K": 1e3, "M": 1e6, "B": 1e9}.get(s[-1:].upper(), 1)
    v = _num(s[:-1] if mult != 1 else s)
    return None if v is None else v * mult


def _day_month(s: str, today: date) -> Optional[str]:
    """'27/10' -> the most recent such date on or before today (the table gives no year)."""
    m = re.fullmatch(r"(\d{1,2})/(\d{1,2})", (s or "").strip())
    if not m:
        return None
    d, mo = int(m.group(1)), int(m.group(2))
    for year in (today.year, today.year - 1):
        try:
            day = date(year, mo, d)
        except ValueError:
            return None
        if day <= today + timedelta(days=1):         # a day ahead allows for exchanges east of UTC
            return day.isoformat()
    return None


def _table(page: str, ruleset: str) -> Optional[str]:
    m = re.search(r'<table id="tab_\w+" class="tabtable-' + ruleset + r'.*?</table>', page, re.S)
    return m.group(0) if m else None


# ── african-markets.com ───────────────────────────────────────────────────────

def parse_listing(page: str, exchange: Exchange, today: Optional[date] = None) -> list[dict]:
    """Every share in an exchange's listing table: symbol (the page's company code), name, sector, price, 1-day
    and year-to-date change, market capitalisation (local currency) or shares outstanding, and trade date."""
    today = today or date.today()
    table = _table(page, "rs_01k0jris")
    if not table:
        return []
    head = re.search(r"<thead>(.*?)</thead>", table, re.S)
    # Most tables read Company, Sector, Price, 1D, YTD, M.Cap, Date. Tunis adds a Symbol column, has no cap, and
    # labels its price column "1D" and its 1-day column "Change".
    with_symbol = bool(head) and [_text(c) for c in _CELL.findall(head.group(1))][1:2] == ["Symbol"]
    out = []
    for row in _ROW.findall(table):
        cells = [_text(c) for c in _CELL.findall(row)]
        code = re.search(r"code=([^'\"&]+)", row)
        if len(cells) < 7 or not code:
            continue                                    # header, or a table without prices (JSE, NSE)
        if with_symbol:
            name, _, sector, price, d1, ytd, day = cells[:7]
            mcap = ""
        else:
            name, sector, price, d1, ytd, mcap, day = cells[:7]
        p = _num(price)
        if not p or p <= 0:
            continue
        quote = {"symbol": html_mod.unescape(code.group(1)).strip().upper(), "name": name, "sector": sector or None,
                 "price": p, "chg_1d": _pct(d1), "ytd": _pct(ytd), "date": _day_month(day, today)}
        m = _num(mcap)
        if m and m > 0 and m != p:                      # a cap equal to the price is a known table glitch
            if exchange.mcap == "shares_bn":
                quote["shares"] = m * 1e9
                quote["mcap"] = round(m * 1e9 * p, 2)
            else:
                quote["mcap"] = round(m * 1e9, 2)
                quote["shares"] = round(m * 1e9 / p)
        out.append(quote)
    return out


def parse_listing_names(page: str) -> list[dict]:
    """(name, symbol, sector) from a listing table without prices: JSE's carries a Symbol column; NSE's none."""
    table = _table(page, "rs_01k0jris")
    out = []
    for row in _ROW.findall(table or ""):
        cells = [_text(c) for c in _CELL.findall(row)]
        if len(cells) >= 3 and cells[0] != "Company" and re.fullmatch(r"[A-Z0-9]{2,6}", cells[1] or ""):
            out.append({"name": cells[0], "symbol": cells[1], "sector": cells[2] or None})
    return out


def parse_indices(page: str, today: Optional[date] = None) -> list[dict]:
    """The benchmark-index table every listing page carries: exchange, index name, level, 1-day change, date."""
    today = today or date.today()
    out = []
    for row in _ROW.findall(_table(page, "rs_m316x72x") or ""):
        slug = re.search(r"/stock-markets/(\w+)'", row)
        cells = [_text(c) for c in _CELL.findall(row)]
        if not slug or len(cells) < 5:
            continue
        ex = _BY_SLUG.get(slug.group(1))
        level = _num(cells[2])
        if ex and level:
            out.append({"exchange": ex.key, "name": cells[1], "level": level, "chg_1d": _pct(cells[3]),
                        "date": _day_month(cells[4], today)})
    return out


# ── Exchanges' own lists ──────────────────────────────────────────────────────

def _previous_weekday(day: Optional[str]) -> Optional[str]:
    try:
        d = date.fromisoformat(day or "") - timedelta(days=1)
    except ValueError:
        return None
    while d.weekday() >= 5:
        d -= timedelta(days=1)
    return d.isoformat()


def parse_ngx_doclib(rows: object) -> dict[str, dict]:
    """{symbol: {price, prev, volume, value, trades, date, sector}} from NGX's daily equities list."""
    out: dict[str, dict] = {}
    for r in rows if isinstance(rows, list) else []:
        if not isinstance(r, dict):
            continue
        sym, close = (r.get("Symbol") or "").strip().upper(), r.get("ClosePrice")
        day, prev = (r.get("TradeDate") or "")[:10] or None, r.get("PrevClosingPrice")
        if sym and (not isinstance(close, (int, float)) or close <= 0) and isinstance(prev, (int, float)) and prev > 0:
            # NGX leaves the close blank for many shares (often until well after the session); the previous close
            # is then the latest official price, dated the trading day before (weekends skipped).
            close, prev, day = prev, None, _previous_weekday(day)
        if not sym or not isinstance(close, (int, float)) or close <= 0:
            continue
        out[sym] = {"price": float(close), "prev": prev, "volume": r.get("Volume"),
                    "value": r.get("Value"), "trades": r.get("Trades"), "date": day,
                    "sector": (r.get("Sector") or "").strip().title() or None}
    return out


_MS_DATE = re.compile(r"Market Pricelist\s*(?:&amp;#8212;|&#8212;|—|-)\s*(\d{1,2} [A-Z][a-z]{2} \d{4})")
_MS_OPTION = re.compile(r"<option value=([^>\s]+)>([^<]+)</option>")
_MS_PART = re.compile(r"<th class=head colspan=\d+><h2>([^<]+)</h2>|"
                      r'<td class=nm><a href="/m/stock=[^"]*">([A-Z][A-Z0-9&.\-]{0,11})</a>(?:<br>)?\s*'
                      r'<td class=n>([\d,]+(?:\.\d+)?)<td class="n x(-?\d)">(?:&#9650;|&#9660;|&nbsp;)?\s*([\d.]+%|-)'
                      r"<td class=n>([\d.,]+[KMB]?|-)")


def parse_mystocks(page: str) -> list[dict]:
    """Every Nairobi share on the myStocks price list: symbol, name, sector, price, 1-day change, volume, date."""
    m = _MS_DATE.search(page)
    day = datetime.strptime(m.group(1), "%d %b %Y").date().isoformat() if m else None
    names = {html_mod.unescape(s): html_mod.unescape(n).strip() for s, n in _MS_OPTION.findall(page)}
    out, sector = [], None
    for head, sym, price, sign, chg, vol in _MS_PART.findall(page):
        if head:
            sector = html_mod.unescape(head).strip()
            continue
        p = _num(price)
        if not p or sym.startswith("^"):
            continue
        c = _pct(chg) if chg != "-" else 0.0
        out.append({"symbol": sym, "name": names.get(sym, sym), "sector": sector, "price": p,
                    "chg_1d": (-c if sign == "-1" and c else c), "volume": _volume(vol) if vol != "-" else 0.0,
                    "date": day})
    return out


_MS_SHARES = re.compile(r"Shares\s+Issued:\s*(?:<[^>]+>\s*)*([\d.,]+)\s*([KMB])?", re.I)


def parse_mystocks_shares(page: str) -> Optional[float]:
    """Shares issued from a myStocks stock page ("Shares Issued: 40.07B")."""
    m = _MS_SHARES.search(page or "")
    v = _num(m.group(1)) if m else None
    return v * {"K": 1e3, "M": 1e6, "B": 1e9}.get((m.group(2) or "").upper(), 1) if v else None


def _nse_shares(quotes: list[dict], client: httpx.Client, previous: Optional[list[dict]] = None) -> list[dict]:
    """Nairobi caps from shares issued: carried from the previous snapshot, fetched from each stock's page when
    missing (share counts change rarely, so most runs fetch none)."""
    before = {q["symbol"]: q.get("shares") for q in previous or [] if q.get("shares")}
    missing = [q for q in quotes if q["symbol"] not in before]

    def one(q: dict) -> tuple[str, Optional[float]]:
        r = _get(client, f"https://live.mystocks.co.ke/m/stock={q['symbol']}")
        return q["symbol"], parse_mystocks_shares(r.text) if r is not None else None
    from concurrent.futures import ThreadPoolExecutor
    with ThreadPoolExecutor(max_workers=4) as pool:
        before.update({s: v for s, v in pool.map(one, missing) if v})
    for q in quotes:
        shares = before.get(q["symbol"])
        if shares:
            q.update(shares=shares, mcap=round(shares * q["price"], 2))
    return quotes


def parse_spark(payload: object) -> dict[str, dict]:
    """{symbol: {price, chg_1d, volume, ytd, date, currency}} from Yahoo's batch chart (range=ytd)."""
    out: dict[str, dict] = {}
    results = ((payload or {}).get("spark") or {}).get("result") or [] if isinstance(payload, dict) else []
    for item in results:
        resp = (item.get("response") or [None])[0] or {}
        meta = resp.get("meta") or {}
        price = meta.get("regularMarketPrice")
        if not isinstance(price, (int, float)) or price <= 0:
            continue
        closes = [c for c in ((resp.get("indicators") or {}).get("quote") or [{}])[0].get("close") or [] if c]
        scale = 0.01 if meta.get("currency") == "ZAc" else 1.0          # JSE quotes are in cents
        t = meta.get("regularMarketTime")
        chg = meta.get("regularMarketChangePercent")
        out[item.get("symbol") or meta.get("symbol")] = {
            "price": round(price * scale, 4), "chg_1d": None if chg is None else round(chg / 100, 6),
            "volume": meta.get("regularMarketVolume"),
            "ytd": round(price / closes[0] - 1, 6) if closes else None,
            "date": datetime.fromtimestamp(t, tz=timezone.utc).date().isoformat() if t else None,
            "name": meta.get("longName") or meta.get("shortName")}
    return out


# ── Fetching ──────────────────────────────────────────────────────────────────

# The sources that did not answer since the last clear, as "host/path: reason", so a caller that gets None can say why
# (a refusal is a different problem from a timeout). Sources are fetched one after another.
LAST_MISS: list[str] = []


def _get(client: httpx.Client, url: str, **kw) -> Optional[httpx.Response]:
    host = str(httpx.URL(url).host)
    try:
        r = client.get(url, **kw)
    except httpx.HTTPError as e:
        log.warning("market source unavailable %s: %s", url, e)
        LAST_MISS.append(f"{host}: {type(e).__name__}")
        return None
    if r.status_code != 200:
        log.warning("market source %s answered HTTP %s", url, r.status_code)
        LAST_MISS.append(f"{host}{httpx.URL(url).path}: HTTP {r.status_code}")
        return None
    from src.engines import document_forensics
    document_forensics.observe(r.content, url)       # a PDF or an image is checked and recorded; anything else is ignored
    return r


def fetch_exchange(ex: Exchange, client: httpx.Client, today: Optional[date] = None,
                   previous: Optional[list[dict]] = None) -> tuple[list[dict], list[dict]]:
    """(quotes, indices) for one exchange from its primary source, falling back to the exchange's next credible
    source (src/engines/price_sources.py) when the primary returns nothing."""
    try:
        quotes, indices = _fetch_primary(ex, client, today, previous)
    except Exception as e:                              # a broken primary still gets its fallback
        log.warning("primary source failed for %s: %r", ex.key, e)
        quotes, indices = [], []
    if not quotes and ex.source != "index_only":
        from src.engines import price_sources
        quotes, _source, notes = price_sources.fallback(ex.key, previous, client, today)
        if notes:
            log.warning("market snapshot fallback for %s: %s", ex.key, "; ".join(notes))
    return quotes, indices


def _fetch_primary(ex: Exchange, client: httpx.Client, today: Optional[date] = None,
                   previous: Optional[list[dict]] = None) -> tuple[list[dict], list[dict]]:
    """(quotes, indices) from an exchange's primary source; the index table rides along on african-markets pages."""
    if ex.source == "index_only":
        return [], []
    if ex.source == "use":
        return _use_quotes(client, today or date.today()), []
    if ex.source == "esx":
        r = _get(client, ESX_LISTED)
        return (parse_esx(r.text) if r is not None else []), []
    own = {"vfex": _vfex_quotes, "bvmac": _bvmac_quotes, "bodiva": _bodiva_quotes, "sgbv": _sgbv_quotes,
           "ese": _ese_quotes, "merj": _merj_quotes}.get(ex.source)
    if own:
        quotes = own(client, today or date.today())
        if ex.source == "bodiva":                       # the summary lists only what traded; keep the rest
            seen = {q["symbol"] for q in quotes}
            quotes += [q for q in previous or [] if q["symbol"] not in seen]
        return quotes, []
    page = ""
    for wait in (0, 4):                                 # the listing site throttles a run; one short retry, as a
        # throttled run rarely recovers within seconds and every wait is billed function time
        if wait:
            time.sleep(wait)
        r = _get(client, AM_BASE.format(slug=ex.slug))
        page = r.text if r is not None else ""
        if "tabtable-rs_01k0jris" in page:
            break
    indices = parse_indices(page, today)
    if ex.source == "listing":
        quotes = parse_listing(page, ex, today)
        if not quotes:
            return [], indices                          # fetch_exchange tries the next credible source
        if ex.key == "ngx":
            quotes = _overlay_ngx(quotes, client)
        if ex.key == "egx":
            quotes = _overlay_yahoo_multiples(quotes, "CAI", ".CA")
        if ex.key == "bvmt":
            quotes = _overlay_ilboursa(quotes, client, today or date.today())
        if ex.key == "nsx":
            quotes = _add_nsx_listings(quotes, client)
        return quotes, indices
    if ex.source == "mystocks":
        r = _get(client, NSE_PRICE_LIST)
        quotes = parse_mystocks(r.text) if r is not None else []
        return _nse_shares(quotes, client, previous), indices
    return _jse_quotes(page, client, previous), indices


def _spark_all(client: httpx.Client, symbols: list[str]) -> dict[str, dict]:
    """Yahoo batch quotes with the year's closes, 20 symbols a call (its limit), four calls at a time."""
    def batch(chunk: list[str]) -> dict[str, dict]:
        r = _get(client, YAHOO_SPARK, headers=_YAHOO_HEADERS,
                 params={"symbols": ",".join(chunk), "range": "ytd", "interval": "1d"})
        try:
            return parse_spark(r.json()) if r is not None else {}
        except ValueError:
            return {}
    from concurrent.futures import ThreadPoolExecutor
    priced: dict[str, dict] = {}
    with ThreadPoolExecutor(max_workers=4) as pool:
        for part in pool.map(batch, [symbols[i:i + 20] for i in range(0, len(symbols), 20)]):
            priced.update(part)
    return priced


def yahoo_screen(exchange: str, attempts: int = 3) -> dict[str, dict]:
    """Every equity Yahoo lists on an exchange ("JNB", "CAI"), with shares outstanding, earnings, book value and
    dividends. Yahoo's screener needs a session cookie and crumb; it is rate limited, so an empty result is
    expected now and then and callers fall back."""
    from src.engines import yahoo
    for attempt in range(attempts):
        out: dict[str, dict] = {}
        try:
            offset = 0
            while True:
                r = yahoo.screen(exchange, offset=offset, size=250)
                rows = r.get("quotes") or []
                out.update({q["symbol"]: q for q in rows if q.get("symbol")})
                offset += len(rows)
                if len(rows) < 250 or offset >= (r.get("total") or 0):
                    return out
        except Exception as e:
            log.info("Yahoo screener %s attempt %s failed: %r", exchange, attempt + 1, e)
            time.sleep(4 * (attempt + 1))
    return {}


def parse_screen_row(row: dict) -> dict:
    """Price, shares, cap and multiples from a Yahoo screener row. JSE prices are in cents while earnings and book
    value are in rand, so multiples are recomputed in one unit and kept only within sane bounds."""
    scale = 0.01 if row.get("currency") in ("ZAc", "ZAC") else 1.0
    major = "ZAR" if scale != 1.0 else row.get("currency")
    price = row.get("regularMarketPrice")
    price = round(price * scale, 4) if isinstance(price, (int, float)) and price > 0 else None
    shares = row.get("sharesOutstanding") if isinstance(row.get("sharesOutstanding"), (int, float)) else None
    same_unit = (row.get("financialCurrency") or major) == major
    eps, book = row.get("epsTrailingTwelveMonths"), row.get("bookValue")
    pe = round(price / eps, 2) if price and same_unit and isinstance(eps, (int, float)) and eps > 0 else None
    pb = round(price / book, 2) if price and same_unit and isinstance(book, (int, float)) and book > 0 else None
    dy = row.get("dividendYield")
    t = row.get("regularMarketTime")
    chg = row.get("regularMarketChangePercent")
    return {
        "name": row.get("longName") or row.get("shortName"), "price": price,
        "chg_1d": round(chg / 100, 6) if isinstance(chg, (int, float)) else None,
        "volume": row.get("regularMarketVolume"),
        "date": datetime.fromtimestamp(t, tz=timezone.utc).date().isoformat() if isinstance(t, (int, float)) and t > 0 else None,
        "shares": shares, "mcap": round(price * shares, 2) if price and shares else None,
        "pe": pe if pe and pe < 200 else None, "pb": pb if pb and pb < 50 else None,
        "dividend_yield": round(dy / 100, 4) if isinstance(dy, (int, float)) and 0 < dy < 30 else None,
    }


def _jse_quotes(page: str, client: httpx.Client, previous: Optional[list[dict]] = None) -> list[dict]:
    """Every JSE equity: Yahoo's screener for the full list with shares and multiples, its batch chart for
    year-to-date. When the screener is rate limited, the previous snapshot's list (with its shares and
    multiples), else the listing page's names."""
    names = {x["symbol"]: x for x in parse_listing_names(page)}
    screened = {k[:-3]: v for k, v in yahoo_screen("JNB").items() if k.endswith(".JO")}
    before = {q["symbol"]: q for q in previous or []}
    symbols = list(screened or before or names)
    priced = _spark_all(client, [f"{s}.JO" for s in symbols])
    quotes = []
    for sym in symbols:
        row = parse_screen_row(screened[sym]) if sym in screened else {}
        spark = priced.get(f"{sym}.JO") or {}
        price = spark.get("price") or row.get("price")
        if not price:
            continue
        q = {"symbol": sym, "name": (names.get(sym) or {}).get("name") or row.get("name") or spark.get("name") or sym,
             "sector": (names.get(sym) or {}).get("sector"), "price": price,
             "chg_1d": spark.get("chg_1d") if spark.get("chg_1d") is not None else row.get("chg_1d"),
             "ytd": spark.get("ytd"), "volume": spark.get("volume") or row.get("volume"),
             "date": spark.get("date") or row.get("date")}
        if not row and sym in before:                   # carried from the last screen, repriced
            old = before[sym]
            q["name"] = (names.get(sym) or {}).get("name") or old.get("name") or q["name"]
            q["sector"] = q["sector"] or old.get("sector")
            row = {"shares": old.get("shares")}
            if old.get("price"):
                ratio = price / old["price"]
                row.update({k: round(old[k] * ratio, 2) for k in ("pe", "pb") if old.get(k)})
                if old.get("dividend_yield"):
                    row["dividend_yield"] = round(old["dividend_yield"] / ratio, 4)
        if row.get("shares"):
            q.update(shares=row["shares"], mcap=round(row["shares"] * price, 2))
        q.update({k: row[k] for k in ("pe", "pb", "dividend_yield") if row.get(k) is not None})
        quotes.append(q)
    return quotes


def _overlay_yahoo_multiples(quotes: list[dict], exchange: str, suffix: str) -> list[dict]:
    """Shares outstanding and multiples from Yahoo's screener for an exchange priced from another source."""
    screened = {k[:-len(suffix)]: parse_screen_row(v) for k, v in yahoo_screen(exchange).items() if k.endswith(suffix)}
    for q in quotes:
        row = screened.get(q["symbol"])
        if not row:
            continue
        if not q.get("shares") and row.get("shares"):
            q.update(shares=row["shares"], mcap=round(row["shares"] * q["price"], 2))
        q.update({k: row[k] for k in ("pe", "pb", "dividend_yield") if row.get(k) is not None})
    return quotes


def parse_use(prices: object, equities_page: str, today: date) -> list[dict]:
    """Uganda: the exchange's delayed-data feed (price, cap, volume) with names from its equities list.
    Government bonds in the feed are left out. The feed carries no trade date: a weekday capture is dated today."""
    names = {}
    for row in re.findall(r"<tr.*?</tr>", equities_page or "", re.S):
        cells = [_text(c) for c in re.findall(r"<t[hd][^>]*>(.*?)</t[hd]>", row, re.S)]
        if len(cells) >= 3 and cells[0] and cells[0] != "Counter":
            names[cells[0].upper()] = cells[2]
    day = today if today.weekday() < 5 else today - timedelta(days=today.weekday() - 4)
    out = []
    for r in prices if isinstance(prices, list) else []:
        sym = str(r.get("stock") or "").strip()
        price = r.get("price")
        if r.get("type") != "EQUITY" or not sym or sym.upper().startswith("FXD") or not isinstance(price, (int, float)) or price <= 0:
            continue
        q = {"symbol": sym.upper(), "name": names.get(sym.upper()) or sym.title(), "sector": None, "price": float(price),
             "chg_1d": None, "volume": r.get("volume"), "date": day.isoformat()}
        cap = r.get("market_cap")
        if isinstance(cap, (int, float)) and cap > 0:
            q.update(mcap=float(cap), shares=round(cap / price))
        out.append(q)
    return out


def _use_quotes(client: httpx.Client, today: date) -> list[dict]:
    r = _get(client, USE_PRICES)
    e = _get(client, USE_EQUITIES)
    try:
        return parse_use(r.json() if r is not None else [], e.text if e is not None else "", today)
    except ValueError:
        return []


def _capture_day(today: date) -> str:
    """The trading day a source without a date describes: today, or Friday at a weekend."""
    return (today if today.weekday() < 5 else today - timedelta(days=today.weekday() - 4)).isoformat()


def _json(client: httpx.Client, url: str, **kw) -> object:
    r = _get(client, url, **kw)
    try:
        return r.json() if r is not None else None
    except ValueError:
        return None


def _title(name: str) -> str:
    small = {"of", "and", "de", "du", "des", "la", "le"}
    return " ".join(w if w.isupper() and len(w) <= 4 or w.lower() in small else w.capitalize()
                    for w in re.sub(r"\s+", " ", name.strip()).split(" "))


def parse_vfex(prices: object, caps: object) -> list[dict]:
    """Victoria Falls (US dollars): the exchange's price sheet with shares and caps from its capitalisation feed."""
    cap_rows = {(r.get("companyName") or "").strip().upper(): r for r in (caps or {}).get("data") or []} \
        if isinstance(caps, dict) else {}
    out = []
    for r in (prices or {}).get("data") or [] if isinstance(prices, dict) else []:
        name, close = (r.get("name") or "").strip(), r.get("closePrice")
        if not name or not isinstance(close, (int, float)) or close <= 0 or re.search(r"(?i)\bfund\b|traded fund", name):
            continue
        cap = cap_rows.get(name.upper()) or {}
        d = r.get("statsDate")
        q = {"symbol": (cap.get("symbol") or name).split(".")[0].upper(), "name": _title(name), "sector": None,
             "price": float(close), "chg_1d": round(r["percentageChange"] / 100, 6) if isinstance(r.get("percentageChange"), (int, float)) else None,
             "volume": r.get("turnover"), "value": r.get("turnoverValue"),
             "date": date(*d).isoformat() if isinstance(d, list) and len(d) == 3 else None}
        if isinstance(cap.get("outstandingShares"), (int, float)) and cap["outstandingShares"] > 0:
            q.update(shares=float(cap["outstandingShares"]), mcap=round(cap["outstandingShares"] * close, 2))
        out.append(q)
    return out


def _vfex_quotes(client: httpx.Client, today: date) -> list[dict]:
    return parse_vfex(_json(client, ZSEH_API.format(kind="price-sheet")),
                      _json(client, ZSEH_API.format(kind="market-capitalisation")))


_FR_MONTHS = {m: i for i, m in enumerate(["janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août",
                                          "septembre", "octobre", "novembre", "décembre"], 1)}


def _french_date(text: str) -> Optional[str]:
    m = re.search(r"(\d{1,2})\s+(janvier|février|fevrier|mars|avril|mai|juin|juillet|août|aout|septembre|octobre|"
                  r"novembre|décembre|decembre)\s+(\d{4})", text or "", re.I)
    if not m:
        return None
    month = m.group(2).lower().replace("fevrier", "février").replace("aout", "août").replace("decembre", "décembre")
    return date(int(m.group(3)), _FR_MONTHS[month], int(m.group(1))).isoformat()


def parse_bvmac(payload: object) -> list[dict]:
    """Central Africa (six CEMAC states, XAF): the exchange's equity board. Each share's country is its ISIN's."""
    if not isinstance(payload, dict):
        return []
    day = _french_date(_text(str(payload.get("datecapitalisation") or "")))
    out = []
    for row in re.findall(r"<tr.*?</tr>", str(payload.get("action") or ""), re.S):
        cells = [_text(c) for c in re.findall(r"<t[hd][^>]*>(.*?)</t[hd]>", row, re.S)]   # the ISIN is a <th>
        if len(cells) < 11 or not re.fullmatch(r"[A-Z]{2}\d{10}", cells[0]):
            continue
        close = _num(cells[6].replace(" ", ""))
        if not close:
            continue
        name = re.sub(r"(?i)^actions?\s+", "", cells[1]).strip()
        out.append({"symbol": re.sub(r"[^A-Z0-9]", "", name.upper())[:10], "name": name, "isin": cells[0],
                    "country": cells[0][:2], "sector": None, "price": close,
                    "chg_1d": _pct(cells[10]) if cells[10] not in ("", "-") else None,
                    "volume": _num(cells[9].replace(" ", "")), "date": day})
    return out


def _bvmac_quotes(client: httpx.Client, today: date) -> list[dict]:
    return parse_bvmac(_json(client, BVMAC_API))


# BODIVA's summary names shares by code; these are the companies they belong to.
_BODIVA_NAMES = {"BAI": "Banco Angolano de Investimentos", "BFA": "Banco de Fomento Angola",
                 "BCGA": "Banco Caixa Geral Angola", "ENSA": "ENSA Seguros de Angola", "SBAO": "Standard Bank de Angola",
                 "UNTL": "Unitel"}


def parse_bodiva(xlsx: bytes) -> list[dict]:
    """Angola: shares (Acções) from BODIVA's market summary workbook, which lists what traded in the session."""
    import io
    import zipfile
    try:
        z = zipfile.ZipFile(io.BytesIO(xlsx))
        strings = [_TAG.sub("", s) for s in re.findall(r"<si>.*?</si>", z.read("xl/sharedStrings.xml").decode(), re.S)]
        sheet = z.read("xl/worksheets/sheet1.xml").decode()
    except (zipfile.BadZipFile, KeyError, UnicodeDecodeError):
        return []
    rows = []
    for row in re.findall(r"<row[^>]*>(.*?)</row>", sheet, re.S):
        cells = []
        for attrs, value in re.findall(r"<c ([^>]*)>(?:<f>.*?</f>)?<v>([^<]*)</v>", row):
            cells.append(strings[int(value)] if 't="s"' in attrs else value)
        rows.append(cells)
    stamp = next((re.search(r"(\d{2})/(\d{2})/(\d{4})", r[0]) for r in rows if r and "Resumo" in r[0]), None)
    day = f"{stamp.group(3)}-{stamp.group(2)}-{stamp.group(1)}" if stamp else None
    out = []
    for r in rows:
        if len(r) >= 7 and r[1] == "Acções":
            # Codes are padded with "A" to eight characters (BAIAAAAA, BCGAAAAA): a known code's prefix wins.
            code = next((k for k in sorted(_BODIVA_NAMES, key=len, reverse=True)
                         if r[0].startswith(k) and set(r[0][len(k):]) <= {"A"}), r[0][:4])
            price = _num(r[2])
            if price:
                out.append({"symbol": code, "name": _BODIVA_NAMES.get(code, code), "sector": None, "price": price,
                            "chg_1d": round(float(r[3]), 6) if _num(r[3]) is not None else None,
                            "volume": _num(r[5]), "value": _num(r[6]), "date": day})
    return out


def _bodiva_quotes(client: httpx.Client, today: date) -> list[dict]:
    r = _get(client, BODIVA_SUMMARY, headers=_BROWSER)
    return parse_bodiva(r.content) if r is not None else []


def parse_sgbv(home: str, companies: str) -> list[dict]:
    """Algeria: the session's prices from the exchange's home page ticker, names and shares from its list of
    listed companies (bonds in the ticker are left out)."""
    listed = {}
    for row in re.findall(r"<tr.*?</tr>", companies or "", re.S):
        cells = [_text(c) for c in re.findall(r"<t[hd][^>]*>(.*?)</t[hd]>", row, re.S)]
        if len(cells) >= 6 and re.fullmatch(r"DZ\d{10}", cells[0]):
            listed[cells[1]] = {"name": _title(cells[2]), "sector": cells[3].title(),
                                "shares": _num(cells[5].replace(" ", "").replace("\xa0", ""))}
    text = _text(home or "")
    day = _french_date(text)
    out = []
    seen = set()
    for code, price, chg in re.findall(r"\b([A-Z]{2,5})\s+([\d.]+,\d{2})\s+(-?[\d.]+,\d{2})\b", text):
        info = listed.get(code)
        if not info or code in seen:
            continue                                    # a bond, an unlisted line, or a later table on the page
        seen.add(code)
        p = _num(price.replace(".", "").replace(",", "."))
        q = {"symbol": code, "name": info["name"], "sector": info["sector"], "price": p,
             "chg_1d": round(float(chg.replace(".", "").replace(",", ".")) / 100, 6), "date": day}
        if info["shares"] and p:
            q.update(shares=info["shares"], mcap=round(info["shares"] * p, 2))
        out.append(q)
    return out


def _sgbv_quotes(client: httpx.Client, today: date) -> list[dict]:
    h, c = _get(client, SGBV_HOME, headers=_BROWSER), _get(client, SGBV_COMPANIES, headers=_BROWSER)
    return parse_sgbv(h.text if h is not None else "", c.text if c is not None else "")


# Names the exchange's own page gives for its codes; codes it does not name stay codes.
_ESE_NAMES = {"FNBE": "First National Bank Eswatini", "NED": "Nedbank Eswatini", "INALA": "Inala Capital",
              "RSC": "RES Corporation", "SWP": "Swaziland Property Investments (Swaprop)", "SBC": "SBC Limited",
              "AGS": "AGSPAC"}


def parse_ese(page: str, today: date) -> list[dict]:
    """Eswatini: the latest price of every listed share, from the exchange's home page (in emalangeni)."""
    text = _text(page or "")
    block = text.split("LATEST PRICES", 1)[-1].split("LATEST NEWS", 1)[0] if "LATEST PRICES" in text else ""
    return [{"symbol": code, "name": _ESE_NAMES.get(code, code), "sector": None, "price": float(price),
             "chg_1d": None, "date": _capture_day(today)}
            for code, price in re.findall(r"\b([A-Z]{2,6})\s*:\s*E\s?([\d.]+)\s*/share", block)]


def _ese_quotes(client: httpx.Client, today: date) -> list[dict]:
    r = _get(client, ESE_HOME, headers=_BROWSER)
    return parse_ese(r.content.decode("utf-8", errors="ignore") if r is not None else "", today)


def parse_merj(prices: object, issuers: object) -> list[dict]:
    """Seychelles: MERJ's own listings (US-share tokens and bonds left out), with issuer names and sectors."""
    by_ticker = {(i.get("ticker") or "").upper(): i for i in (issuers or {}).get("data") or []} if isinstance(issuers, dict) else {}
    out = []
    for p in (prices or {}).get("data") or [] if isinstance(prices, dict) else []:
        ticker = (p.get("ticker") or "").upper()
        issuer = by_ticker.get(ticker) or {}
        name = issuer.get("company_name") or issuer.get("name") or ticker
        price = p.get("current_price")
        if (not ticker or "." in ticker or not isinstance(price, (int, float)) or price <= 0
                or re.search(r"(?i)\bbond|\bnote|\betf\b|fund\b", name)):
            continue
        chg = p.get("change_percent")
        out.append({"symbol": ticker, "name": name, "sector": issuer.get("sector") or issuer.get("industry"),
                    "price": float(price), "chg_1d": round(chg / 100, 6) if isinstance(chg, (int, float)) else None,
                    "volume": p.get("volume"), "date": str(p.get("last_close") or p.get("timestamp") or "")[:10] or None})
    return out


def _merj_quotes(client: httpx.Client, today: date) -> list[dict]:
    return parse_merj(_json(client, MERJ_PRICES), _json(client, MERJ_ISSUERS))


def parse_ilboursa(page: str, today: date) -> dict[str, dict]:
    """Tunis: today's board (last price, change, volume) by code, from ilboursa; the page carries no date."""
    out = {}
    for row in re.findall(r"<tr.*?</tr>", page or "", re.S):
        code = re.search(r'href="cotation_([A-Z0-9]+)"', row)
        cells = [_text(c).replace("\xa0", "").replace(" ", "") for c in re.findall(r"<td[^>]*>(.*?)</td>", row, re.S)]
        if code and len(cells) >= 8 and _num(cells[6]):
            out[code.group(1)] = {"price": _num(cells[6]), "chg_1d": _pct(cells[7]), "volume": _num(cells[4]),
                                  "value": _num(cells[5]), "date": _capture_day(today)}
    return out


def _overlay_ilboursa(quotes: list[dict], client: httpx.Client, today: date) -> list[dict]:
    """african-markets' Tunis table lags by days; ilboursa's board is today's."""
    r = _get(client, ILBOURSA_TUNIS, headers=_BROWSER)
    board = parse_ilboursa(r.text if r is not None else "", today)
    for q in quotes:
        b = board.get(q["symbol"])
        if b:
            q.update(b)
    return quotes


def _add_nsx_listings(quotes: list[dict], client: httpx.Client) -> list[dict]:
    """Every company the Namibian exchange lists (its site has no prices), beside the priced table."""
    r = _get(client, NSX_COMPANIES, headers=_BROWSER)
    have = {q["symbol"] for q in quotes} | {_strict_key(q["name"]) for q in quotes}
    for row in re.findall(r"<tr.*?</tr>", (r.text if r is not None else "").split("ETF", 1)[0], re.S):
        cells = [_text(c) for c in re.findall(r"<td[^>]*>(.*?)</td>", row, re.S)]
        if len(cells) >= 2 and re.fullmatch(r"[A-Z0-9]{2,8}", cells[1] or "") and cells[1] not in have \
                and _strict_key(cells[0]) not in have:
            quotes.append({"symbol": cells[1], "name": re.sub(r"\s*[“\"].*?[”\"]", "", cells[0]).strip(),
                           "sector": None, "price": None, "chg_1d": None, "date": None})
    return quotes


def _price_from_dual_listing(quotes: dict[str, list[dict]], local: str, primary: str) -> None:
    """A Namibian share also listed in Johannesburg trades at the same price (the Namibian dollar is pegged to the
    rand one for one); its JSE close stands in when the local quote is stale or missing."""
    jse = {_strict_key(q["name"]): q for q in quotes.get(primary) or [] if q.get("price")}
    for q in quotes.get(local) or []:
        twin = jse.get(_strict_key(q["name"]))
        if twin and twin.get("date") and (not q.get("date") or twin["date"] > q["date"]):
            q.update(price=twin["price"], chg_1d=twin.get("chg_1d"), date=twin["date"], priced_from=primary)
            q.pop("mcap", None)
            if q.get("shares"):
                q["mcap"] = round(q["shares"] * twin["price"], 2)


def parse_esx(page: str) -> list[dict]:
    """Ethiopia: the listed companies (the exchange publishes no daily price list). Listed without a price."""
    out = []
    for row in re.findall(r"<tr.*?</tr>", page or "", re.S):
        cells = [_text(c) for c in re.findall(r"<t[hd][^>]*>(.*?)</t[hd]>", row, re.S)]
        if len(cells) >= 3 and cells[0] != "Name" and re.fullmatch(r"[A-Z]{2,8}", cells[1] or ""):
            out.append({"symbol": cells[1], "name": cells[0], "sector": cells[2].replace("Servicess", "Services"),
                        "price": None, "chg_1d": None, "date": None, "listed": cells[3] if len(cells) > 3 else None})
    return out


def _overlay_ngx(quotes: list[dict], client: httpx.Client) -> list[dict]:
    """NGX's own list is the official close and carries volume and value."""
    r = _get(client, NGX_PRICE_LIST)
    try:
        official = parse_ngx_doclib(r.json()) if r is not None else {}
    except ValueError:
        official = {}
    for q in quotes:
        o = official.get(q["symbol"])
        if not o:
            continue
        if o["date"] and (not q.get("date") or o["date"] >= q["date"]):
            if q.get("shares"):
                q["mcap"] = round(q["shares"] * o["price"], 2)
            q["price"], q["date"] = o["price"], o["date"]
            prev = o.get("prev")
            if isinstance(prev, (int, float)) and prev > 0:
                q["chg_1d"] = round(o["price"] / prev - 1, 6)
        q.update({k: o[k] for k in ("volume", "value", "trades") if o.get(k) is not None})
    return quotes


def fetch_fx(client: httpx.Client, today: Optional[date] = None) -> dict:
    """Dollar rates now and on 1 January: {as_of, rates: {NGN: 1353.4}, jan1: {...}, jan1_date}."""
    today = today or date.today()
    out: dict = {"rates": {}, "jan1": {}, "as_of": None, "jan1_date": f"{today.year}-01-01"}
    r = _get(client, FX_LATEST)
    if r is not None:
        try:
            d = r.json()
            out["rates"] = {k: v for k, v in (d.get("rates") or {}).items() if k in _CURRENCIES}
            out["as_of"] = d.get("time_last_update_utc")
        except ValueError:
            pass
    r = _get(client, FX_ON_DATE.format(day=out["jan1_date"]))
    if r is not None:
        try:
            out["jan1"] = {k.upper(): v for k, v in (r.json().get("usd") or {}).items() if k.upper() in _CURRENCIES}
        except ValueError:
            pass
    return out


_CURRENCIES = {e.currency for e in EXCHANGES.values()} | {"USD", "EUR", "GBP", "CNY"}


# Benchmark indices Yahoo Finance carries, used when the listing site's index table is missing or older.
YAHOO_INDICES = {"jse": ("^J203.JO", "JSE ASI"), "egx": ("^CASE30", "EGX 30")}


def yahoo_indices(today: Optional[date] = None) -> list[dict]:
    """Latest close and one-day change of each index in YAHOO_INDICES; an index Yahoo has no recent bar for is
    left out."""
    from src.engines import yahoo
    today = today or date.today()
    out = []
    for ex, (symbol, name) in YAHOO_INDICES.items():
        try:
            bars = yahoo.history(symbol, range_="10d")
        except Exception as e:                          # noqa: BLE001
            log.info("Yahoo index %s unavailable: %r", symbol, e)
            continue
        if not bars or (today - bars[-1]["date"]).days > 7:
            continue
        last = bars[-1]
        prev = bars[-2] if len(bars) > 1 and (last["date"] - bars[-2]["date"]).days <= 5 else None
        out.append({"exchange": ex, "name": name, "level": round(last["close"], 2),
                    # a sparse series (EGX 30) gives a level but no reliable day change; "Today" then falls back
                    "chg_1d": round(last["close"] / prev["close"] - 1, 6) if prev and prev["close"] else None,
                    "date": last["date"].isoformat(), "source": "Yahoo Finance"})
    return out


# Cap-weighted all-share indices carried forward from their last official close by the combined value of their own
# shares, while their published levels are unavailable. Kept to the exchanges where this reproduced the official
# daily move to within 0.3 percentage points (28 October 2026: NGX ASI -0.455% against -0.44%); BRVM, Zimbabwe and
# Mauritius were further off and keep their last official level, shown with its date. Rwanda's daily moves are
# mostly zero (ten shares, price limits), so only the six-week drift since 28 October could be checked: nine
# constituents carried the 267.53 level to 269.94 against a published 269.49, within 0.2%. It is shown as an
# estimate, with its base date, until RSE's own level can be read.
ESTIMATED_INDICES = {"ngx", "nse", "gse", "bvc", "luse", "mse", "dse", "rse"}
_NOT_A_CONSTITUENT = re.compile(r"(?i)preference|\bpref\b|\bnotes?\b|\bbonds?\b|\betf\b|us dollar line")


def cap_ratio(previous_rows: list[dict], current_rows: list[dict], min_constituents: int = 5) -> Optional[float]:
    """Today's combined value of an exchange's shares over its value at the previous prices, today's share counts
    held fixed: how a cap-weighted index moved between the two. None when too few shares are priced on both."""
    before = {r.get("symbol"): r.get("price") for r in previous_rows if r.get("symbol") and r.get("price")}
    now = was = 0.0
    n = 0
    for r in current_rows:
        price, old = r.get("price"), before.get(r.get("symbol"))
        if not price or not old or _NOT_A_CONSTITUENT.search(r.get("name") or ""):
            continue
        shares = r.get("shares") or ((r.get("mcap") or 0) / price if price else 0)
        if not shares or shares <= 0:
            continue
        now += shares * price
        was += shares * old
        n += 1
    return now / was if was > 0 and n >= min_constituents else None


def chain_indices(snapshot: dict, previous_indices: list[dict], previous_quotes: dict[str, list[dict]]) -> None:
    """Fill in today's level of each ESTIMATED_INDICES index the sources did not publish, from the previous stored
    level and the prices it was set at; carry the previous level of any other index unchanged (it keeps its date,
    so it shows as out of date rather than disappearing)."""
    indices = {i["exchange"]: i for i in snapshot.get("indices") or []}
    for prev in previous_indices or []:
        ex = prev.get("exchange")
        if not ex or (indices.get(ex) and (indices[ex].get("date") or "") >= (prev.get("date") or "")):
            continue
        current = (snapshot.get("quotes") or {}).get(ex) or []
        latest, before = _latest_date(current), previous_quotes.get(ex) or []
        estimate = None
        if ex in ESTIMATED_INDICES and prev.get("level") and latest and prev.get("date") and latest > prev["date"] \
                and _latest_date(before) == prev["date"]:   # the previous level was set at these previous prices
            ratio = cap_ratio(before, current)
            if ratio is not None:
                one_session = _days_between(prev["date"], latest) <= 4
                estimate = {"exchange": ex, "name": prev.get("name"), "level": round(prev["level"] * ratio, 2),
                            "chg_1d": round(ratio - 1, 6) if one_session else None, "date": latest, "estimated": True,
                            "base_date": prev.get("base_date") or prev["date"],
                            "source": "Estimated from constituent prices"}
        indices[ex] = estimate or prev
    snapshot["indices"] = sorted(indices.values(), key=lambda i: i["exchange"])


MIN_ACTIVE_FOR_CARRY_CHECK = 8      # rows that moved or traded, in both snapshots, before a repeat is read as evidence
CARRY_SHARE = 0.9                   # the share of those rows that must repeat exactly


def _quote_signature(q: dict) -> tuple:
    return (q.get("price"), q.get("chg_1d"), q.get("volume"))


def hold_dates_when_unchanged(quotes: dict[str, list[dict]], previous_quotes: Optional[dict[str, list[dict]]]) -> list[str]:
    """An exchange whose quotes repeat the last snapshot exactly keeps that snapshot's dates, not the new day's.

    A listing source can re-stamp yesterday's table with today's date, which makes a closed exchange look current
    (the Ghana Stock Exchange's table dated 28 December was the 25 December table, share for share, on two Ghanaian
    holidays). Only rows that moved or traded count, so a quiet day of unchanged prices is not mistaken for a repeat,
    and an exchange with too few such rows is never held. Returns the exchanges whose dates were held."""
    held = []
    for key, rows in quotes.items():
        before = {q.get("symbol"): q for q in (previous_quotes or {}).get(key) or [] if q.get("symbol")}
        active = [(q, before[q["symbol"]]) for q in rows
                  if q.get("symbol") in before and ((q.get("chg_1d") or 0) != 0 or (q.get("volume") or 0) > 0)]
        if len(active) < MIN_ACTIVE_FOR_CARRY_CHECK:
            continue
        same = sum(1 for now, then in active if _quote_signature(now) == _quote_signature(then))
        if same / len(active) < CARRY_SHARE:
            continue
        for q in rows:
            then = before.get(q.get("symbol"))
            if then and then.get("date") and q.get("date") and q["date"] > then["date"]:
                q["date"] = then["date"]
                q["date_held"] = True
        held.append(key)
    return held


def build_snapshot(client: Optional[httpx.Client] = None, today: Optional[date] = None,
                   exchanges: Optional[Iterable[str]] = None, previous: Optional[dict] = None) -> dict:
    """Fetch every exchange, the index table and FX. {"quotes": {exchange: [...]}, "indices": [...], "fx": {...},
    "errors": [exchange...]}."""
    today = today or date.today()
    own = client is None
    c = client or _client()
    try:
        quotes: dict[str, list[dict]] = {}
        indices: dict[str, dict] = {}
        errors = []
        def one(key: str) -> tuple[str, list[dict], list[dict]]:
            try:
                return (key, *fetch_exchange(EXCHANGES[key], c, today, ((previous or {}).get("quotes") or {}).get(key)))
            except Exception as e:                      # one exchange's failure never sinks the snapshot
                log.warning("market snapshot failed for %s: %r", key, e)
                return key, [], []
        # Three at a time: Johannesburg's batched quotes take longest, and the listing site throttles bursts.
        from concurrent.futures import ThreadPoolExecutor
        with ThreadPoolExecutor(max_workers=3) as pool:
            results = list(pool.map(one, list(exchanges or EXCHANGES)))
        for key, qs, idx in results:
            for i in idx:
                indices.setdefault(i["exchange"], i)
            if qs:
                quotes[key] = qs
            elif EXCHANGES[key].source != "index_only":
                errors.append(key)
        _price_from_dual_listing(quotes, "nsx", "jse")
        held = hold_dates_when_unchanged(quotes, (previous or {}).get("quotes"))
        if held:
            log.warning("market snapshot: %s repeated the previous snapshot, so its dates were held", ", ".join(held))
        for i in yahoo_indices(today):
            have = indices.get(i["exchange"])
            if not have or not have.get("date") or have["date"] < i["date"]:
                indices[i["exchange"]] = i
        # The exchanges' own index levels, since the listing site's index table stopped on 28 October; a level as
        # recent as the one held is preferred, coming from the exchange itself.
        from src.engines.index_sources import official_indices
        for i in official_indices(c, today, (previous or {}).get("indices")):
            have = indices.get(i["exchange"])
            if not have or not have.get("date") or have["date"] <= i["date"]:
                indices[i["exchange"]] = i
        # Which exchanges were priced from a second source this run (the rest came from their primary source).
        sources = {k: sorted({q["source"] for q in qs if q.get("source")}) for k, qs in quotes.items()
                   if any(q.get("source") for q in qs)}
        fx = fetch_fx(c, today)
    finally:
        if own:
            c.close()
    return {"quotes": quotes, "indices": sorted(indices.values(), key=lambda i: i["exchange"]), "fx": fx,
            "errors": errors, "fallback_sources": sources, "dates_held": held}


def snapshot_rows(snapshot: dict, captured_at: Optional[datetime] = None) -> list[dict]:
    """Rows for the upsert_market_snapshots RPC: one per exchange's quotes, one for indices, one for FX."""
    captured_at = captured_at or datetime.now(timezone.utc)
    day = captured_at.date().isoformat()
    rows = [{"snapshot_date": day, "kind": "quotes", "scope": ex, "captured_at": captured_at.isoformat(),
             "payload": {"as_of": _latest_date(qs), "rows": qs}} for ex, qs in snapshot["quotes"].items()]
    if snapshot["indices"]:
        rows.append({"snapshot_date": day, "kind": "indices", "scope": "all", "captured_at": captured_at.isoformat(),
                     "payload": {"rows": snapshot["indices"]}})
    if snapshot["fx"].get("rates"):
        rows.append({"snapshot_date": day, "kind": "fx", "scope": "usd", "captured_at": captured_at.isoformat(),
                     "payload": snapshot["fx"]})
    return rows


def from_rows(quote_rows: list[dict], index_rows: list[dict], fx_rows: list[dict]) -> dict:
    """A snapshot from the list_market_snapshots RPC's output (latest row per scope)."""
    quotes = {r["scope"]: (r.get("payload") or {}).get("rows") or [] for r in quote_rows if r.get("scope") in EXCHANGES}
    indices = ((index_rows[0].get("payload") or {}).get("rows") or []) if index_rows else []
    fx = (fx_rows[0].get("payload") or {}) if fx_rows else {}
    captured = max((r.get("captured_at") or "" for r in quote_rows), default=None)
    return {"quotes": quotes, "indices": indices, "fx": fx, "captured_at": captured}


def save_local(snapshot: dict) -> None:
    save_json(SNAPSHOT_PATH, {**snapshot, "captured_at": datetime.now(timezone.utc).isoformat()})


def save_local_intraday(intraday: dict) -> None:
    """Store intraday quotes beside the local daily snapshot, leaving its capture time as it was."""
    snap = load_json(SNAPSHOT_PATH, dict) or {}
    save_json(SNAPSHOT_PATH, {**snap, "intraday": intraday})


def load_local() -> dict:
    return load_json(SNAPSHOT_PATH, dict) or {"quotes": {}, "indices": [], "fx": {}}


def _latest_date(quotes: list[dict]) -> Optional[str]:
    return max((q["date"] for q in quotes if q.get("date")), default=None)


# ── Derived views ─────────────────────────────────────────────────────────────

def _usd(amount: Optional[float], currency: str, rates: dict) -> Optional[float]:
    rate = rates.get(currency)
    return round(amount / rate, 2) if amount and rate else None


def enrich(snapshot: dict, today: Optional[date] = None) -> list[dict]:
    """Every quote with exchange, country, currency, staleness, dollar market cap and dollar year-to-date."""
    today = today or date.today()
    fx = snapshot.get("fx") or {}
    rates, jan1 = fx.get("rates") or {}, fx.get("jan1") or {}
    out = []
    for key, quotes in (snapshot.get("quotes") or {}).items():
        ex = EXCHANGES.get(key)
        if not ex:
            continue
        for q in quotes:
            age = None
            if q.get("date"):
                try:
                    age = (today - date.fromisoformat(q["date"])).days
                except ValueError:
                    pass
            ytd_usd = None
            if q.get("ytd") is not None and rates.get(ex.currency) and jan1.get(ex.currency):
                ytd_usd = round((1 + q["ytd"]) * jan1[ex.currency] / rates[ex.currency] - 1, 6)
            row = {**q, "exchange": ex.key, "exchange_name": ex.name, "country": q.get("country") or ex.country,
                   "currency": ex.currency, "age_days": age, "stale": age is None or age > STALE_DAYS,
                   "mcap_usd": _usd(q.get("mcap"), ex.currency, rates), "ytd_usd": ytd_usd,
                   "value_traded": q.get("value") or (q["volume"] * q["price"] if q.get("volume") and q.get("price") else None)}
            row["value_traded_usd"] = _usd(row["value_traded"], ex.currency, rates)
            if (row["mcap_usd"] or 0) > MAX_CAP_USD:
                if ex.source == "yahoo":
                    # Johannesburg's shares and caps come from Yahoo and are real: a group this size (BHP, AB InBev,
                    # Richemont) has its primary listing abroad. The cap is shown, outside the exchange's totals.
                    row.update(foreign_primary=True, cap_note="worldwide cap of a group listed primarily abroad")
                else:
                    # From a listing table, larger than any share whose home is one of these exchanges: a table
                    # error (EGX's shares column sometimes holds the cap) or a foreign group's worldwide cap.
                    row.update(mcap=None, shares=None, mcap_usd=None, cap_note="implausible market cap withheld")
            if q.get("ytd") is not None and q["ytd"] <= SUSPECT_YTD:
                row["ytd_suspect"] = True
            out.append(row)
    _classify_securities(out)
    _mark_cross_listings(out)
    return out


# A loss this large in under a year is more often a split or bonus issue the table has not adjusted for (NMB
# Tanzania, Sonatel); such a figure is shown with a flag and left out of exchange and sector returns.
SUSPECT_YTD = -0.6
MAX_CAP_USD = 40e9
# Where a company listed on several of these exchanges has its primary listing.
_HOME_ORDER = ("jse", "nse", "ngx", "egx", "bvc", "gse", "brvm", "sem", "bvmt", "zse", "bse", "luse", "dse", "mse",
               "nsx", "rse", "use")
_STRICT_NOISE = re.compile(r"(?i)\b(plc|ltd|limited|holdings?|group|share\s+company|company|co|corporation|corp|inc|the)\b\.?")


def _strict_key(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", _STRICT_NOISE.sub(" ", (name or "").lower().replace("&", " and "))).strip()


# ── Security type ─────────────────────────────────────────────────────────────
# An exchange's price list holds more than ordinary shares: preference shares, second share classes, notes and
# structured products (FirstRand's ETNs, UBS and Standard Bank AMCs), fund units, and dollar lines. Each row is
# given a `security` type and a name that says what it is, and the share screen shows ordinary shares by default.

# Dual-listed companies trade as two distinct ordinary shares, one per listed company.
_DUAL_LISTED_NAMES = {("jse", "INL"): "Investec Ltd", ("jse", "INP"): "Investec plc",
                      ("jse", "NY1"): "Ninety One Ltd", ("jse", "N91"): "Ninety One plc"}
# Preference shares whose symbol does not follow the base-plus-P pattern.
_PREFERENCE_SYMBOLS = {("jse", "DSBP"): "Discovery", ("jse", "SBPP"): "Standard Bank", ("jse", "INPR"): "Investec Ltd",
                       ("jse", "INPP"): "Investec plc", ("jse", "INPPR"): "Investec plc (rand)",
                       ("jse", "AOVP"): "African and Overseas Enterprises"}
# Second classes of ordinary shares, named for the class.
_SHARE_CLASSES = {("jse", "EMN"): "eMedia Holdings N shares", ("jse", "EMH"): "eMedia Holdings ordinary shares",
                  ("jse", "FTA"): "Fairvest A shares", ("jse", "FTB"): "Fairvest B shares",
                  ("jse", "SOLBE1"): "Sasol BEE ordinary shares"}
_NOTE_NAME = re.compile(r"(?i)\b(?:ETN|exchange\s+traded\s+note|AMC|actively\s+managed\s+certificate|structured)\b|^UBS\b|\bUBS\s+AG\b")
_FUND_NAME = re.compile(r"(?i)\b(?:ETF|exchange\s+traded\s+fund|unit\s+trust|index\s+fund)\b")
_PREF_NAME = re.compile(r"(?i)\b(?:pref(?:erence|erred|erential)?|PREF)\b")


def _base_name(name: str) -> str:
    return re.sub(r"(?i)\s+(?:limited|ltd|plc|group|holdings?)\.?$", "", (name or "").strip()) or name


def classify_security(row: dict, siblings: dict[tuple[str, str], dict]) -> dict:
    """{"security": type, "name": display name} for one listing. `siblings` maps (exchange, symbol) to rows, so a
    preference share can be recognised as its company's symbol plus P (CPI -> CPIP, GND -> GNDP)."""
    ex, sym, name = row.get("exchange") or "", (row.get("symbol") or "").upper(), row.get("name") or ""
    key = (ex, sym)
    if key in _DUAL_LISTED_NAMES:
        return {"security": "ordinary", "name": _DUAL_LISTED_NAMES[key]}
    if key in _SHARE_CLASSES:
        return {"security": "share_class", "name": _SHARE_CLASSES[key]}
    if key in _PREFERENCE_SYMBOLS:
        return {"security": "preference", "name": f"{_PREFERENCE_SYMBOLS[key]} preference shares"}
    if _NOTE_NAME.search(name) or (ex == "jse" and re.fullmatch(r"[A-Z]{2}ETN[CQ]|AMC\d{3}", sym)):
        return {"security": "note", "name": name}
    if _FUND_NAME.search(name):
        return {"security": "fund", "name": name}
    if _PREF_NAME.search(name):
        return {"security": "preference", "name": name}
    for cut in ("P", "PR"):
        base = siblings.get((ex, sym[: -len(cut)])) if sym.endswith(cut) and len(sym) > len(cut) + 1 else None
        if base and _strict_key(base.get("name") or "") == _strict_key(name):
            return {"security": "preference", "name": f"{_base_name(name)} preference shares"}
    if sym.endswith("USD") and siblings.get((ex, sym[:-3])):
        return {"security": "usd_line", "name": f"{name} (US dollar line)"}
    return {"security": "ordinary", "name": name}


def _classify_securities(rows: list[dict]) -> None:
    siblings = {(r.get("exchange"), (r.get("symbol") or "").upper()): r for r in rows}
    for r in rows:
        fixed = classify_security(r, siblings)
        if fixed["name"] != r.get("name"):
            r["listed_name"] = r.get("name")           # the exchange's own label, kept for search and audit
        r.update(fixed)


def _mark_cross_listings(rows: list[dict]) -> None:
    """Mark the secondary listings of a company listed on several exchanges (Equity Group in Nairobi, Kigali and
    Dar es Salaam); their caps are the group's, so exchange and sector totals count the primary listing only."""
    groups: dict[str, list[dict]] = {}
    for r in rows:
        if r.get("security", "ordinary") != "ordinary":
            continue                                   # a preference share or a note is not another listing of the company
        k = _strict_key(r.get("name") or "")
        if k:
            groups.setdefault(k, []).append(r)
    for listings in groups.values():
        if len({r["exchange"] for r in listings}) < 2:
            continue
        # The primary listing is where the shares trade most (Oando in Lagos, not Johannesburg); without
        # turnover on both sides, the larger exchange.
        traded = [r for r in listings if r.get("value_traded_usd")]
        home = (max(traded, key=lambda r: r["value_traded_usd"]) if len(traded) >= 2 else
                min(listings, key=lambda r: _HOME_ORDER.index(r["exchange"]) if r["exchange"] in _HOME_ORDER else 99))
        for r in listings:
            if r["exchange"] != home["exchange"]:
                r["secondary_of"] = home["exchange"]


def _cap_weighted(rows: list[dict], field: str) -> Optional[float]:
    """Cap-weighted return: today's total cap against the total cap each return started from."""
    now = start = 0.0
    for r in rows:
        ret, cap = r.get(field), r.get("mcap_usd") if field.endswith("_usd") else r.get("mcap")
        if ret is None or not cap or ret <= -1 or r.get("secondary_of") or r.get("foreign_primary") or (field.startswith("ytd") and r.get("ytd_suspect")):
            continue
        now += cap
        start += cap / (1 + ret)
    return round(now / start - 1, 6) if start else None


INDEX_STALE_DAYS = 3           # an index level older than the exchange's own prices by more than this is not "today"
MOVER_MIN_VOLUME = 1_000       # shares traded for a day's move to count among top movers
MOVER_MIN_VALUE_USD = 5_000    # or this much traded, where the exchange reports the value


def _days_between(a: str, b: str) -> int:
    try:
        return abs((date.fromisoformat(b[:10]) - date.fromisoformat(a[:10])).days)
    except ValueError:
        return 0


_COMPANY_SUFFIX = re.compile(r"(?i)[\s,]+(plc|ltd\.?|limited|inc\.?|corporation|corp\.?|group|holdings?|s\.?a\.?)\b\.?")


# A day's move beyond this is almost always a bad print (a price in the wrong unit, a stale previous close, a
# rights issue not adjusted), not news: the regulated African exchanges cap a day's move at 7.5 to 25%, and a real
# doubling on Johannesburg is rare enough to check by hand. Such a share stays priced but never heads the movers.
MAX_PLAUSIBLE_DAY_MOVE = 0.5


def plausible_day_move(row: dict) -> bool:
    chg = row.get("chg_1d")
    return chg is None or abs(chg) <= MAX_PLAUSIBLE_DAY_MOVE


def _one_per_company(rows: list[dict]) -> list[dict]:
    """A company listed on two lines of one exchange (Ninety One plc and Ninety One Ltd) appears once."""
    seen, out = set(), []
    for r in rows:
        key = (r.get("exchange"), _COMPANY_SUFFIX.sub("", r.get("name") or "").strip().lower())
        if key not in seen:
            seen.add(key)
            out.append(r)
    return out


def _liquid(r: dict, rates: dict) -> bool:
    """Traded enough for its move to mean something. A source that reports neither volume nor value is trusted."""
    vol, value = r.get("volume"), r.get("value_traded")
    if isinstance(value, (int, float)) and value > 0:
        usd = _usd(value, r.get("currency") or "", rates)
        if usd is not None:
            return usd >= MOVER_MIN_VALUE_USD
    if isinstance(vol, (int, float)):
        return vol >= MOVER_MIN_VOLUME
    return r.get("trades") != 0


def _median(values: Iterable[Optional[float]]) -> Optional[float]:
    vals = [v for v in values if v is not None]
    return round(statistics.median(vals), 6) if vals else None


_HOLIDAYS_FILE = Path(__file__).resolve().parent.parent / "data" / "market_holidays.json"


def _holidays() -> list[dict]:
    try:
        return (json.loads(_HOLIDAYS_FILE.read_text(encoding="utf-8")) or {}).get("holidays") or []
    except (OSError, ValueError):
        return []


def session_status(exchange: str, as_of: Optional[str], today: date, holidays: Optional[list[dict]] = None) -> dict:
    """Where an exchange stands today: a holiday a published source confirms, or priced today, or last priced on an
    earlier date. Never a guess: with no confirmed holiday the tile says only when it was last priced. A price dated
    on a confirmed holiday is flagged, because the date may be the data source's stamp, not a trading day."""
    today_iso = today.isoformat()
    for h in (_holidays() if holidays is None else holidays):
        if h.get("exchange") == exchange and h.get("date") == today_iso:
            lead = (f"Closed today for {h['name']}." if h.get("kind", "market") == "market"
                    else f"Public holiday today{' in ' + h['country'] if h.get('country') else ''}: {h['name']}.")
            if not as_of:
                tail = ""
            elif as_of < today_iso:
                tail = f" Last priced {as_of}."
            else:
                tail = " Prices carry today's date from the data source, so they may be the last close."
            return {"state": "holiday", "note": lead + tail, "source": h.get("source")}
    if as_of and as_of >= today_iso:
        return {"state": "traded", "note": None, "source": None}
    return {"state": "last_close", "note": f"Last priced {as_of}." if as_of else None, "source": None}


def overview(snapshot: dict, today: Optional[date] = None, movers: int = 8) -> dict:
    """Exchange tiles, currency moves, top movers, most traded and sector moves for the markets home page."""
    today = today or date.today()
    rows = enrich(snapshot, today)
    fresh = [r for r in rows if not r["stale"]]
    fx = snapshot.get("fx") or {}
    rates, jan1 = fx.get("rates") or {}, fx.get("jan1") or {}
    indices = {i["exchange"]: i for i in snapshot.get("indices") or []}
    holidays = _holidays()

    tiles = []
    for ex in EXCHANGES.values():
        own = [r for r in rows if r["exchange"] == ex.key]
        live = [r for r in own if not r["stale"]]
        idx = indices.get(ex.key)
        if not own and not idx:
            continue
        caps = [r["mcap_usd"] for r in own if r.get("mcap_usd") and not r.get("secondary_of") and not r.get("foreign_primary")]
        fx_ytd = (jan1[ex.currency] / rates[ex.currency] - 1) if rates.get(ex.currency) and jan1.get(ex.currency) else None
        latest = _latest_date(own)
        index_stale = bool(idx and (not idx.get("date") or (latest and _days_between(idx["date"], latest) > INDEX_STALE_DAYS)))
        ordinary = [r for r in live if r.get("security") in (None, "ordinary", "share_class")]
        day_cap = _cap_weighted(ordinary, "chg_1d")
        day_move = day_cap if day_cap is not None else _median(r.get("chg_1d") for r in ordinary)
        tiles.append({
            "exchange": ex.key, "name": ex.name, "country": ex.country, "currency": ex.currency,
            "index": idx and {"name": idx["name"], "level": idx["level"], "chg_1d": idx["chg_1d"], "date": idx["date"],
                              "stale": index_stale, "source": idx.get("source"), "estimated": bool(idx.get("estimated")),
                              "base_date": idx.get("base_date")},
            # The day's move from the exchange's own share prices: shown when its index is missing or out of date.
            "market_chg_1d": day_move,
            "market_chg_basis": "cap-weighted" if day_cap is not None else ("median share" if day_move is not None else None),
            "ytd_published": any(r.get("ytd") is not None for r in live),
            "listed": len(own), "priced_today": len(live),
            "advancers": sum(1 for r in live if (r.get("chg_1d") or 0) > 0),
            "decliners": sum(1 for r in live if (r.get("chg_1d") or 0) < 0),
            "mcap_usd": round(sum(caps), 2) if caps else None, "mcap_coverage": len(caps),
            "ytd_local": _cap_weighted(live, "ytd"), "ytd_usd": _cap_weighted(live, "ytd_usd"),
            # Johannesburg and Nairobi carry no cap column; their typical share's move stands in.
            "ytd_median_local": _median(r.get("ytd") for r in live if not r.get("ytd_suspect")),
            "ytd_median_usd": _median(r.get("ytd_usd") for r in live if not r.get("ytd_suspect")),
            "currency_ytd_vs_usd": None if fx_ytd is None else round(fx_ytd, 6),
            "as_of": _latest_date(own) or (idx and idx["date"]),
            "stale": not live,
        })
        tiles[-1]["session"] = session_status(ex.key, tiles[-1]["as_of"], today, holidays)
    tiles.sort(key=lambda t: -(t["mcap_usd"] or 0))

    # Movers among shares worth tracking: a known cap of at least $10m, or any NSE/JSE share (no cap column).
    # Primary listings only: a secondary line (Old Mutual in Blantyre) moves on thin trade.
    # Ordinary shares only (no preference shares, notes or dollar lines), and real trading: a move on a few dozen
    # shares is noise, not news (JSE lines that traded 38 or 57 shares had headed the lists).
    tradable = [r for r in fresh if r.get("chg_1d") is not None and plausible_day_move(r) and not r.get("secondary_of")
                and r.get("security") in (None, "ordinary", "share_class")
                and ((r.get("mcap_usd") or 0) >= 1e7 or r.get("mcap_usd") is None) and _liquid(r, rates)]

    def slim(r: dict) -> dict:
        return {k: r.get(k) for k in ("exchange", "symbol", "name", "sector", "price", "currency", "chg_1d", "ytd",
                                      "ytd_usd", "mcap_usd", "volume", "value_traded", "date", "delayed", "quote_time")}
    gainers = _one_per_company(sorted((r for r in tradable if r["chg_1d"] > 0), key=lambda r: -r["chg_1d"]))[:movers]
    losers = _one_per_company(sorted((r for r in tradable if r["chg_1d"] < 0), key=lambda r: r["chg_1d"]))[:movers]
    active = sorted((r for r in fresh if r.get("value_traded") and not r.get("secondary_of")),
                    key=lambda r: -(_usd(r["value_traded"], r["currency"], rates) or 0))[:movers]

    currencies = []
    for cur in sorted({e.currency for e in EXCHANGES.values()}):
        if rates.get(cur):
            ytd = (jan1[cur] / rates[cur] - 1) if jan1.get(cur) else None
            currencies.append({"currency": cur, "per_usd": rates[cur], "jan1_per_usd": jan1.get(cur),
                               "ytd_vs_usd": None if ytd is None else round(ytd, 6)})
    currencies.sort(key=lambda c: c["ytd_vs_usd"] if c["ytd_vs_usd"] is not None else 0)

    return {"exchanges": tiles, "gainers": [slim(r) for r in gainers], "losers": [slim(r) for r in losers],
            "most_traded": [{**slim(r), "value_traded_usd": _usd(r["value_traded"], r["currency"], rates)} for r in active],
            "sectors": sectors(rows), "currencies": currencies,
            "coverage": {"exchanges": len(tiles), "shares": len(rows), "priced_today": len(fresh),
                         "with_market_cap": sum(1 for r in rows if r.get("mcap_usd"))},
            "fx_as_of": fx.get("as_of"), "captured_at": snapshot.get("captured_at"),
            "method": f"Quotes older than {STALE_DAYS} days are stale and excluded from returns and movers. Exchange "
                      "returns are weighted by market cap over the shares with a cap and a year-to-date figure; "
                      "dollar returns apply the change in the currency's dollar rate since 1 January."}


SECTOR_VIEW_NOTE = ("Calculated from this exchange's own share prices and weighted by market cap. These are not "
                    "official sector indices. Shares last priced more than {days} days ago are left out and counted as stale.")


def country_markets(snapshot: dict, iso2: str, today: Optional[date] = None, movers: int = 5) -> dict:
    """Every exchange in a country: its overview tile, a sector view calculated from its own prices, how many of its
    shares are fresh or stale, and its biggest movers. The sector figures are ours, not an official index."""
    today = today or date.today()
    iso2 = (iso2 or "").upper()
    overall = overview(snapshot, today)
    tiles = {t["exchange"]: t for t in overall["exchanges"]}
    rates = (snapshot.get("fx") or {}).get("rates") or {}
    rows = enrich(snapshot, today)
    out = []
    for ex in EXCHANGES.values():
        if ex.country != iso2:
            continue
        own = [r for r in rows if r["exchange"] == ex.key]
        tile = tiles.get(ex.key)
        if not own and not tile:
            continue
        fresh = [r for r in own if not r["stale"]]
        dated = [r["date"] for r in own if r.get("date")]
        sector_rows = sectors(own)
        total_cap = sum(x["mcap_usd"] or 0 for x in sector_rows)
        for x in sector_rows:
            x["share_of_cap"] = round(x["mcap_usd"] / total_cap, 4) if x["mcap_usd"] and total_cap else None
        tradable = [r for r in fresh if r.get("chg_1d") is not None and plausible_day_move(r) and not r.get("secondary_of")
                    and r.get("security") in (None, "ordinary", "share_class")
                    and ((r.get("mcap_usd") or 0) >= 1e7 or r.get("mcap_usd") is None) and _liquid(r, rates)]
        keys = ("symbol", "name", "sector", "price", "currency", "chg_1d", "mcap_usd", "date")
        slim = lambda r: {k: r.get(k) for k in keys}                                                  # noqa: E731
        listing_only = bool(own) and not any(r.get("price") is not None for r in own)
        out.append({
            "exchange": ex.key, "name": ex.name, "currency": ex.currency, "tile": tile, "listing_only": listing_only,
            "freshness": {"listed": len(own), "fresh": len(fresh), "stale": len(own) - len(fresh),
                          "latest_quote": max(dated) if dated else None,
                          "stale_after_days": STALE_DAYS},
            "sectors": sector_rows,
            "sector_note": SECTOR_VIEW_NOTE.format(days=STALE_DAYS),
            "gainers": [slim(r) for r in _one_per_company(sorted((r for r in tradable if r["chg_1d"] > 0), key=lambda r: -r["chg_1d"]))[:movers]],
            "losers": [slim(r) for r in _one_per_company(sorted((r for r in tradable if r["chg_1d"] < 0), key=lambda r: r["chg_1d"]))[:movers]],
        })
    return {"country": iso2, "exchanges": out, "captured_at": snapshot.get("captured_at")}


# The sources label sectors differently (ICB groups, JSE sub-sectors, myStocks' NSE segments); each label is
# mapped to one of twelve groups by its first matching keyword. Funds and unlabelled rows have no sector.
_SECTOR_RULES = (
    (None, r"#n/a|^-$|\betf\b|exchange traded|closed.end"),
    ("Real Estate", r"real estate|reit"),
    ("Financials", r"financ|bank|insur|investment|microfinance|lending|asset manag"),
    ("Telecom", r"telecom|telecommunication"),
    ("Technology", r"technolog|software|computer|\bict\b|media"),
    ("Oil & Gas", r"oil|gas|petroleum"),
    ("Utilities", r"utilit|electricity|power"),
    ("Health Care", r"health|pharma|biotech|medical"),
    ("Agriculture", r"agricult|plantation|forestry"),
    ("Basic Materials", r"basic material|chemical|mining|metal|paper"),
    ("Consumer Goods", r"consumer goods|beverage|food producer|tobacco|personal goods|household|brew"),
    ("Consumer Services", r"consumer services|retail|travel|leisure|hotel|commercial and services|education"),
    ("Industrials", r"industr|construction|engineering|transport|support services|electronic|automobile|"
                    r"manufactur|cement|logistic"),
)
SECTORS = [name for name, _ in _SECTOR_RULES if name]


def _sector(name: Optional[str]) -> Optional[str]:
    if not name:
        return None
    label = name.strip().lower()
    for group, pattern in _SECTOR_RULES:
        if re.search(pattern, label):
            return group
    return name.strip()


def sectors(rows: list[dict]) -> list[dict]:
    """Cap-weighted 1-day and dollar year-to-date moves by sector, over fresh quotes with a cap."""
    groups: dict[str, list[dict]] = {}
    for r in rows:
        s = _sector(r.get("sector"))
        if s and not r["stale"] and not r.get("secondary_of") and not r.get("foreign_primary"):
            groups.setdefault(s, []).append(r)
    out = []
    for s, rs in groups.items():
        capped = [r for r in rs if r.get("mcap_usd")]
        one_day = [r.get("chg_1d") for r in rs if r.get("chg_1d") is not None]
        out.append({"sector": s, "shares": len(rs), "mcap_usd": round(sum(r["mcap_usd"] for r in capped), 2) or None,
                    "chg_1d": _weighted_1d(capped) if capped else (round(statistics.median(one_day), 6) if one_day else None),
                    "ytd_usd": _cap_weighted(capped, "ytd_usd")})
    return sorted(out, key=lambda x: -(x["mcap_usd"] or 0))


def _weighted_1d(rows: list[dict]) -> Optional[float]:
    num = den = 0.0
    for r in rows:
        if r.get("chg_1d") is not None and r.get("mcap_usd"):
            num += r["chg_1d"] * r["mcap_usd"]
            den += r["mcap_usd"]
    return round(num / den, 6) if den else None


_SORTS = {"mcap": lambda r: -(r.get("mcap_usd") or 0), "chg_1d": lambda r: -(r.get("chg_1d") or -9),
          "ytd": lambda r: -(r.get("ytd_usd") if r.get("ytd_usd") is not None else -9),
          "value": lambda r: -(r.get("value_traded_usd") or 0), "name": lambda r: (r.get("name") or "").lower(),
          "pe": lambda r: r.get("pe") or 1e9, "dividend": lambda r: -(r.get("dividend_yield") or 0)}


SECURITY_SETS = {"shares": {"ordinary", "share_class"}, "preference": {"preference"},
                 "notes": {"note", "fund"}, "dollar_lines": {"usd_line"}, "all": None}


def screener(snapshot: dict, exchange: Optional[str] = None, sector: Optional[str] = None,
             min_mcap_usd: Optional[float] = None, q: Optional[str] = None, include_stale: bool = False,
             sort: str = "mcap", limit: int = 100, offset: int = 0, today: Optional[date] = None,
             securities: str = "shares") -> dict:
    """Filtered, sorted listings across every exchange; one page of `limit` rows from `offset`. Ordinary shares by
    default; `securities` = "preference", "notes" (notes, structured products and fund units) or "all"."""
    every = enrich(snapshot, today)
    wanted = SECURITY_SETS.get(securities, SECURITY_SETS["shares"])
    rows = [r for r in every if wanted is None or r.get("security", "ordinary") in wanted]
    if exchange:
        rows = [r for r in rows if r["exchange"] == exchange]
    if sector:
        rows = [r for r in rows if (_sector(r.get("sector")) or "").lower() == sector.lower()]
    if min_mcap_usd:
        rows = [r for r in rows if (r.get("mcap_usd") or 0) >= min_mcap_usd]
    if not include_stale:
        rows = [r for r in rows if not r["stale"]]
    if q:
        rows = [r for _, r in search_rows(rows, q)]
    for r in rows:
        r["sector"] = _sector(r.get("sector")) or r.get("sector")
    total = len(rows)
    rows = sorted(rows, key=_SORTS.get(sort, _SORTS["mcap"])) if not q else rows
    return {"total": total, "offset": offset, "rows": rows[offset:offset + limit],
            "sectors": sorted({s for s in (_sector(r.get("sector")) for r in every) if s})}


# ── Name and symbol search ────────────────────────────────────────────────────

_NAME_NOISE = re.compile(r"(?i)\b(plc|ltd|limited|holdings?|group|share\s+company|company|co|corporation|corp|s\.?a\.?|inc|the|"
                         r"nigeria|kenya|ghana|egypt|tanzania|uganda|zambia|malawi|namibia|rwanda|botswana|"
                         r"mauritius|zimbabwe|morocco|tunisia|maroc)\b\.?")


def _key(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", _NAME_NOISE.sub(" ", (name or "").lower().replace("&", " and "))).strip()


def search_rows(rows: list[dict], q: str) -> list[tuple[float, dict]]:
    """Rows matching a company name or symbol, best first: exact symbol, exact name, name prefix, all words."""
    query = (q or "").strip()
    if not query:
        return []
    qk, qs, qstrict = _key(query), query.upper().split(".")[0], _strict_key(query)
    words = qk.split()
    scored = []
    for r in rows:
        nk = _key(r.get("name") or "")
        if r.get("symbol") == qs:
            score = 1.0
        elif qstrict and _strict_key(r.get("name") or "") == qstrict:
            score = 0.97                                # "MTN Group" is MTN Group, not MTN Ghana
        elif nk and nk == qk:
            score = 0.95
        elif nk and qk and (nk.startswith(qk + " ") or qk.startswith(nk + " ")):
            score = 0.85
        elif words and all(re.search(r"\b" + re.escape(w), nk) for w in words):
            score = 0.7
        else:
            continue
        # Break ties toward the larger, fresher listing (a share listed on two exchanges).
        scored.append((score + min((r.get("mcap_usd") or 0) / 1e12, 0.01) - (0.02 if r.get("stale") else 0), r))
    return sorted(scored, key=lambda x: -x[0])


def search(snapshot: dict, q: str, limit: int = 10, today: Optional[date] = None) -> list[dict]:
    return [{**r, "match": round(s, 3)} for s, r in search_rows(enrich(snapshot, today), q)[:limit]]


def resolve(snapshot: dict, name: str, country: Optional[str] = None, today: Optional[date] = None) -> Optional[dict]:
    """The listing a company name refers to, when one matches confidently (exact symbol, name or prefix)."""
    rows = enrich(snapshot, today)
    if country:
        rows = [r for r in rows if r["country"] == country.upper()] or rows
    hits = search_rows(rows, name)
    return hits[0][1] if hits and hits[0][0] >= 0.85 else None


def quote(snapshot: dict, exchange: str, symbol: str, today: Optional[date] = None) -> Optional[dict]:
    sym = symbol.upper().split(".")[0]
    return next((r for r in enrich(snapshot, today) if r["exchange"] == exchange and r["symbol"] == sym), None)


# ── Private to public ─────────────────────────────────────────────────────────

# The listed sector a private company's deal sector trades in.
DEAL_SECTOR_TO_LISTED = {
    "fintech": "Financials", "banking": "Financials", "insurance": "Financials", "energy": "Utilities",
    "oil_gas": "Oil & Gas", "mining": "Basic Materials", "telecom": "Telecom", "agriculture": "Agriculture",
    "healthcare": "Health Care", "logistics": "Industrials", "mobility": "Industrials",
    "ecommerce_retail": "Consumer Services", "real_estate": "Real Estate", "infrastructure": "Industrials",
    "education": "Consumer Services", "media_tech": "Technology", "manufacturing": "Industrials",
    "hospitality": "Consumer Services",
}
_MIN_PEERS = 5


def valuation_bridge(snapshot: dict, valuation_usd: Optional[float], deal_sector: Optional[str],
                     country: Optional[str], announced: Optional[str] = None, today: Optional[date] = None) -> Optional[dict]:
    """Where a private valuation mark sits among listed companies in its sector: the peers' caps (in the
    company's country when it has enough of them, else across Africa), the mark's rank among them, and how the
    peer group has moved in dollars this year. A reference point for a mark, not a revaluation."""
    sector = DEAL_SECTOR_TO_LISTED.get(deal_sector or "")
    if not valuation_usd or not sector:
        return None
    rows = [r for r in enrich(snapshot, today) if _sector(r.get("sector")) == sector and r.get("mcap_usd")
            and not r["stale"] and not r.get("secondary_of") and not r.get("foreign_primary")]
    local = [r for r in rows if country and r["country"] == country.upper()]
    peers, scope = (local, "country") if len(local) >= _MIN_PEERS else (rows, "africa")
    if len(peers) < _MIN_PEERS:
        return None
    caps = sorted(r["mcap_usd"] for r in peers)
    below = sum(1 for c in caps if c < valuation_usd)
    ytd = _cap_weighted(peers, "ytd_usd")
    top = sorted(peers, key=lambda r: -r["mcap_usd"])[:5]
    return {
        "sector": sector, "scope": scope, "country": country if scope == "country" else None,
        "peers": len(peers), "valuation_usd": valuation_usd, "announced": announced,
        "rank_percentile": round(below / len(caps), 3), "larger_than": below,
        "peer_median_cap_usd": round(statistics.median(caps), 2),
        "peer_ytd_usd": ytd,
        "largest_peers": [{k: r.get(k) for k in ("exchange", "symbol", "name", "mcap_usd", "ytd_usd")} for r in top],
        "note": "Listed caps are equity values on today's prices; a private mark is a negotiated price at the date "
                "of the round, often with preference terms. The comparison places the mark, it does not revalue it.",
    }


def fill_daily_change(snapshot: dict, previous: dict) -> int:
    """A 1-day change for quotes whose source gives none (Uganda), from the previous stored close."""
    filled = 0
    for key, quotes in (snapshot.get("quotes") or {}).items():
        before = {q["symbol"]: q for q in (previous.get("quotes") or {}).get(key) or []}
        for q in quotes:
            p = before.get(q["symbol"])
            if (q.get("chg_1d") is None and q.get("price") and p and p.get("price")
                    and (p.get("date") or "") < (q.get("date") or "")):
                q["chg_1d"] = round(q["price"] / p["price"] - 1, 6)
                filled += 1
    return filled


# ── Intraday (delayed) ────────────────────────────────────────────────────────
# Real-time African prices are licensed by the exchanges; these are the free delayed sources, refreshed during
# trading hours: Yahoo for Johannesburg and Cairo (about 15 minutes behind), myStocks for Nairobi and NGX's own
# list for Lagos. Every intraday quote is labelled delayed, with the time it was taken.
INTRADAY_EXCHANGES = ("jse", "egx", "nse", "ngx")
_YAHOO_SUFFIX = {"jse": ".JO", "egx": ".CA"}


def build_intraday(snapshot: dict, client: Optional[httpx.Client] = None,
                   now: Optional[datetime] = None, notes: Optional[dict] = None) -> dict[str, dict]:
    """{exchange: {"captured_at", "rows": [{symbol, price, chg_1d, volume, date, quote_time}]}} for the
    exchanges with a free intraday source. When `notes` is given, an exchange that is missing from the result gets a
    one-line reason there (no answer, nothing readable, or no row from today's session), so a silent gap is visible."""
    now = now or datetime.now(timezone.utc)
    own = client is None
    c = client or _client()
    out: dict[str, dict] = {}
    try:
        for ex, suffix in _YAHOO_SUFFIX.items():
            symbols = [f"{q['symbol']}{suffix}" for q in (snapshot.get("quotes") or {}).get(ex) or []]
            rows = []
            for sym, q in _spark_all_range(c, symbols, "1d").items():
                if not sym.endswith(suffix):
                    continue
                rows.append({"symbol": sym[:-len(suffix)], "price": q["price"], "chg_1d": q.get("chg_1d"),
                             "volume": q.get("volume"), "date": q.get("date"), "quote_time": q.get("time")})
            if rows:
                out[ex] = {"captured_at": now.isoformat(), "rows": rows, "delay": "about 15 minutes (Yahoo Finance)"}
        r = _get(c, NSE_PRICE_LIST)
        nse = parse_mystocks(r.text) if r is not None else []
        if nse:
            out["nse"] = {"captured_at": now.isoformat(), "delay": "intraday (myStocks)",
                          "rows": [{**{k: q.get(k) for k in ("symbol", "price", "chg_1d", "volume", "date")},
                                    "quote_time": now.isoformat()} for q in nse]}
        r = _get(c, NGX_PRICE_LIST)
        try:
            ngx = parse_ngx_doclib(r.json()) if r is not None else {}
        except ValueError:
            ngx = {}
        if not ngx and notes is not None:
            notes["ngx"] = (f"the NGX price list gave no answer ({LAST_MISS[-1] if LAST_MISS else 'no detail'})"
                            if r is None else "the NGX price list answered but had no readable rows")
        if ngx:
            out["ngx"] = {"captured_at": now.isoformat(), "delay": "intraday (NGX price list)", "rows": [
                {"symbol": s, "price": o["price"], "date": o["date"], "volume": o.get("volume"), "value": o.get("value"),
                 "chg_1d": round(o["price"] / o["prev"] - 1, 6) if isinstance(o.get("prev"), (int, float)) and o["prev"] > 0 else None,
                 "quote_time": now.isoformat()} for s, o in ngx.items()]}
    finally:
        if own:
            c.close()
    # Only quotes from today's session are intraday: Yahoo's Cairo data has stopped updating and myStocks dates
    # its list by the last completed session, so those keep their daily close rather than a false "delayed" label.
    today = now.date().isoformat()
    for ex in list(out):
        rows = out[ex]["rows"]
        out[ex]["rows"] = [r for r in rows if r.get("date") == today]
        if not out[ex]["rows"]:
            if notes is not None:
                newest = max((str(r.get("date")) for r in rows if r.get("date")), default=None)
                notes[ex] = f"{len(rows)} rows, newest dated {newest or 'none'}, none from today's session ({today})"
            del out[ex]
    return out


def _spark_all_range(client: httpx.Client, symbols: list[str], rng: str) -> dict[str, dict]:
    """Yahoo batch quotes (20 a call) over a range; the meta block carries the latest delayed price and time."""
    def batch(chunk: list[str]) -> dict[str, dict]:
        r = _get(client, YAHOO_SPARK, headers=_YAHOO_HEADERS, params={"symbols": ",".join(chunk), "range": rng, "interval": "1d"})
        try:
            parsed = parse_spark(r.json()) if r is not None else {}
            metas = {i.get("symbol"): ((i.get("response") or [{}])[0] or {}).get("meta") or {}
                     for i in ((r.json() or {}).get("spark") or {}).get("result") or []} if r is not None else {}
        except (ValueError, AttributeError):
            return {}
        for sym, q in parsed.items():
            t = metas.get(sym, {}).get("regularMarketTime")
            q["time"] = datetime.fromtimestamp(t, tz=timezone.utc).isoformat() if t else None
        return parsed
    from concurrent.futures import ThreadPoolExecutor
    out: dict[str, dict] = {}
    with ThreadPoolExecutor(max_workers=4) as pool:
        for part in pool.map(batch, [symbols[i:i + 20] for i in range(0, len(symbols), 20)]):
            out.update(part)
    return out


def apply_intraday(snapshot: dict, intraday: dict[str, dict]) -> int:
    """Overlay delayed intraday quotes on the daily closes where they are newer: price, 1-day change, volume, date,
    and the cap and year-to-date return that follow from the new price. A block captured before the daily snapshot
    is ignored (the evening close supersedes the session's quotes). Returns the quotes updated."""
    updated = 0
    for ex, block in (intraday or {}).items():
        if snapshot.get("captured_at") and str((block or {}).get("captured_at") or "") <= str(snapshot["captured_at"]):
            continue
        live = {r["symbol"]: r for r in (block or {}).get("rows") or [] if r.get("price")}
        for q in (snapshot.get("quotes") or {}).get(ex) or []:
            i = live.get(q["symbol"])
            if not i or (q.get("date") and i.get("date") and i["date"] < q["date"]):
                continue
            old = q.get("price")
            if old and q.get("ytd") is not None:      # the year's return moves with the price from the close
                q["ytd"] = round((1 + q["ytd"]) * i["price"] / old - 1, 6)
            q.update(price=i["price"], date=i.get("date") or q.get("date"), delayed=True,
                     quote_time=i.get("quote_time"), delay=block.get("delay"))
            if i.get("chg_1d") is not None:
                q["chg_1d"] = i["chg_1d"]
            if i.get("volume") is not None:
                q["volume"] = i["volume"]
            if i.get("value") is not None:
                q["value"] = i["value"]
            if q.get("shares"):
                q["mcap"] = round(q["shares"] * i["price"], 2)
            updated += 1
    return updated


def intraday_rows(intraday: dict[str, dict], captured_at: Optional[datetime] = None) -> list[dict]:
    captured_at = captured_at or datetime.now(timezone.utc)
    return [{"snapshot_date": captured_at.date().isoformat(), "kind": "intraday", "scope": ex,
             "captured_at": captured_at.isoformat(), "payload": block} for ex, block in intraday.items()]
