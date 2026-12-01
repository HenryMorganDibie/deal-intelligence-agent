"""
Financial statements from published filings, with arithmetic verification.

Sources by listing:
  * NGX: the audited annual statements the company files with the exchange
    (PDF, from the NGX document library). Text is parsed deterministically:
    each line item's first two figures are the Group's current and prior year,
    the layout Nigerian statements use (Group current, Group prior, Company
    current, Company prior). Units come from the column header (N'million,
    N'000).
  * Yahoo Finance: annual statements for JSE, EGX, Casablanca, US and other
    listings Yahoo carries.
  * SEC XBRL (companyfacts): revenue and net income for SEC filers, used to
    cross-check the Yahoo figures.

Every figure is checked where accounting allows it (gross profit = revenue -
cost of sales; profit after tax = profit before tax - tax; assets = liabilities
+ equity) and the result reports each check, so a reader can see which figures
are internally consistent.
"""
from __future__ import annotations

import io
import logging
import re
from typing import Callable, Optional

import httpx

log = logging.getLogger(__name__)
logging.getLogger("pypdf").setLevel(logging.ERROR)     # font-encoding warnings on every page

_HEADERS = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) deal-intelligence-agent/1.0"}

# field -> label patterns (line starts). First match wins, so specific labels come first.
LINE_ITEMS: tuple[tuple[str, str], ...] = (
    ("revenue", r"(?:total\s+)?revenue(?:\s+from\s+contracts\s+with\s+customers)?|gross\s+earnings|turnover"),
    ("cost_of_sales", r"(?:production\s+)?cost\s+of\s+(?:sales|revenue|goods\s+sold)"),
    ("gross_profit", r"gross\s+profit"),
    ("net_interest_income", r"net\s+interest\s+income"),
    ("operating_profit", r"(?:profit|income)\s+from\s+operati(?:ng\s+activities|ons)|operating\s+(?:profit|income)|results\s+from\s+operating\s+activities"),
    ("finance_costs", r"finance\s+costs?|interest\s+expense"),
    ("profit_before_tax", r"(?:profit|\(loss\)/profit|profit/\(loss\))\s+before\s+(?:income\s+)?tax(?:ation)?"),
    ("income_tax", r"income\s+tax\s+(?:expense|credit)|taxation|tax\s+expense"),
    ("profit_after_tax", r"profit\s+for\s+the\s+(?:year|period)(?:/year)?|profit\s+after\s+tax(?:ation)?|profit/\(loss\)\s+for\s+the\s+(?:year|period)"),
    ("eps", r"(?:basic\s+)?earnings\s+per\s+share(?:,?\s+basic(?:\s+and\s+diluted)?)?"),
    ("total_assets", r"total\s+assets"),
    ("total_liabilities", r"total\s+liabilities"),
    ("total_equity", r"total\s+equity(?:\s+attributable)?"),
    ("loans_to_customers", r"loans\s+and\s+advances\s+to\s+customers"),
    ("customer_deposits", r"deposits\s+from\s+customers"),
    ("cash", r"cash\s+and\s+cash\s+equivalents\s+at\s+(?:the\s+)?end|cash\s+and\s+(?:cash\s+)?equivalents\s*$|cash\s+and\s+(?:cash\s+)?equivalents(?=\s+[\d(])"),
    ("total_debt", r"(?:total\s+)?(?:(?:non-?\s?)?current\s+)?(?:interest[- ]bearing\s+)?(?:loans\s+and\s+)?borrowings(?:\s*[-–:]\s*(?:non-?\s?)?current)?|bank\s+loans|debt\s+securities\s+in\s+issue"),
    ("capex", r"(?:purchases?|acquisitions?|additions?)\s+(?:of|to)\s+property,?\s+plant\s+(?:and|&)\s+equipment"),
    ("operating_cash_flow", r"net\s+cash\s+(?:generated\s+from|from|provided\s+by|\(used\s+in\)/generated\s+from|generated\s+from/\(used\s+in\))\s+operating\s+activities"),
    ("investing_cash_flow", r"net\s+cash\s+(?:used\s+in|from|generated\s+from/\(used\s+in\)|\(used\s+in\)/generated\s+from)\s+investing\s+activities"),
    ("financing_cash_flow", r"net\s+cash\s+(?:used\s+in|from|generated\s+from/\(used\s+in\)|\(used\s+in\)/generated\s+from)\s+financing\s+activities"),
)
_ITEM_RES = [(f, re.compile(rf"^\s*(?:{p})\b", re.IGNORECASE)) for f, p in LINE_ITEMS]
_NUM = re.compile(r"\(?-?\d{1,3}(?:,\d{3})+(?:\.\d+)?\)?|\(?-?\d+(?:\.\d+)?\)?")
_UNIT = re.compile(r"(?<![A-Za-z])(?:₦|N|=N=|NGN|KShs?|KES|R|ZAR|GH¢|GHS|\$|US\$)\s*['’]?\s*(million|000|billion|m|bn)\b|"
                   r"\bin\s+(millions?|thousands?|billions?)\s+of\b", re.IGNORECASE)
