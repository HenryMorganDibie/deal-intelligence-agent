"""
Evidence gathered for a financial model when it is seeded: a peer set with measured betas, capital structures and
EV/EBITDA from the peers' own statements, and precedent transactions from the deal record.

Peers are listed companies in the same sector, nearest first: the same exchange, then the rest of the continent,
largest first. Betas come from stored weekly prices (src/engines/peer_beta.py). Statements come from Yahoo Finance
for the exchanges it carries (Johannesburg and Cairo); peers elsewhere contribute a beta and P/E or P/B only.
"""
from __future__ import annotations

import logging
import math
import re
import time
from concurrent.futures import ThreadPoolExecutor, wait
from datetime import date, timedelta
from typing import Callable, Optional

from src.engines import peer_beta

log = logging.getLogger(__name__)

MAX_PEERS = 8
STATEMENT_TIMEOUT = 20.0              # seconds for all peers' statements together
YAHOO_SUFFIX = {"jse": ".JO", "egx": ".CA"}
_beta_cache: dict[tuple, tuple[float, dict]] = {}
_fund_cache: dict[str, tuple[float, Optional[dict]]] = {}
_TTL = 12 * 3600


def choose_peers(rows: list[dict], company: dict) -> list[dict]:
    """Up to MAX_PEERS sector peers: same exchange first, then by market cap; never the company itself."""
    name = (company.get("name") or "").lower()
    own = ((company.get("listing") or {}).get("exchange"), (company.get("listing") or {}).get("symbol"))
    pool = [r for r in rows if (r.get("exchange"), r.get("symbol")) != own and (r.get("name") or "").lower() != name
            and not r.get("secondary_of") and not r.get("stale")]
    pool.sort(key=lambda r: (r.get("exchange") != own[0], -(r.get("mcap_usd") or 0)))
    return pool[:MAX_PEERS]


def fundamentals(fin: Optional[dict]) -> Optional[dict]:
    """The latest year's figures an EV multiple and a capital structure need, from Yahoo-style annual statements."""
    if not fin or not isinstance(fin.get("annual"), dict) or not fin["annual"]:
        return None
    period = max(fin["annual"])
    row = fin["annual"][period]
    rev, op, dep = row.get("revenue"), row.get("operating_profit"), row.get("depreciation")
    ebitda = row.get("ebitda") if row.get("ebitda") is not None else (op + abs(dep) if op is not None and dep is not None else None)
    pbt, tax = row.get("profit_before_tax"), row.get("income_tax")
    return {"period": period, "currency": fin.get("unit"), "revenue": rev, "ebitda": ebitda,
            "debt": row.get("total_debt"), "cash": row.get("cash"),
            "minority_interest": abs(row["minority_interest"]) if row.get("minority_interest") is not None else 0.0,
            "tax_rate": (abs(tax) / pbt) if (tax is not None and pbt and pbt > 0 and abs(tax) / pbt <= 0.6) else None,
            "source": fin.get("source") or "Yahoo Finance annual statements"}


def convert(value: Optional[float], from_ccy: Optional[str], to_ccy: str, rates: dict) -> Optional[float]:
    """An amount in another currency, through the snapshot's rates (units of each currency per dollar)."""
    if value is None or not from_ccy or from_ccy == to_ccy:
        return value
    a = 1.0 if from_ccy == "USD" else rates.get(from_ccy)
    b = 1.0 if to_ccy == "USD" else rates.get(to_ccy)
    return value / a * b if a and b else None


def peer_row(listing: dict, fund: Optional[dict], beta: Optional[dict], rates: dict) -> dict:
    row = {"name": listing.get("name"), "exchange": listing.get("exchange"), "symbol": listing.get("symbol"),
           "mcap": listing.get("mcap"), "pe": listing.get("pe"), "pb": listing.get("pb")}
    if beta:
        row["beta_weeks"] = beta.get("weeks")
        row["zero_weeks"] = beta.get("zero_share")
        if beta.get("beta") is not None:
            row.update(levered_beta=round(beta["beta"], 4), raw_beta=round(beta["raw_beta"], 4), beta_r2=round(beta["r2"], 4))
        else:
            row["beta_note"] = beta.get("reason")
    if fund:
        ccy = listing.get("currency") or fund.get("currency")
        debt = convert(fund.get("debt"), fund.get("currency"), ccy, rates)
        cash = convert(fund.get("cash"), fund.get("currency"), ccy, rates)
        ebitda = convert(fund.get("ebitda"), fund.get("currency"), ccy, rates)
        rev = convert(fund.get("revenue"), fund.get("currency"), ccy, rates)
        minority = convert(fund.get("minority_interest"), fund.get("currency"), ccy, rates) or 0.0
        row.update({"debt": debt, "cash": cash, "ebitda": ebitda, "revenue": rev, "tax_rate": fund.get("tax_rate"),
                    "minority_interest": minority or None,
                    "period": fund.get("period"), "source": fund.get("source")})
        mcap = listing.get("mcap")
        if mcap and debt is not None and cash is not None:
            ev = mcap + debt - cash + minority
            row["ev"] = ev
            if ebitda and ebitda > 0 and 0.5 <= ev / ebitda <= 60:
                row["ev_ebitda"] = round(ev / ebitda, 2)
            if rev and rev > 0 and 0.05 <= ev / rev <= 40:
                row["ev_sales"] = round(ev / rev, 3)
    return {k: v for k, v in row.items() if v is not None}


