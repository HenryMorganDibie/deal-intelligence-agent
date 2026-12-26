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
    ("revenue", r"(?:total\s+|net\s+)?revenue(?:\s+from\s+contracts\s+with\s+customers)?|net\s+sales|gross\s+earnings|turnover"),
    ("cost_of_sales", r"(?:production\s+)?cost\s+of\s+(?:sales|revenue|goods\s+sold)"),
    ("gross_profit", r"gross\s+profit"),
    ("net_interest_income", r"net\s+interest\s+income"),
    ("operating_profit", r"(?:profit|income)\s+from\s+operati(?:ng\s+activities|ons)|operating\s+(?:profit|income)|results\s+from\s+operating\s+activities"),
    ("depreciation", r"depreciation(?:,|\s+and)\s+(?:impairment\s+and\s+)?amorti[sz]ation|depreciation\s+(?:on|of)\s+property|depreciation\s+charge|depreciation(?=\s+[\d(])"),
    ("interest_income", r"(?:finance|interest|investment)\s+income"),
    ("finance_costs", r"(?:net\s+)?finance\s+costs?|interest\s+expense"),
    ("profit_before_tax", r"(?:profit|\(loss\)/profit|profit/\(loss\))\s+before\s+(?:income\s+)?tax(?:ation)?"),
    ("income_tax", r"income\s+tax\s+(?:expense|credit)|taxation|tax\s+expense"),
    ("profit_after_tax", r"profit\s+for\s+the\s+(?:year|period)(?:/year)?|profit\s+after\s+tax(?:ation)?|profit/\(loss\)\s+for\s+the\s+(?:year|period)"),
    ("eps", r"(?:basic\s+and\s+diluted\s+|basic\s+)?earnings\s+per\s+share(?:,?\s+basic(?:\s+and\s+diluted)?)?"),
    ("total_assets", r"total\s+assets"),
    ("total_liabilities", r"total\s+liabilities"),
    ("total_equity", r"total\s+(?:shareholders['’]?\s+)?equity(?!\s+and)(?:\s+attributable)?"),
    ("minority_interest", r"non[- ]controlling\s+interests?(?!\s+in\s+profit)"),
    ("receivables", r"trade\s+and\s+other\s+receivables|trade\s+receivables|accounts\s+receivable"),
    ("inventory", r"inventor(?:y|ies)|stocks?(?=\s+[\d(])"),
    ("ppe", r"property,?\s+(?:plant\s+)?(?:and|&)\s+equipment"),
    ("payables", r"trade\s+and\s+other\s+payables|trade\s+payables|accounts\s+payable|payables\s+and\s+accrued\s+expenses"),
    ("lease_liabilities", r"lease\s+liabilit(?:y|ies)"),
    ("right_of_use", r"right[- ]of[- ]use\s+assets?"),
    ("dividends_paid", r"dividends?\s+paid(?:\s+to\s+(?:the\s+)?(?:company['’]s\s+)?(?:share|equity)holders)?"),
    ("loans_to_customers", r"loans\s+and\s+advances\s+to\s+customers"),
    ("customer_deposits", r"deposits\s+from\s+customers"),
    ("cash", r"(?:net\s+)?cash\s+and\s+bank\s+balances|net\s+cash\s+and\s+cash\s+equivalents(?=\s+[\d(])|cash\s+and\s+cash\s+equivalents\s+at\s+(?:the\s+)?end|cash\s+and\s+(?:cash\s+)?equivalents\s*$|cash\s+and\s+(?:cash\s+)?equivalents(?=\s+[\d(])"),
    ("total_debt", r"(?:total\s+)?(?:(?:non-?\s?)?current\s+)?(?:interest[- ]bearing\s+)?(?:loans\s+and\s+)?borrowings(?:\s*[-–:]\s*(?:non-?\s?)?current)?|bank\s+loans|debt\s+securities\s+in\s+issue"),
    ("capex", r"(?:purchases?|acquisitions?|additions?)\s+(?:of|to)\s+property,?\s+plant\s+(?:and|&)\s+equipment"),
    ("operating_cash_flow", r"net\s+cash\s+(?:generated\s+from|from|provided\s+by|\(used\s+in\)/generated\s+from|generated\s+from/\(used\s+in\))\s+operating\s+activities"),
    ("investing_cash_flow", r"net\s+cash\s+(?:used\s+in|from|generated\s+from/\(used\s+in\)|\(used\s+in\)/generated\s+from)\s+investing\s+activities"),
    ("financing_cash_flow", r"net\s+cash\s+(?:used\s+in|from|generated\s+from/\(used\s+in\)|\(used\s+in\)/generated\s+from)\s+financing\s+activities"),
)
_ITEM_RES = [(f, re.compile(rf"^\s*(?:{p})\b", re.IGNORECASE)) for f, p in LINE_ITEMS]
_NUM = re.compile(r"\(?-?\d{1,3}(?:,\d{3})+(?:\.\d+)?\)?|\(?-?\d+(?:\.\d+)?\)?")
_UNIT = re.compile(r"(?<![A-Za-z])(₦|N|=N=|NGN|KShs?|KES|R|ZAR|GH¢|GHS|\$|US\$)\s*['’‘]?\s*(million|000|billion|mn|m|bn)\b|"
                   r"\bin\s+(millions?|thousands?|billions?)\s+of\b", re.IGNORECASE)