_PERIOD = re.compile(r"(?:for\s+the\s+)?(year|six\s+months|nine\s+months|three\s+months|period)\s+ended\s+"
                     r"(\d{1,2})(?:st|nd|rd|th)?\s+([A-Za-z]+),?\s+(\d{4})", re.IGNORECASE)
_MONTHS = {m: i for i, m in enumerate(["january", "february", "march", "april", "may", "june", "july", "august",
                                        "september", "october", "november", "december"], 1)}
_SEPARATOR_ONLY = re.compile(r"^[\s\-–—]*$")


def _value(token: str) -> Optional[float]:
    neg = token.startswith("(") and token.endswith(")") or token.startswith("-")
    t = token.strip("()-").replace(",", "")
    try:
        v = float(t)
    except ValueError:
        return None
    return -v if neg else v


def _line_numbers(line: str) -> list[float]:
    """Figures on a statement line, without the note reference ("Revenue 5 4,306,704 ...")."""
    body = re.sub(r"^[^\d(\-]*(?:\([A-Za-z][^)]*\)\s*)?", "", line)       # label text and "(Naira)"
    body = re.sub(r"^\s*\d{1,2}(?:\.\d+){2,}\s+", "", body)                 # "30.6.1"
    tokens = _NUM.findall(body)
    # Statements have an even number of columns (current/prior, Group/Company): an extra leading
    # integer is a note reference ("5", "13"), a two-part one like "18.3" too.
    if len(tokens) >= 3 and len(tokens) % 2 == 1 and re.fullmatch(r"\d{1,2}(?:\.\d)?", tokens[0]):
        tokens = tokens[1:]
    values = [_value(t) for t in tokens]
    return [v for v in values if v is not None]


def parse_statement_text(text: str) -> dict:
    """
    Group current- and prior-period figures from statement text.
    Returns {"period": {...}, "unit": ..., "multiplier": ..., "items": {field: {"current", "prior", "line"}}}.
    """
    unit_m = _UNIT.search(text)
    unit = unit_m.group(0) if unit_m else None
    word = (unit_m.group(1) or unit_m.group(2) or "").lower().rstrip("s") if unit_m else ""
    mult = {"million": 1e6, "m": 1e6, "000": 1e3, "thousand": 1e3, "billion": 1e9, "bn": 1e9}.get(word, 1)
    period = None
    pm = _PERIOD.search(text)
    if pm:
        months = {"year": 12, "six months": 6, "nine months": 9, "three months": 3, "period": None}[
            re.sub(r"\s+", " ", pm.group(1).lower())]
        mon = _MONTHS.get(pm.group(3).lower())
        if mon:
            period = {"months": months, "end": f"{pm.group(4)}-{mon:02d}-{int(pm.group(2)):02d}",
                      "label": re.sub(r"\s+", " ", pm.group(0)).strip()}
    items: dict[str, dict] = {}
    debt_parts: list[tuple[float, float, str]] = []
    debt_total = False
    for raw in text.splitlines():
        line = raw.strip()
        if not line or _SEPARATOR_ONLY.match(line):
            continue
        for field, rx in _ITEM_RES:
            if field in items or not rx.match(line):
                continue
            nums = _line_numbers(line[rx.match(line).end():])
            figures = _NUM.findall(line[rx.match(line).end():])
            # Statement figures carry thousands separators or are large; small bare numbers are note references.
            if field != "eps" and not any("," in f or abs(_value(f) or 0) >= 1000 for f in figures[-max(len(nums), 1):]):
                continue
            if len(nums) >= 2:
                if field == "total_debt" and not re.match(r"(?i)\s*total\s+borrowings", line):
                    # Borrowings are reported in parts (non-current and current); the parts add up to the total
                    # unless the statement prints one. A part repeated in a note is counted once.
                    if (nums[0], nums[1]) not in {(c, p) for c, p, _ in debt_parts}:
                        debt_parts.append((nums[0], nums[1], line[:80]))
                    break
                if field == "total_debt":
                    debt_total = True
                items[field] = {"current": nums[0], "prior": nums[1], "line": line[:160]}
            break
    if debt_parts and not debt_total:
        items["total_debt"] = {"current": sum(c for c, _, _ in debt_parts), "prior": sum(p for _, p, _ in debt_parts),
                               "line": "sum of " + "; ".join(ln for _, _, ln in debt_parts)[:160]}
    return {"period": period, "unit": unit, "multiplier": mult, "items": items}