def betas_for(exchange: str, symbols: list[str], rpc: Callable[[str, dict], object], today: date,
              weights: Optional[dict[str, float]] = None) -> dict[str, dict]:
    """Dimson betas for the listed symbols on one exchange, from three years of stored weekly prices, against the
    exchange's official all-share index where one is stored (Nairobi's NASI: the largest share there has no stored
    history, so an index built from the others would misstate the market), otherwise against every stored share
    weighted by current market cap."""
    from src.engines.price_history import INDEX_SYMBOLS
    index = INDEX_SYMBOLS.get(exchange)
    key = (exchange, tuple(sorted(symbols)), today.isoformat())
    hit = _beta_cache.get(key)
    if hit and time.monotonic() - hit[0] < _TTL:
        return hit[1]
    since = today - timedelta(weeks=peer_beta.LOOKBACK_WEEKS + 2)
    try:
        asked = symbols + ([index] if index else [])
        r = rpc("peer_beta_inputs", {"p_exchange": exchange, "p_symbols": asked, "p_since": since.isoformat(),
                                     "p_weights": weights or None})
        body = r.json() if getattr(r, "status_code", 0) == 200 else {}
    except Exception as e:                       # noqa: BLE001 - betas are optional evidence
        log.warning("peer betas unavailable for %s: %s", exchange, e)
        body = {}
    market = {w: float(v) for w, v in (body.get("market") or {}).items()}
    official = {w: float(v) for w, v in ((body.get("peers") or {}).get(index or "") or {}).items()}
    if len(official) >= peer_beta.MIN_WEEKS:
        market = official
    out = {}
    for sym in symbols:
        series = {w: float(v) for w, v in ((body.get("peers") or {}).get(sym.upper()) or {}).items()}
        out[sym] = peer_beta.dimson_beta(series, market) if market else {"reason": "no stored price index for the exchange"}
    _beta_cache[key] = (time.monotonic(), out)
    if len(_beta_cache) > 500:
        _beta_cache.clear()
    return out


def nse_statements(name: str) -> Optional[dict]:
    """A Nairobi peer's latest filed results, in the Yahoo-style shape `fundamentals` reads."""
    from src.engines import financials as fin
    st = (fin.nse_financials(name) or {}).get("annual")
    if not st or not (st.get("period") or {}).get("end"):
        return None
    mult = st["multiplier"] if st.get("unit") else 1e6
    return {"unit": "KES", "source": f"Results filed with NSE Kenya: {st.get('document') or 'latest annual results'}",
            "annual": {st["period"]["end"]: {k: (v["current"] if k == "eps" else v["current"] * mult)
                                            for k, v in st["items"].items()}}}


def statements_for(listing: dict, fetch: Callable[[str], Optional[dict]],
                   nse_fetch: Optional[Callable[[str], Optional[dict]]] = None) -> Optional[dict]:
    if listing.get("exchange") == "nse" and nse_fetch and listing.get("name"):
        key = "nse:" + listing["name"]
        hit = _fund_cache.get(key)
        if hit and time.monotonic() - hit[0] < _TTL:
            return hit[1]
        try:
            fund = fundamentals(nse_fetch(listing["name"]))
        except Exception as e:                   # noqa: BLE001
            log.warning("peer statements unavailable for %s: %s", listing["name"], e)
            fund = None
        _fund_cache[key] = (time.monotonic(), fund)
        return fund
    suffix = YAHOO_SUFFIX.get(listing.get("exchange") or "")
    if not suffix or not listing.get("symbol"):
        return None
    ticker = listing["symbol"].upper() + suffix
    hit = _fund_cache.get(ticker)
    if hit and time.monotonic() - hit[0] < _TTL:
        return hit[1]
    try:
        fund = fundamentals(fetch(ticker))
    except Exception as e:                       # noqa: BLE001
        log.warning("peer statements unavailable for %s: %s", ticker, e)
        fund = None
    _fund_cache[ticker] = (time.monotonic(), fund)
    return fund


def cap_weights(listings: list[dict], exchange: str) -> dict[str, float]:
    """Current market cap of every ordinary share on the exchange, by symbol: the index weights."""
    return {r["symbol"].upper(): float(r["mcap"]) for r in listings
            if r.get("exchange") == exchange and r.get("symbol") and r.get("mcap") and r.get("security", "ordinary") == "ordinary"}