_UNIT_WORDS = {"million": 1e6, "mn": 1e6, "m": 1e6, "000": 1e3, "thousand": 1e3, "billion": 1e9, "bn": 1e9}
_PERIOD = re.compile(r"(?:for\s+the\s+)?(year|half[- ]year|six\s+months|nine\s+months|three\s+months|period)\s+ended:?\s+"
                     r"(\d{1,2})(?:st|nd|rd|th)?\s+([A-Za-z]+),?\s+(\d{4})", re.IGNORECASE)
_MONTHS = {m: i for i, m in enumerate(["january", "february", "march", "april", "may", "june", "july", "august",
                                        "september", "october", "november", "december"], 1)}
_SEPARATOR_ONLY = re.compile(r"^[\s\-–—]*$")
# A cash flow statement lists the year's movement in receivables, inventory and payables under a "Changes in:" heading.
# Those lines carry the same labels as the balance sheet but are movements, not balances, so they are not read.
_MOVEMENT_START = re.compile(r"^(?:changes|movements?)\s+in(?:\s+working\s+capital)?\s*:?\s*$|"
                             r"^\(?(?:increase|decrease)\)?\s*/?\s*\(?(?:increase|decrease)?\)?\s+in\s*:?\s*$|"
                             r"^working\s+capital\s+(?:changes|movements)\s*:?\s*$", re.IGNORECASE)
_MOVEMENT_END = re.compile(r"^(?:income\s+tax(?:es)?\s+paid|(?:net\s+)?cash\s+(?:generated|used|from|provided)|taxes?\s+paid)", re.IGNORECASE)
_MOVEMENT_FIELDS = ("receivables", "inventory", "payables")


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
    tokens = _merge_split_group(tokens)
    # Statements have an even number of columns (current/prior, Group/Company): an extra leading
    # integer is a note reference ("5", "13"), a two-part one like "18.3" too.
    if len(tokens) >= 3 and len(tokens) % 2 == 1 and re.fullmatch(r"\d{1,2}(?:\.\d)?", tokens[0]):
        tokens = tokens[1:]
    values = [_value(t) for t in tokens]
    return [v for v in values if v is not None]


_SECTION_TOTAL = re.compile(r"^\s*(?:total\s+)?(non[- ]?current|current)\s+liabilities\b(?!\s+and)", re.I)


def statement_unit(text: str) -> tuple[Optional[str], float]:
    """The statements' unit ("KShs Mn", "N'000"): the most frequent unit printed with a currency. A bare "R" or "N"
    counts only when no unit with a fuller currency code appears (it matches inside ordinary words)."""
    found = []
    for m in _UNIT.finditer(text):
        if m.group(3):
            found.append((m.group(0), _UNIT_WORDS.get(m.group(3).lower().rstrip("s"), 1), False))
        else:
            bare = m.group(1).upper() in ("R", "N", "$")
            found.append((m.group(0), _UNIT_WORDS.get(m.group(2).lower(), 1), bare))
    if any(not b for *_, b in found):
        found = [f for f in found if not f[2]]
    if not found:
        return None, 1
    counts: dict[float, int] = {}
    for _, mult, _ in found:
        counts[mult] = counts.get(mult, 0) + 1
    best = max(counts, key=lambda k: counts[k])
    return next(u for u, mult, _ in found if mult == best), best