def verify(items: dict, tolerance: float = 0.01) -> list[dict]:
    """Accounting identities over the parsed figures (current period)."""
    def get(f: str) -> Optional[float]:
        return items[f]["current"] if f in items else None

    checks = []

    def check(name: str, lhs: Optional[float], rhs: Optional[float], fields: tuple[str, ...] = ()) -> None:
        if lhs is None or rhs is None:
            return
        ok = abs(lhs - rhs) <= tolerance * max(abs(lhs), abs(rhs), 1)
        checks.append({"check": name, "passed": ok, "lhs": lhs, "rhs": round(rhs, 3), "fields": list(fields)})

    rev, cos, gp = get("revenue"), get("cost_of_sales"), get("gross_profit")
    if rev is not None and cos is not None:
        check("gross profit = revenue - cost of sales", gp, rev - abs(cos), ("gross_profit", "revenue", "cost_of_sales"))
    pbt, tax, pat = get("profit_before_tax"), get("income_tax"), get("profit_after_tax")
    if pbt is not None and tax is not None:
        check("profit after tax = profit before tax - income tax", pat, pbt + tax if tax < 0 else pbt - tax,
              ("profit_after_tax", "profit_before_tax", "income_tax"))
    ta, tl, te = get("total_assets"), get("total_liabilities"), get("total_equity")
    if tl is not None and te is not None:
        check("total assets = total liabilities + total equity", ta, tl + te,
              ("total_assets", "total_liabilities", "total_equity"))
    if pbt is not None and rev:
        checks.append({"check": "profit before tax does not exceed revenue", "passed": pbt <= abs(rev),
                       "lhs": pbt, "rhs": rev, "fields": ["profit_before_tax", "revenue"]})
    flows = [get(k) for k in ("operating_cash_flow", "investing_cash_flow", "financing_cash_flow")]
    cash_prior = items["cash"].get("prior") if "cash" in items else None
    if all(v is not None for v in flows) and get("cash") is not None and cash_prior is not None:
        # Net flows explain the change in cash up to exchange-rate effects; a dropped bracket (a sign error) on
        # any of the three lines breaks this by twice that line's size.
        net, change = sum(flows), get("cash") - cash_prior
        checks.append({"check": "operating + investing + financing cash flow = change in cash (within 15% of gross flows)",
                       "passed": abs(net - change) <= 0.15 * sum(abs(v) for v in flows), "lhs": net,
                       "rhs": round(change, 3),
                       "fields": ["operating_cash_flow", "investing_cash_flow", "financing_cash_flow", "cash"]})
    if pbt is not None and pat is not None:
        checks.append({"check": "profit after tax does not exceed profit before tax by more than 50%",
                       "passed": pat <= pbt * 1.5 if pbt > 0 else True, "lhs": pat, "rhs": pbt,
                       "fields": ["profit_after_tax", "profit_before_tax"]})
    return checks