def gather_peers(peers: list[dict], rates: dict, rpc: Callable[[str, dict], object],
                 fetch: Callable[[str], Optional[dict]], today: Optional[date] = None,
                 listings: Optional[list[dict]] = None,
                 nse_fetch: Optional[Callable[[str], Optional[dict]]] = None) -> list[dict]:
    """The peer set with betas, structures and EV multiples, as `capital_peers` rows for the model. `listings` (every
    quote in the snapshot) supplies the index weights."""
    today = today or date.today()
    by_ex: dict[str, list[str]] = {}
    for p in peers:
        if p.get("exchange") and p.get("symbol"):
            by_ex.setdefault(p["exchange"], []).append(p["symbol"])
    betas: dict[tuple, dict] = {}
    for ex, syms in by_ex.items():
        weights = cap_weights(listings, ex) if listings else None
        for s, b in betas_for(ex, syms, rpc, today, weights if weights and len(weights) >= 8 else None).items():
            betas[(ex, s)] = b
    funds: dict[int, Optional[dict]] = {}
    with ThreadPoolExecutor(max_workers=4) as pool:
        futures = {pool.submit(statements_for, p, fetch, nse_fetch): i for i, p in enumerate(peers)}
        done, _ = wait(futures, timeout=STATEMENT_TIMEOUT)
        for f in done:
            funds[futures[f]] = f.result()
    return [peer_row(p, funds.get(i), betas.get((p.get("exchange"), p.get("symbol"))), rates)
            for i, p in enumerate(peers)]


# ── Precedent transactions from the deal record ──────────────────────────────

_SECTOR_WORDS = (
    (r"telecom|communication", "telecom"), (r"bank", "banking"), (r"insur", "insurance"),
    (r"fintech|payment", "fintech"), (r"oil|gas|petroleum", "oil_gas"), (r"energy|power|utilit|electric", "energy"),
    (r"mining|metal|gold|platinum|basic materials", "mining"), (r"health|pharma|hospital|medical", "healthcare"),
    (r"retail|grocery|consumer cyclical|apparel|supermarket", "ecommerce_retail"),
    (r"real estate|property|reit", "real_estate"), (r"agri|farm|plantation|sugar", "agriculture"),
    (r"logistic|transport|shipping|freight", "logistics"), (r"hotel|hospitality|tourism|leisure", "hospitality"),
    (r"media|software|technology|internet", "media_tech"), (r"education|school", "education"),
    (r"cement|construction|infrastructure", "infrastructure"),
    (r"food|beverage|brew|consumer defensive|consumer staples|tobacco|industrial|manufactur|chemical", "manufacturing"),
)
_MULTIPLE = re.compile(r"(\d{1,2}(?:\.\d{1,2})?)\s*(?:x|times)\s+(ebitda|earnings|revenue|sales)", re.I)


def deal_sector(sector_text: Optional[str]) -> Optional[str]:
    """The deal-record sector for a listed company's sector or industry text."""
    text = (sector_text or "").lower()
    for pattern, key in _SECTOR_WORDS:
        if re.search(pattern, text):
            return key
    return None


def precedent_deals(deals: list[dict], sector: Optional[str], country: Optional[str], limit: int = 25) -> list[dict]:
    """Acquisitions and stake purchases in the sector, newest first: the same country before the rest of Africa.
    The value for 100% of the target is the reported or implied valuation, or the price over the stake bought."""
    if not sector:
        return []
    out = []
    for d in deals:
        if (d.get("sector") or "").lower() != sector or d.get("deal_type") not in (
                "acquisition", "merger", "stake_acquisition", "stake_sale", "secondary_sale"):
            continue
        amount, stake = d.get("amount_usd"), d.get("stake_pct")
        implied = d.get("implied_valuation_usd") or d.get("reported_valuation_usd")
        basis = "reported valuation" if implied else None
        if not implied and amount and stake and 0.05 <= float(stake) / (100 if float(stake) > 1 else 1) <= 1:
            frac = float(stake) / (100 if float(stake) > 1 else 1)
            implied, basis = float(amount) / frac, f"price over the {frac:.0%} stake bought"
        row = {"target": d.get("target"), "buyer": d.get("buyer"), "seller": d.get("seller"),
               "date": d.get("announced"), "country": d.get("country"), "record": d.get("id"),
               "url": f"https://deal-intelligence.app/deals/{d.get('id')}" if d.get("id") else None,
               "value_usd": float(amount) if amount else None, "stake_pct": float(stake) if stake else None,
               "implied_value_usd": float(implied) if implied else None, "basis": basis}
        m = _MULTIPLE.search(d.get("headline") or "")
        if m:
            kind = m.group(2).lower()
            key = "ev_ebitda" if kind == "ebitda" else "ev_sales" if kind in ("revenue", "sales") else None
            if key:
                row[key] = float(m.group(1))
        out.append({k: v for k, v in row.items() if v is not None and not (isinstance(v, float) and not math.isfinite(v))})
    out.sort(key=lambda r: str(r.get("date") or ""), reverse=True)     # newest first
    out.sort(key=lambda r: r.get("country") != country)                  # stable: home market first
    return out[:limit]