def _merge_split_group(tokens: list[str]) -> list[str]:
    """ "10 4,050.1 80,344.8": a figure's leading digits split off by a space (104,050.1), not a note reference. The
    two are joined only when the joined figure is in proportion to the next column (0.2x to 5x) and the split one is
    not (under 1%)."""
    if len(tokens) < 3 or not re.fullmatch(r"\d{1,2}", tokens[0]) or not re.fullmatch(r"\(?\d{1,2},\d{3}.*", tokens[1]):
        return tokens
    head = tokens[1].lstrip("(")
    joined = tokens[0] + head
    if len(joined.split(",")[0]) > 3:
        return tokens
    j, a, b = _value(joined), _value(tokens[1]), _value(tokens[2])
    if j and a and b and 0.2 <= abs(j / b) <= 5 and abs(int(tokens[0]) / a) < 0.01:
        return [("(" if tokens[1].startswith("(") else "") + joined] + tokens[2:]
    return tokens


def parse_statement_text(text: str) -> dict:
    """
    Group current- and prior-period figures from statement text.
    Returns {"period": {...}, "unit": ..., "multiplier": ..., "items": {field: {"current", "prior", "line"}}}.
    """
    unit, mult = statement_unit(text)
    period = None
    pm = _PERIOD.search(text)
    if pm:
        months = {"year": 12, "half year": 6, "half-year": 6, "six months": 6, "nine months": 9, "three months": 3,
                  "period": None}[re.sub(r"\s+", " ", pm.group(1).lower())]
        mon = _MONTHS.get(pm.group(3).lower())
        if mon:
            period = {"months": months, "end": f"{pm.group(4)}-{mon:02d}-{int(pm.group(2)):02d}",
                      "label": re.sub(r"\s+", " ", pm.group(0)).strip()}
    items: dict[str, dict] = {}
    debt_parts: list[tuple[float, float, str]] = []
    debt_total = False
    # Borrowings are classed current or non-current by the section total that follows them.
    pending: list[tuple[float, float]] = []
    by_section: dict[str, list[tuple[float, float]]] = {"current": [], "noncurrent": []}
    movements = False
    for raw in text.splitlines():
        line = _unspace(raw.strip())
        if not line or _SEPARATOR_ONLY.match(line):
            continue
        if _MOVEMENT_START.match(line):
            movements = True
        elif movements and _MOVEMENT_END.match(line):
            movements = False
        sec = _SECTION_TOTAL.match(line)
        if sec and len(_line_numbers(line[sec.end():])) >= 2:
            by_section["current" if sec.group(1).lower() == "current" else "noncurrent"].extend(pending)
            pending = []
        for field, rx in _ITEM_RES:
            if field in items or not rx.match(line):
                continue
            if movements and field in _MOVEMENT_FIELDS:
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
                        pending.append((nums[0], nums[1]))
                    break
                if field == "total_debt":
                    debt_total = True
                items[field] = {"current": nums[0], "prior": nums[1], "line": line[:160]}
            break
    if debt_parts and not debt_total:
        items["total_debt"] = {"current": sum(c for c, _, _ in debt_parts), "prior": sum(p for _, p, _ in debt_parts),
                               "line": "sum of " + "; ".join(ln for _, _, ln in debt_parts)[:160]}
    for section, field in (("current", "debt_current"), ("noncurrent", "debt_noncurrent")):
        parts = by_section[section]
        # Only when every part was placed and both sections hold some: a split from one section alone is more
        # often a layout the reading could not follow than a company with no current (or no long-term) debt.
        if (parts and by_section["current"] and by_section["noncurrent"]
                and len(by_section["current"]) + len(by_section["noncurrent"]) == len(debt_parts)):
            items[field] = {"current": sum(abs(c) for c, _ in parts), "prior": sum(abs(p) for _, p in parts),
                            "line": f"borrowings in {'current' if section == 'current' else 'non-current'} liabilities"}
    return {"period": period, "unit": unit, "multiplier": mult, "items": items}


_NONNEGATIVE_BALANCES = ("ppe", "inventory", "receivables", "payables", "total_assets", "total_liabilities",
                         "total_debt", "lease_liabilities", "right_of_use")