def item_status(items: dict, checks: list[dict]) -> dict[str, str]:
    """Per figure: 'verified' (in a passed identity), 'inconsistent' (in a failed one), or 'unchecked'."""
    status = {f: "unchecked" for f in items}
    identities = [c for c in checks if "=" in c["check"]]
    for c in identities:
        for f in c.get("fields", []):
            if f in status and status[f] != "inconsistent":
                status[f] = "verified" if c["passed"] else "inconsistent"
    for c in checks:                                # bound checks can only demote
        if not c["passed"]:
            for f in c.get("fields", []):
                if f in status:
                    status[f] = "inconsistent"
    return status


def _pdf_text(data: bytes, max_pages: int = 45) -> str:
    from pypdf import PdfReader
    reader = PdfReader(io.BytesIO(data))
    pages = []
    for p in reader.pages[:max_pages]:
        try:
            pages.append(p.extract_text() or "")
        except Exception:                       # malformed page: skip it, keep the rest
            continue
    return "\n".join(pages)


_pdf_cache: dict[str, bytes] = {}


def pdf_bytes(url: str) -> bytes:
    """A filed PDF, kept for the last few documents so the statements and the governance pages are read from one
    download."""
    if url in _pdf_cache:
        return _pdf_cache[url]
    data = httpx.get(url, headers=_HEADERS, timeout=60, follow_redirects=True).content
    _pdf_cache[url] = data
    while len(_pdf_cache) > 4:
        _pdf_cache.pop(next(iter(_pdf_cache)))
    return data


def statement_from_pdf(url: str, fetch: Optional[Callable[[str], bytes]] = None) -> Optional[dict]:
    """Parse one statement PDF; None when it cannot be read or holds no statement lines."""
    try:
        data = fetch(url) if fetch else pdf_bytes(url)
    except Exception as e:
        log.warning("statement %s unreadable: %s", url, e)
        return None
    return statement_from_bytes(data, url)


# The reporting currency from a statement's unit line ("N'million", "KShs'000", "R'm", "£000").
_CURRENCY_HINTS: tuple[tuple[str, str], ...] = (
    (r"₦|\bN['’]|\bNGN\b|naira", "NGN"), (r"\bKShs?\b|\bKES\b|kenya shilling", "KES"), (r"GH[₵¢]|\bGHS\b|cedi", "GHS"),
    (r"\bZAR\b|\bR\s?['’]?\s?(?:m|000|million|bn)\b|\brand\b", "ZAR"), (r"\bEGP\b|E£|egyptian pound", "EGP"),
    (r"\bMAD\b|dirham", "MAD"), (r"\bUGX\b|uganda shilling", "UGX"), (r"\bTZS\b|tanzania shilling", "TZS"),
    (r"\bRWF\b|rwanda franc", "RWF"), (r"\bZMW\b|kwacha", "ZMW"), (r"£|\bGBP\b|sterling", "GBP"),
    (r"US\$|\bUSD\b|dollar", "USD"), (r"€|\bEUR\b|euro", "EUR"),
)


def currency_from_unit(unit: Optional[str]) -> Optional[str]:
    for pattern, code in _CURRENCY_HINTS:
        if unit and re.search(pattern, unit, re.IGNORECASE):
            return code
    return None


def statement_from_bytes(data: bytes, url: str) -> Optional[dict]:
    """Parse statements from an already downloaded PDF (an annual report read for its governance pages too)."""
    try:
        text = _pdf_text(data)
    except Exception as e:
        log.warning("statement %s unreadable: %s", url, e)
        return None
    parsed = parse_statement_text(text)
    if len(parsed["items"]) < 2:
        return None
    parsed["checks"] = verify(parsed["items"])
    parsed["verified"] = bool(parsed["checks"]) and all(c["passed"] for c in parsed["checks"])
    parsed["status"] = item_status(parsed["items"], parsed["checks"])
    parsed["source_url"] = url
    parsed["basis"] = "Group (consolidated), first two figure columns: current and prior period"
    parsed["currency"] = currency_from_unit(parsed.get("unit"))
    return parsed


# ── NGX ───────────────────────────────────────────────────────────────────────

NGX_WIDGETS = "https://ngxgroup.com/wp-json/ngx-data-widgets/v1/company/"


def ngx_company(symbol: str, client: Optional[httpx.Client] = None) -> dict:
    """NGX profile, latest trading summary and the list of filed financial statements."""
    c = client or httpx.Client(timeout=30, headers=_HEADERS, follow_redirects=True)
    code = symbol.upper().rsplit(".", 1)[0]
    out: dict = {"symbol": code}

    def one(section: str):
        try:
            r = c.get(NGX_WIDGETS + section, params={"symbol": code})
            return r.json() if r.status_code == 200 else None
        except Exception as e:
            log.warning("NGX %s for %s unavailable: %s", section, code, e)
            return None

    # The three widgets are independent: fetched together, so a profile waits for the slowest, not their sum.
    from concurrent.futures import ThreadPoolExecutor
    sections = ("profile", "summary", "financial-statements")
    with ThreadPoolExecutor(max_workers=3) as pool:
        for section, value in zip(sections, pool.map(one, sections)):
            out[section] = value
    docs = []
    for row in out.pop("financial-statements") or []:
        if not isinstance(row, dict):
            continue
        url = (row.get("URL") or {}).get("Url")
        desc = (row.get("URL") or {}).get("Description") or ""
        if url:
            docs.append({"title": desc.strip(), "url": url, "filed": (row.get("Modified") or "")[:10],
                         "audited": bool(re.search(r"audited|annual|full\s+year|year\s+ended", desc, re.I))
                         and not re.search(r"unaudited|quarter|half|interim", desc, re.I)})
    out["statements"] = docs
    return out


def ngx_financials(symbol: str, client: Optional[httpx.Client] = None,
                   fetch: Optional[Callable[[str], bytes]] = None) -> dict:
    """Profile plus the latest audited annual statement, parsed and verified."""
    data = ngx_company(symbol, client)
    annual = next((d for d in data["statements"] if d["audited"]), None)
    data["annual"] = statement_from_pdf(annual["url"], fetch) if annual else None
    if data["annual"]:
        data["annual"]["document"] = annual["title"]
        data["annual"]["filed"] = annual["filed"]
    return data


# ── NSE Kenya ─────────────────────────────────────────────────────────────────

NSE_MEDIA = "https://www.nse.co.ke/wp-json/wp/v2/media"
_ANNUAL_TITLE = re.compile(r"(?i)(audited|full\s+year|annual)\s+(financial\s+)?(results|statements|report)|results\s+for\s+the\s+year")


def nse_documents(company: str, client: Optional[httpx.Client] = None) -> list[dict]:
    """The company's documents in NSE Kenya's library, newest first."""
    import html as _html
    c = client or httpx.Client(timeout=30, headers=_HEADERS, follow_redirects=True)
    try:
        rows = c.get(NSE_MEDIA, params={"search": company, "per_page": 50, "orderby": "date", "order": "desc",
                                        "_fields": "date,title,source_url,mime_type"}).json()
    except Exception as e:
        log.warning("NSE documents unavailable for %s: %s", company, e)
        return []
    docs = []
    for r in rows if isinstance(rows, list) else []:
        if r.get("mime_type") and r["mime_type"] != "application/pdf":
            continue
        title = _html.unescape((r.get("title") or {}).get("rendered", ""))
        docs.append({"title": title, "url": r.get("source_url"), "filed": (r.get("date") or "")[:10],
                     "audited": bool(_ANNUAL_TITLE.search(title)) and not re.search(r"(?i)unaudited|six\s+months|half", title)})
    return docs


NSE_LISTED = "https://www.nse.co.ke/listed-companies/"
_nse_listed_cache: dict = {"at": 0.0, "value": None}


def parse_nse_listed(page: str) -> list[dict]:
    """NSE Kenya's listed companies page: each security's name, trading symbol, ISIN and the sector section
    (a toggle heading) it sits under."""
    import html as _html
    pattern = re.compile(r"\|\s*([^|]{3,120}?)\s*\|\s*Trading Symbol:\s*\|?\s*([A-Z0-9.]{2,12})\s*\|\s*"
                         r"ISIN(?: CODE)?:\s*\|?\s*([A-Z]{2}[A-Z0-9]{10})")
    out = []
    for chunk in re.split(r'class="toggle-heading"', page)[1:]:
        head = re.search(r"</i>\s*([^<]+)</a>", chunk)
        sector = _html.unescape(head.group(1)).strip().title() if head else None
        text = _html.unescape(re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " | ", chunk)))
        text = re.sub(r"(\|\s*)+", "| ", text)
        for m in pattern.finditer(text):
            out.append({"name": m.group(1).strip(), "symbol": m.group(2).split(".")[0], "isin": m.group(3),
                        "sector": sector})
    return out