def drop_inconsistent_balance(items: dict, tolerance: float = 0.05) -> list[str]:
    """Remove balance sheet lines that cannot be right, and say which. A balance line with a negative sign is a
    movement read as a balance; assets, liabilities and equity that break the identity in either column mean the
    layout was misread, and a wrong balance sheet is worse than a missing one. Returns the fields removed."""
    removed: list[str] = []
    for f in _NONNEGATIVE_BALANCES:
        it = items.get(f)
        if it and ((it.get("current") or 0) < 0 or (it.get("prior") or 0) < 0):
            items.pop(f); removed.append(f)
    ta, tl, te = (items.get(k) for k in ("total_assets", "total_liabilities", "total_equity"))
    if ta and tl and te:
        for col in ("current", "prior"):
            gap = abs(ta[col] - tl[col] - te[col])
            if gap > tolerance * abs(ta[col]) and abs(te[col] - 0) < abs(ta[col]):
                for k in ("total_assets", "total_liabilities", "total_equity"):
                    if k in items:
                        items.pop(k); removed.append(k)
                break
    elif ta and tl and any(tl[c] > ta[c] for c in ("current", "prior")):
        for k in ("total_assets", "total_liabilities"):
            items.pop(k, None); removed.append(k)
    return removed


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


_LIGATURE = re.compile(r"/f_(?=[a-z])")
_NUM_TOKEN = re.compile(r"^\(?-?\d[\d,]*(?:\.\d+)?\)?%?$|^[-–—]$")


def layout_rows(text: str) -> str:
    """Statement rows from layout-mode text, one label with its figures per line. Results announcements print
    two or three statements side by side; each run of label text followed by figures becomes its own row, so
    "Revenue  124,080  109,436      Borrowings  43,290  51,017" yields two rows."""
    rows = []
    for line in text.splitlines():
        line = _LIGATURE.sub("f", line)
        tokens = [t for t in re.split(r"\s{2,}", line.strip()) if t]
        seg_label: list[str] = []
        seg_nums: list[str] = []
        for tok in tokens:
            parts = tok.split()
            if all(_NUM_TOKEN.match(p) for p in parts):
                seg_nums.extend(p for p in parts if not re.fullmatch(r"[-–—]", p) or seg_label)
                continue
            if seg_nums:                         # text after figures starts the next statement's row
                rows.extend(_row(seg_label, seg_nums))
                seg_label, seg_nums = [], []
            seg_label.append(tok)
        if seg_label or seg_nums:
            rows.extend(_row(seg_label, seg_nums))
    return "\n".join(_unspace(r) for r in rows if r.strip())


def _row(label: list[str], nums: list[str]) -> list[str]:
    """One statement row: the figures go with the text block right before them; earlier blocks in the same run (a
    heading from the next column, a unit line) become rows of their own."""
    if not nums:
        return [" ".join(label)] if label else []
    return label[:-1] + [" ".join(label[-1:] + nums)]


_SPACED = re.compile(r"(?<![\d.])(\d{1,3})\s*,\s*(\d)\s?(\d)\s?(\d)(?!\d)")


_LEAD_UNITS = re.compile(r"^(?:(?:K?Shs?|KES|NGN|N|₦|R|US\$|GH[₵¢])\s*['’‘]?\s*(?:Mn|M|m|000|Bn|million|billion)\s+)+", re.I)


def _unspace(line: str) -> str:
    """Letter-spaced figures from some typesetting: "7, 4 7 5" is 7,475, "6 ,6 4 2" is 6,642, "(2, 425)" is (2,425).
    Column headers left in front of a label ("Kshs 'M Kshs 'M Borrowings ...") are dropped."""
    line = _SPACED.sub(r"\1,\2\3\4", _LEAD_UNITS.sub("", line))
    # A space inside a thousands group: "349,4 47.2" is 349,447.2.
    return re.sub(r",(\d)\s(\d{2})(?=[.)\s]|$)|,(\d{2})\s(\d)(?=[.)\s]|$)",
                  lambda m: "," + (m.group(1) or m.group(3)) + (m.group(2) or m.group(4)), line)


def _pdf_layout_text(data: bytes, max_pages: int = 45) -> str:
    from pypdf import PdfReader
    reader = PdfReader(io.BytesIO(data))
    pages = []
    for p in reader.pages[:max_pages]:
        try:
            pages.append(p.extract_text(extraction_mode="layout") or "")
        except Exception:                       # malformed page, or a pypdf without layout mode
            continue
    return layout_rows("\n".join(pages))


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