def nse_listing(name: str, ticker: Optional[str] = None, client: Optional[httpx.Client] = None) -> Optional[dict]:
    """The company's entry on NSE Kenya's listed companies page, by trading symbol or name (cached for a day)."""
    import time as _time
    if not _nse_listed_cache["value"] or _time.monotonic() - _nse_listed_cache["at"] > 86400:
        try:
            c = client or httpx.Client(timeout=30, headers=_HEADERS, follow_redirects=True)
            _nse_listed_cache.update(at=_time.monotonic(), value=parse_nse_listed(c.get(NSE_LISTED).text))
        except Exception as e:
            log.warning("NSE listed companies unavailable: %s", e)
            return None
    rows = _nse_listed_cache["value"] or []
    sym = (ticker or "").upper().split(".")[0]
    if sym:
        hit = next((r for r in rows if r["symbol"] == sym), None)
        if hit:
            return hit
    key = re.sub(r"[^a-z]", "", (name or "").lower())[:12]
    return next((r for r in rows if key and re.sub(r"[^a-z]", "", r["name"].lower()).startswith(key)), None)


NSE_PRICES_PAGE = "https://www.nse.co.ke/dataservices/market-statistics/"
NSE_PRICES_AJAX = "https://www.nse.co.ke/dataservices/wp-admin/admin-ajax.php"
_NSE_EQUITY_SECTORS = ("agric", "auto", "bank", "comm", "const", "energy", "insr", "invest", "investse", "manu",
                       "tele", "real", "exchange")
_NSE_PRICE_ROW = re.compile(r"<tr><td>(?P<name>[^<]+)</td>\s*<td>(?P<isin>[A-Z0-9]{12})</td>\s*<td>(?P<volume>[\d,.]*)</td>"
                            r"\s*<td>(?P<price>[\d,.]+)</td>\s*<td[^>]*>(?:<span>)?\s*(?P<change>[-+]?[\d.]+)?")
_nse_prices_cache: dict = {"at": 0.0, "value": None}


def nse_prices(client: Optional[httpx.Client] = None, max_age: float = 3600) -> Optional[dict]:
    """NSE Kenya's daily equity price list: {"as_of": ISO date, "rows": [{name, isin, volume, price, change_pct}]}.
    Read sector by sector from the exchange's market-statistics page, as its own site does; cached for an hour."""
    import time as _time
    from datetime import datetime as _dt
    if _nse_prices_cache["value"] and _time.monotonic() - _nse_prices_cache["at"] < max_age:
        return _nse_prices_cache["value"]
    c = client or httpx.Client(timeout=30, headers={**_HEADERS, "User-Agent": "Mozilla/5.0 (X11; Linux x86_64) "
                               "AppleWebKit/537.36 Chrome/120 Safari/537.36"}, follow_redirects=True)
    try:
        page = c.get(NSE_PRICES_PAGE).text
        nonce = re.search(r'price-cc-js-js-extra">\s*var wp_ajax = \{[^}]*"ajaxnonce":"(\w+)"', page)
        stamp = re.search(r"Statistics as of (\d{1,2}-[A-Za-z]{3}-\d{4})", page)
        if not nonce or not stamp:
            return None
        rows = []
        for sector in _NSE_EQUITY_SECTORS:
            body = c.post(NSE_PRICES_AJAX, data={"action": "display_prices", "security": nonce.group(1),
                                                 "sector": sector}).text
            for m in _NSE_PRICE_ROW.finditer(body):
                rows.append({"name": m["name"].strip(), "isin": m["isin"],
                             "volume": float(m["volume"].replace(",", "")) if m["volume"] else None,
                             "price": float(m["price"].replace(",", "")),
                             "change_pct": float(m["change"]) if m["change"] else None})
    except Exception as e:
        log.warning("NSE price list unavailable: %s", e)
        return None
    if not rows:
        return None
    value = {"as_of": _dt.strptime(stamp.group(1), "%d-%b-%Y").date().isoformat(), "rows": rows}
    _nse_prices_cache.update(at=_time.monotonic(), value=value)
    return value


_NAME_NOISE = re.compile(r"(?i)\b(ltd|limited|plc|ord|ords|holdings?|group|company|co|the|kenya|kes)\b|[\d.]+")


def nse_price_for(company: str, prices: Optional[dict], ticker: Optional[str] = None) -> Optional[dict]:
    """The price-list row for a company, matched on the distinctive words of its name (the list says
    "Safaricom Ltd Ord 0.05"), or on initials for names the market abbreviates ("KCB" is listed as Kenya
    Commercial Bank); None when nothing matches."""
    def words(text: str) -> list[str]:
        return [w for w in re.findall(r"[a-z]+", _NAME_NOISE.sub(" ", text.lower())) if len(w) > 1]

    def initials(text: str) -> str:
        return "".join(w[0] for w in re.findall(r"[a-z]+", re.sub(r"(?i)\b(ltd|limited|plc|ord|the|of|and)\b|[\d.]+",
                                                                    " ", text.lower())))
    want = words(company)
    codes = {w.lower() for w in re.findall(r"\b[A-Z]{2,5}\b", company)}
    if ticker:
        codes.add(ticker.split(".")[0].lower())
    if not prices or not (want or codes):
        return None
    best, score = None, 0
    for row in prices["rows"]:
        have = words(row["name"])
        if want and have and have[0] == want[0]:
            overlap = 1 + len(set(want) & set(have))
        elif initials(row["name"]) in codes:
            overlap = 1
        else:
            continue
        if overlap > score:
            best, score = row, overlap
    return best


def nse_financials(company: str, client: Optional[httpx.Client] = None,
                   fetch: Optional[Callable[[str], bytes]] = None) -> dict:
    docs = nse_documents(company, client)
    annual = next((d for d in docs if d["audited"]), None)
    parsed = statement_from_pdf(annual["url"], fetch) if annual else None
    if parsed:
        parsed["document"], parsed["filed"] = annual["title"], annual["filed"]
        parsed["basis"] = "First two figure columns: current and prior year (Group where presented)"
    return {"statements": docs[:12], "annual": parsed}


# ── Yahoo Finance ─────────────────────────────────────────────────────────────

_YAHOO_ROWS = {
    "revenue": ("Total Revenue", "Operating Revenue"),
    "cost_of_sales": ("Cost Of Revenue",),
    "gross_profit": ("Gross Profit",),
    "operating_profit": ("Operating Income", "EBIT"),
    "finance_costs": ("Interest Expense",),
    "ebitda": ("EBITDA", "Normalized EBITDA"),
    "profit_before_tax": ("Pretax Income",),
    "income_tax": ("Tax Provision",),
    "profit_after_tax": ("Net Income", "Net Income Common Stockholders"),
    "eps": ("Basic EPS",),
    "total_assets": ("Total Assets",),
    "total_liabilities": ("Total Liabilities Net Minority Interest",),
    "total_equity": ("Stockholders Equity", "Total Equity Gross Minority Interest"),
    "total_debt": ("Total Debt",),
    "cash": ("Cash And Cash Equivalents",),
    "operating_cash_flow": ("Operating Cash Flow",),
    "capex": ("Capital Expenditure",),
    "free_cash_flow": ("Free Cash Flow",),
    # Detail the financial model uses, where Yahoo reports it: working capital, fixed assets, D&A and dividends.
    "receivables": ("Accounts Receivable", "Receivables"),
    "inventory": ("Inventory",),
    "payables": ("Accounts Payable", "Payables"),
    "ppe": ("Net PPE",),
    "depreciation": ("Reconciled Depreciation", "Depreciation And Amortization"),
    "interest_income": ("Interest Income",),
    "dividends_paid": ("Cash Dividends Paid",),
    "minority_interest": ("Minority Interest",),
    "shares": ("Ordinary Shares Number", "Share Issued"),
}
_YAHOO_INFO = ("longName", "sector", "industry", "country", "website", "fullTimeEmployees", "longBusinessSummary",
               "currency", "financialCurrency", "marketCap", "enterpriseValue", "trailingPE", "forwardPE",
               "priceToBook", "enterpriseToRevenue", "enterpriseToEbitda", "dividendYield", "beta",
               "currentPrice", "fiftyTwoWeekHigh", "fiftyTwoWeekLow", "exchange", "regularMarketPrice",
               "regularMarketTime")