# ── Scanned statements ───────────────────────────────────────────────────────
# Some filings print a statement as a picture: there is no text to parse. Those pages are read with an OCR engine
# when one is installed (rapidocr-onnxruntime). The reading is accepted only if assets, liabilities and equity tie,
# so a misread digit cannot reach a model.

_BALANCE_FIELDS = ("ppe", "right_of_use", "inventory", "receivables", "payables", "total_assets", "total_liabilities",
                   "total_equity", "total_debt", "lease_liabilities", "cash")
_POSITION_PAGE = re.compile(r"(?i)financial\s*position|balance\s*sheet")        # OCR may drop spaces
_DEBT_LABEL = re.compile(r"(?i)^\s*(?:financial\s*liabilities|(?:loans\s*and\s*)?borrowings|interest[- ]bearing\s*(?:loans\s*and\s*)?borrowings)\b")
_OCR_ENGINE: list = []


def _ocr_engine():
    if not _OCR_ENGINE:
        try:
            from rapidocr_onnxruntime import RapidOCR
            _OCR_ENGINE.append(RapidOCR())
        except Exception:                       # not installed, or no runtime for this platform: scans stay unread
            _OCR_ENGINE.append(None)
    return _OCR_ENGINE[0]


def ocr_rows(boxes: list) -> list[str]:
    """Text lines from OCR boxes ([corners, text, confidence]): boxes on one visual row are joined left to right."""
    items = []
    for box, text, *_ in boxes or []:
        ys = [pt[1] for pt in box]
        xs = [pt[0] for pt in box]
        items.append(((min(ys) + max(ys)) / 2, max(ys) - min(ys), min(xs), str(text).strip()))
    if not items:
        return []
    items.sort()
    tol = 0.6 * sorted(h for _, h, _, _ in items)[len(items) // 2]
    rows: list[list] = []
    for it in items:
        if rows and abs(it[0] - rows[-1][-1][0]) <= tol:
            rows[-1].append(it)
        else:
            rows.append([it])
    return ["   ".join(t for _, _, _, t in sorted(r, key=lambda i: i[2])) for r in rows]


def _scanned_pages(data: bytes, max_pages: int = 60, limit: int = 6) -> list[int]:
    """Indexes of pages with no text layer, which is how a pasted picture of a statement looks."""
    from pypdf import PdfReader
    reader = PdfReader(io.BytesIO(data))
    out = []
    for i, page in enumerate(reader.pages[:max_pages]):
        try:
            blank = len((page.extract_text() or "").strip()) < 40
        except Exception:
            continue
        try:
            has_image = bool(page.images)
        except Exception:
            has_image = False
        if blank and has_image:
            out.append(i)
        if len(out) >= limit:
            break
    return out


OCR_MIN_AVAILABLE_MB = 900


def _available_memory_mb() -> float:
    try:
        with open("/proc/meminfo") as f:
            for line in f:
                if line.startswith("MemAvailable:"):
                    return int(line.split()[1]) / 1024
    except OSError:
        pass
    return float("inf")                          # no /proc (macOS, Windows): the caller's own judgement stands


def _scanned_debt(lines: list[str]) -> Optional[dict]:
    """Borrowings from a scanned balance sheet: the borrowing lines under current and non-current liabilities, added.
    On a scanned page the label is read as the company prints it (many Nigerian filers say "Financial liabilities")."""
    cur = pri = 0.0
    found = 0
    in_liabilities = False
    for line in lines:
        if re.match(r"(?i)\s*liabilities\s*$", line):
            in_liabilities = True
        if in_liabilities and _DEBT_LABEL.match(line):
            nums = _line_numbers(_DEBT_LABEL.sub("", line, count=1))
            figures = [n for n in nums if abs(n) >= 1000]
            if len(figures) >= 2:
                cur += figures[0]
                pri += figures[1]
                found += 1
    return {"current": cur, "prior": pri, "line": f"sum of {found} borrowing line(s) on a scanned balance sheet"} if found else None


def balance_from_scans(data: bytes) -> dict:
    """Balance sheet lines read by OCR from scanned pages, or {} when none can be read or they do not tie."""
    if _available_memory_mb() < OCR_MIN_AVAILABLE_MB:        # an OCR pass peaks near 600 MB: not on a nearly full host
        log.info("scanned statement left unread: not enough free memory")
        return {}
    engine = _ocr_engine()
    if engine is None:
        return {}
    try:
        pages = _scanned_pages(data)
        if not pages:
            return {}
        import numpy as np
        import pypdfium2 as pdfium
        pdf = pdfium.PdfDocument(data)
        for i in pages:
            image = pdf[i].render(scale=150 / 72).to_pil().convert("RGB")
            width, height = image.size
            head, _ = engine(np.array(image.crop((0, 0, width, int(height * 0.2)))))     # the heading alone, which is quick
            if not _POSITION_PAGE.search(" ".join(ocr_rows(head))):
                continue
            boxes, _ = engine(np.array(image))
            lines = ocr_rows(boxes)
            parsed = parse_statement_text("\n".join(lines))
            if "total_debt" not in parsed["items"]:
                debt = _scanned_debt(lines)
                if debt:
                    parsed["items"]["total_debt"] = debt
            items = {k: dict(v, line="read from a scanned page: " + str(v.get("line", ""))[:120])
                     for k, v in parsed["items"].items() if k in _BALANCE_FIELDS}
            if not ({"total_assets", "total_liabilities", "total_equity"} <= set(items)):
                continue
            ta, tl, te = items["total_assets"], items["total_liabilities"], items["total_equity"]
            if all(abs(ta[c] - tl[c] - te[c]) <= 0.002 * abs(ta[c]) for c in ("current", "prior")):
                # A line that is a note reference read as an amount (15 beside "Property, plant and equipment") is
                # absurdly small beside the totals: it is left out, and the model flags the gap, not a wrong number.
                floor = 0.0005 * abs(ta["current"])
                for field in [k for k in items if k not in ("total_assets", "total_liabilities", "total_equity")]:
                    if abs(items[field]["current"]) < floor or abs(items[field]["current"]) > abs(ta["current"]):
                        items.pop(field)
                items["_scan"] = {"unit": parsed.get("unit"), "multiplier": parsed.get("multiplier")}
                return items
    except Exception as e:                      # noqa: BLE001 - a scan that cannot be read is simply not used
        log.warning("scanned statement unreadable: %s", e)
    return {}


_pdf_cache: dict[str, bytes] = {}


def pdf_bytes(url: str) -> bytes:
    """A filed PDF, kept for the last few documents so the statements and the governance pages are read from one
    download."""
    if url in _pdf_cache:
        return _pdf_cache[url]
    data = httpx.get(url, headers=_HEADERS, timeout=60, follow_redirects=True).content
    from src.engines import document_forensics
    document_forensics.observe(data, url)
    _pdf_cache[url] = data
    while len(_pdf_cache) > 4:
        _pdf_cache.pop(next(iter(_pdf_cache)))
    return data


def statement_from_pdf(url: str, fetch: Optional[Callable[[str], bytes]] = None, scan: bool = False) -> Optional[dict]:
    """Parse one statement PDF; None when it cannot be read or holds no statement lines."""
    try:
        data = fetch(url) if fetch else pdf_bytes(url)
    except Exception as e:
        log.warning("statement %s unreadable: %s", url, e)
        return None
    return statement_from_bytes(data, url, scan=scan)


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


def statement_from_bytes(data: bytes, url: str, scan: bool = False) -> Optional[dict]:
    """Parse statements from an already downloaded PDF (an annual report read for its governance pages too)."""
    try:
        text = _pdf_text(data)
    except Exception as e:
        log.warning("statement %s unreadable: %s", url, e)
        return None
    try:
        rows = _pdf_layout_text(data)
    except Exception:                           # layout mode is an improvement, never a requirement
        rows = ""
    # Layout rows keep each label with its own figures; the plain text fills anything they miss.
    parsed = parse_statement_text(rows + "\n" + text if rows else text)
    if len(parsed["items"]) < 2:
        return None
    if scan and "total_assets" not in parsed["items"]:
        scanned = balance_from_scans(data)
        if scanned:
            scan = scanned.pop("_scan")
            # The scan's own unit line is often garbled by OCR; the filing's unit then applies to its statements.
            same_unit = not scan.get("unit") or scan.get("multiplier") == parsed.get("multiplier")
            if same_unit:
                parsed["items"].update(scanned)
                parsed["scanned"] = sorted(scanned)
    parsed["dropped"] = drop_inconsistent_balance(parsed["items"])
    parsed["checks"] = verify(parsed["items"])
    parsed["verified"] = bool(parsed["checks"]) and all(c["passed"] for c in parsed["checks"])
    parsed["status"] = item_status(parsed["items"], parsed["checks"])
    parsed["source_url"] = url
    parsed["basis"] = "Group (consolidated), first two figure columns: current and prior period"
    parsed["currency"] = currency_from_unit(parsed.get("unit"))
    return parsed


# ── Several years from several filings ──────────────────────────────────────

_INTERIM_TITLE = re.compile(r"(?i)six\s+months|half[- ]year|nine\s+months|three\s+months|first\s+quarter|third\s+quarter|interim\s+(?:financial\s+)?(?:results|statements)")
_NOT_RESULTS = re.compile(r"(?i)dividend|notice|calendar|board|agm|annual\s+general|circular|prospectus|change|appointment")
_PERIOD_TITLE = re.compile(r"(?i)(\d{1,2})(?:st|nd|rd|th)?[\s-]+([A-Za-z]{3,9})[\s,-]+(\d{2,4})")


def _title_period(title: str, months: Optional[int]) -> Optional[dict]:
    """A period end from a filing's title ("... Year Ended 30th June 2024", "31-Mar-25"), for statements whose own
    period line could not be read."""
    m = None
    for m in _PERIOD_TITLE.finditer(title or ""):
        pass
    if not m:
        return None
    mon = next((i for name, i in _MONTHS.items() if name.startswith(m.group(2).lower()[:3])), None)
    year = int(m.group(3)) + (2000 if len(m.group(3)) == 2 else 0)
    if not mon:
        return None
    return {"months": months, "end": f"{year}-{mon:02d}-{int(m.group(1)):02d}", "label": title}


_STABLE_LINES = {"revenue", "cost_of_sales", "total_assets", "total_liabilities", "total_equity", "ppe", "receivables",
                 "inventory", "payables", "total_debt", "depreciation", "operating_profit"}


def _scaled(items: dict, mult: float) -> tuple[dict, dict]:
    return {k: (v["current"] if k == "eps" else v["current"] * mult) for k, v in items.items()}, \
           {k: (v["prior"] if k == "eps" else v["prior"] * mult) for k, v in items.items()}


def _reconcile_scale(annual: dict) -> None:
    """A filing whose unit line could not be read is multiplied by the default, which can leave one year a thousand
    or a million times smaller than its neighbours. Each such year is rescaled when a power of a thousand brings its
    revenue within a factor of five of the nearest year that is on the right scale; otherwise it is left as read."""
    def rev(y):
        return abs(annual[y].get("revenue") or 0)
    ys = sorted((y for y in annual if rev(y) > 0), key=lambda y: y)
    if len(ys) < 2:
        return
    ref = max(ys, key=rev)
    for y in ys:
        if y == ref:
            continue
        ratio = rev(y) / rev(ref)
        if 0.2 <= ratio <= 5:
            continue
        for factor in (1e3, 1e6, 1e9):
            if 0.2 <= ratio * factor <= 5:
                for k, v in list(annual[y].items()):
                    if isinstance(v, (int, float)) and k != "eps":
                        annual[y][k] = v * factor
                annual[y]["_rescaled"] = factor
                break


def statement_history(docs: list[dict], fetch: Optional[Callable[[str], bytes]] = None, default_mult: float = 1.0,
                      max_annual: int = 3) -> dict:
    """Up to `max_annual` audited annual filings and the latest interim after them, parsed and merged by year.
    Each annual filing gives two years (current and prior); where two filings give the same year, the newer one
    (with any restatement) is kept. Amounts are multiplied out to whole currency units.

    Returns {"annual": {period end: {field: value}}, "interim": {...} | None, "documents": [...]}."""
    annual_docs = [d for d in docs if d.get("audited") and d.get("url")][:max_annual]
    newest = annual_docs[0]["filed"] if annual_docs else ""
    interim_doc = next((d for d in docs if d.get("url") and not d.get("audited") and _INTERIM_TITLE.search(d.get("title") or "")
                        and not _NOT_RESULTS.search(d.get("title") or "") and (d.get("filed") or "") > newest), None)
    targets = annual_docs + ([interim_doc] if interim_doc else [])
    from concurrent.futures import ThreadPoolExecutor
    with ThreadPoolExecutor(max_workers=4) as pool:
        # OCR is slow, and the newest report already carries two balance sheet years: only it is scanned.
        parsed = list(pool.map(lambda t: statement_from_pdf(t[1]["url"], fetch, scan=t[0] == 0), enumerate(targets)))
    annual: dict[str, dict] = {}
    used = []
    for doc, st in zip(annual_docs, parsed[:len(annual_docs)]):
        if not st:
            used.append({"title": doc.get("title"), "url": doc["url"], "read": False})
            continue
        period = st.get("period") if (st.get("period") or {}).get("months") == 12 else _title_period(doc.get("title"), 12)
        if not period:
            used.append({"title": doc.get("title"), "url": doc["url"], "read": False})
            continue
        mult = st["multiplier"] if st.get("unit") else default_mult
        cur, pri = _scaled(st["items"], mult)
        end = period["end"]
        prior_end = f"{int(end[:4]) - 1}{end[4:]}"
        annual.setdefault(end, {**cur, "_source": doc["url"]})
        # A prior-year figure twenty times off the current one, on a line that does not swing like that, is a misread
        # column: it is left out rather than carried into the history.
        pri = {k: v for k, v in pri.items() if not (k in _STABLE_LINES and cur.get(k) and v
                                                    and not 1 / 20 <= abs(v / cur[k]) <= 20)}
        annual.setdefault(prior_end, {**pri, "_source": doc["url"], "_as_prior_year": True})
        used.append({"title": doc.get("title"), "url": doc["url"], "read": True, "period_end": end,
                     "checks_passed": all(c["passed"] for c in st.get("checks", [])),
                     **({"scanned": st["scanned"]} if st.get("scanned") else {})})
    _reconcile_scale(annual)
    interim = None
    if interim_doc and parsed[-1]:
        st = parsed[-1]
        period = st.get("period") or {}
        if not period.get("months") or period["months"] >= 12:
            months = 9 if re.search(r"(?i)nine", interim_doc["title"]) else 3 if re.search(r"(?i)three|quarter", interim_doc["title"]) else 6
            period = _title_period(interim_doc["title"], months) or {**period, "months": months}
        mult = st["multiplier"] if st.get("unit") else default_mult
        cur, pri = _scaled(st["items"], mult)
        interim = {"period": period, "current": cur, "prior": pri, "source_url": interim_doc["url"],
                   "title": interim_doc.get("title"), "checks_passed": all(c["passed"] for c in st.get("checks", []))}
        used.append({"title": interim_doc.get("title"), "url": interim_doc["url"], "read": True,
                     "period_end": period.get("end"), "interim": True})
    return {"annual": dict(sorted(annual.items(), reverse=True)), "interim": interim, "documents": used}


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
    trailing = None
    try:
        flows = ("revenue", "cost_of_sales", "operating_profit", "ebitda", "profit_before_tax", "income_tax",
                 "profit_after_tax", "finance_costs", "depreciation")
        ttm = yahoo.annual_statements(ticker, [n for f in flows for n in _YAHOO_ROWS[f]], years=1, prefix="trailing")
        if ttm:
            period, values = next(iter(ttm.items()))
            items = {f: next(values[n] for n in _YAHOO_ROWS[f] if n in values) for f in flows
                     if any(n in values for n in _YAHOO_ROWS[f])}
            if items.get("revenue") and (not ordered or period > max(ordered)):
                trailing = {"period": period, "items": items, "source": "Yahoo Finance trailing twelve months"}
    except Exception as e:                       # noqa: BLE001 - trailing figures are an addition
        log.warning("Yahoo trailing figures unavailable for %s: %s", ticker, e)
    items = {f: {"current": v} for f, v in latest.items()}
    return {"source": "Yahoo Finance", "ticker": ticker, "info": {k: info.get(k) for k in _YAHOO_INFO if info.get(k) is not None},
            "annual": ordered, "trailing": trailing, "checks": verify(items),
            "unit": info.get("financialCurrency") or info.get("currency")}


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