def yahoo_financials(ticker: str, years: int = 4) -> Optional[dict]:
    """Annual statements and valuation multiples from Yahoo Finance, or None if Yahoo has no data."""
    try:
        from src.engines import yahoo
        lines = [n for names in _YAHOO_ROWS.values() for n in names]
        statements = yahoo.annual_statements(ticker, lines, years=years)
        info = yahoo.summary(ticker) if statements else {}
    except Exception as e:
        log.warning("Yahoo financials unavailable for %s: %s", ticker, e)
        return None
    if not statements:
        return None
    periods: dict[str, dict] = {}
    for period, values in statements.items():
        row = periods.setdefault(period, {})
        for field, names in _YAHOO_ROWS.items():
            v = next((values[n] for n in names if n in values), None)
            if v is not None:
                row[field] = v
    ordered = dict(sorted(periods.items(), reverse=True))
    latest = next(iter(ordered.values()), {})
    items = {f: {"current": v} for f, v in latest.items()}
    return {"source": "Yahoo Finance", "ticker": ticker, "info": {k: info.get(k) for k in _YAHOO_INFO if info.get(k) is not None},
            "annual": ordered, "checks": verify(items), "unit": info.get("financialCurrency") or info.get("currency")}


# ── SEC XBRL cross-check ──────────────────────────────────────────────────────

SEC_FACTS = "https://data.sec.gov/api/xbrl/companyfacts/CIK{cik:010d}.json"
_SEC_HEADERS = {"User-Agent": "deal-intelligence-agent research contact@example.com"}
_SEC_CONCEPTS = {
    "revenue": (("us-gaap", "Revenues"), ("us-gaap", "RevenueFromContractWithCustomerExcludingAssessedTax"),
                ("ifrs-full", "Revenue")),
    "profit_after_tax": (("us-gaap", "NetIncomeLoss"), ("ifrs-full", "ProfitLoss")),
    "total_assets": (("us-gaap", "Assets"), ("ifrs-full", "Assets")),
}


def sec_annual_facts(cik: int, client: Optional[httpx.Client] = None) -> dict[str, dict[str, float]]:
    """{field: {fiscal year end: value}} from annual (10-K / 20-F) XBRL facts."""
    import os
    headers = dict(_SEC_HEADERS)
    if os.environ.get("SEC_USER_AGENT"):
        headers["User-Agent"] = os.environ["SEC_USER_AGENT"]
    c = client or httpx.Client(timeout=30, headers=headers)
    try:
        facts = c.get(SEC_FACTS.format(cik=int(cik))).json().get("facts", {})
    except Exception as e:
        log.warning("SEC facts unavailable for CIK %s: %s", cik, e)
        return {}
    out: dict[str, dict[str, float]] = {}
    for field, concepts in _SEC_CONCEPTS.items():
        for taxonomy, name in concepts:
            units = facts.get(taxonomy, {}).get(name, {}).get("units", {})
            for unit, rows in units.items():
                for r in rows:
                    if r.get("form") in ("10-K", "20-F", "40-F") and r.get("fp") == "FY" and r.get("end"):
                        start = r.get("start")
                        if start and (int(r["end"][:4]) - int(start[:4])) * 12 + int(r["end"][5:7]) - int(start[5:7]) < 11:
                            continue                       # a quarter reported inside the annual filing
                        out.setdefault(field, {})[r["end"]] = r["val"]
            if field in out:
                break
    return out


def cross_check(yahoo: dict, sec: dict[str, dict[str, float]], tolerance: float = 0.02) -> list[dict]:
    """Yahoo annual figures compared with the SEC filing for the same fiscal year end."""
    out = []
    for period, row in (yahoo or {}).get("annual", {}).items():
        for field in ("revenue", "profit_after_tax", "total_assets"):
            filed = (sec.get(field) or {}).get(period)
            if filed is None or field not in row:
                continue
            ok = abs(row[field] - filed) <= tolerance * max(abs(filed), 1)
            out.append({"period": period, "field": field, "yahoo": row[field], "sec_filing": filed, "match": ok})
    return out
