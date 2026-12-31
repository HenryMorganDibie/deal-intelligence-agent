"""
Corporate actions on African listed shares: the days a share's price was re-based by an entitlement, and what is
known about each one.

A deal record means new money or a change of control. A bonus issue, split, reconstruction or redenomination brings
neither: it changes the number of shares and the price of each. A cash dividend moves the price on its ex-day by the
amount paid. None of these belongs in the deals table, so they live in their own table (`corporate_actions`), and a
rights issue, which is also a capital raise, is linked to its deal record by reference, never copied into it.

The table covers every exchange we hold history for (`exchange` uses the codes of price_history_years: ngx, jse, egx,
nse, brvm, bvc, bvmt, sem, gse, dse, luse, use, mse, rse, sgbv). `country` is the issuer's, not the exchange's: the
BRVM serves eight countries from one market. `currency` is the share's trading currency.

What a row is built from, weakest first:

  exchange_reference  The exchange's own daily price list shows a reference price (PCLOSE on NGX) that differs from
                      the previous close. That proves an entitlement or re-pricing took effect on that day and gives
                      the exchange's own factor. It does not say which kind, so the type stays `unclassified`; it is
                      never guessed from the factor, which on a clean ratio is weak evidence (see ngx_price_events).
                      Of the exchanges we hold, only NGX's list is read this way today. The others are third-party
                      closes (Yahoo Finance, sikafinance) with no reference price, so their rows enter from sources.
  press_report        A named press report gives the type and terms, and its date agrees with the exchange's data
                      where there is any.
  notice              An exchange or issuer notice gives the type and terms, on the same condition.

Evidence only moves up. A row is never marked confirmed or verified by hand; it is created by a scan or from a named
source, and a later source can raise its evidence and fill its type and terms.

Limits that are part of the design, not footnotes:
  * NGX lists are read from mid 2014. Earlier actions are not seen, and other exchanges have none until a source is
    added for them.
  * A reference that differs from the previous close by a tick or more is an adjustment, so a small dividend is
    found, but a day the exchange adjusted nothing (an action it did not reflect) is not.
  * An action spanning a suspension is dated by the first list that shows the new reference, which can be later than
    the notice's effective date (STERLINGNG: stored 12 Oct 2026, relisted 7 Oct).
  * Moves that break the daily limit with the reference left alone are data-quality findings, not actions, and are
    not rows here (ngx_price_events.check_against_reference reports them).
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import date, timedelta
from typing import Callable, Iterable, Optional

ACTION_TYPES = ("cash_dividend", "bonus", "rights", "split", "consolidation", "reconstruction", "redenomination",
                "multiple", "unclassified")
EVIDENCE = ("exchange_reference", "press_report", "notice")
_RANK = {e: i for i, e in enumerate(EVIDENCE)}

PRICE_TICK = 0.005               # prices are published to two decimals: a difference above half a tick is real
RIGHTS_DEAL_TYPES = ("equity_funding", "fund_raise", "ipo")
RIGHTS_LEAD_DAYS = 270           # a rights issue is announced months before its qualification date
RIGHTS_LAG_DAYS = 30
_CODE = re.compile(r"^[a-z0-9]{2,8}$")
_COUNTRY = re.compile(r"^[A-Z]{2}$")
_CURRENCY = re.compile(r"^[A-Z]{3}$")


@dataclass
class CorporateAction:
    exchange: str                              # price_history_years code, lower case
    symbol: str
    country: str                               # the issuer's country, ISO 3166 alpha-2
    effective_date: date                       # the ex-day: the first trading day at the new price
    previous_day: Optional[date] = None
    prev_close: Optional[float] = None
    reference: Optional[float] = None          # the exchange's own reference price for the day, where it publishes one
    close: Optional[float] = None
    currency: Optional[str] = None
    company: Optional[str] = None
    qualification_date: Optional[date] = None
    action_type: str = "unclassified"
    terms: Optional[str] = None                # plain words, as the source states them: "1 for 10 bonus; N0.06 dividend"
    ratio_new: Optional[int] = None            # new shares issued ...
    ratio_held: Optional[int] = None           # ... for every this many held (bonus, rights, split)
    cash_per_share: Optional[float] = None
    evidence: str = "exchange_reference"
    sources: list[dict] = field(default_factory=list)
    deal_id: Optional[str] = None

    @property
    def adjustment(self) -> Optional[float]:
        """The exchange's own factor (reference over previous close), where it published a reference."""
        if not (self.prev_close and self.reference):
            return None
        return round(self.reference / self.prev_close, 6)


_DATE_FIELDS = ("effective_date", "previous_day", "qualification_date")


def to_row(a: CorporateAction) -> dict:
    """The row as JSON-ready values, the shape admin_corporate_actions_upsert takes."""
    out = {k: (v.isoformat() if k in _DATE_FIELDS and v else v) for k, v in a.__dict__.items()}
    out["sources"] = [dict(x) for x in a.sources]
    return out


def from_row(row: dict) -> CorporateAction:
    """The inverse of to_row, and of a row read back from the table; unknown keys (id, adjustment, timestamps) are ignored."""
    known = {k: row[k] for k in CorporateAction.__dataclass_fields__ if k in row}
    for k in _DATE_FIELDS:
        if known.get(k):
            known[k] = date.fromisoformat(str(known[k])[:10])
    for k in ("prev_close", "reference", "close", "cash_per_share"):
        if known.get(k) is not None:
            known[k] = float(known[k])
    known["sources"] = list(known.get("sources") or [])
    return CorporateAction(**known)


def is_adjustment(prev_close: Optional[float], reference: Optional[float]) -> bool:
    """True when the exchange's reference for the day is not the previous close."""
    return bool(prev_close and reference and prev_close > 0 and reference > 0
                and abs(reference - prev_close) > PRICE_TICK)


def adjustments_from_lists(exchange: str, symbol: str, country: str, currency: Optional[str],
                           days: Iterable[tuple[date, Optional[float], Optional[float]]]) -> list[CorporateAction]:
    """Every day one share's reference price differs from its previous close, for an exchange whose daily list
    publishes a reference. `days` are (day, close, reference), any order; a day with no usable close is skipped, and
    the next day is compared with the last close actually seen."""
    rows = sorted((d, c, p) for d, c, p in days if c and c > 0)
    out: list[CorporateAction] = []
    for (pd_, pc, _), (d, c, ref) in zip(rows, rows[1:]):
        if is_adjustment(pc, ref):
            out.append(CorporateAction(exchange.lower(), symbol.upper(), country.upper(), d, pd_, float(pc),
                                       float(ref), float(c), currency))
    return out


def problems(a: CorporateAction) -> list[str]:
    """Why a row would be refused, in the same terms as the table's constraints."""
    p: list[str] = []
    if not _CODE.match(a.exchange or ""):
        p.append("exchange must be a lower case code")
    if not a.symbol:
        p.append("a symbol is required")
    if not _COUNTRY.match(a.country or ""):
        p.append("country must be two capital letters")
    if a.currency is not None and not _CURRENCY.match(a.currency):
        p.append("currency must be three capital letters")
    if a.action_type not in ACTION_TYPES:
        p.append(f"unknown action_type {a.action_type!r}")
    if a.evidence not in EVIDENCE:
        p.append(f"unknown evidence {a.evidence!r}")
    if any(v is not None and v <= 0 for v in (a.prev_close, a.reference, a.close)):
        p.append("prices must be positive")
    if a.reference is not None and not is_adjustment(a.prev_close, a.reference):
        p.append("the reference equals the previous close (or the previous close is missing), so nothing was adjusted")
    if a.previous_day is not None and a.previous_day >= a.effective_date:
        p.append("previous_day must be before effective_date")
    if a.qualification_date and a.qualification_date >= a.effective_date:
        p.append("qualification_date must be before effective_date")
    if a.evidence == "exchange_reference":
        if a.reference is None or a.previous_day is None:
            p.append("an exchange reference row needs the reference price and the previous day")
        if a.action_type != "unclassified" or a.sources:
            p.append("the exchange's data alone cannot name the type; a named source is needed")
    elif a.action_type == "unclassified" or not a.sources:
        p.append("a named source and a type go together")
    if (a.ratio_new is None) != (a.ratio_held is None) or any(v is not None and v <= 0 for v in (a.ratio_new, a.ratio_held)):
        p.append("a ratio needs both numbers, above zero")
    if a.cash_per_share is not None and (a.cash_per_share <= 0 or not a.currency):
        p.append("cash_per_share needs an amount above zero and a currency")
    if a.deal_id and a.action_type != "rights":
        p.append("only a rights issue is linked to a deal record")
    for s in a.sources:
        if not str(s.get("url") or "").startswith("https://"):
            p.append("every source needs an https url")
            break
    return p


def merge(existing: CorporateAction, incoming: CorporateAction) -> CorporateAction:
    """Combine two rows for the same share and day. Evidence only moves up, a named type is never replaced by
    `unclassified`, and sources are kept once each. The stronger row's terms win; blanks are filled from the other."""
    if (existing.exchange, existing.symbol, existing.effective_date) != (incoming.exchange, incoming.symbol,
                                                                        incoming.effective_date):
        raise ValueError("rows are for different shares or days")
    hi, lo = (incoming, existing) if _RANK[incoming.evidence] > _RANK[existing.evidence] else (existing, incoming)
    out = CorporateAction(**{**lo.__dict__, **{k: v for k, v in hi.__dict__.items() if v not in (None, [], "unclassified")}})
    seen, merged = set(), []
    for s in [*existing.sources, *incoming.sources]:
        if s.get("url") not in seen:
            seen.add(s.get("url"))
            merged.append(s)
    out.sources = merged
    out.evidence = hi.evidence
    return out


def rights_deal_candidates(action: CorporateAction, deals: Iterable[dict],
                           key: Optional[Callable[[str], str]] = None) -> list[str]:
    """Ids of live deal records in the issuer's country that could be this rights issue's capital raise: the same
    company by exact normalised name, a raise rather than a sale, announced shortly before the qualification date or
    just after. A name alone has linked a US firm to a Nigerian one before, so the country must match; the caller
    links only when exactly one id comes back."""
    if action.action_type != "rights" or not action.company:
        return []
    if key is None:
        from src.engines.company_directory import company_key as key
    want = key(action.company)
    anchor = action.qualification_date or action.effective_date
    start, end = anchor - timedelta(days=RIGHTS_LEAD_DAYS), action.effective_date + timedelta(days=RIGHTS_LAG_DAYS)
    out = []
    for d in deals:
        data = d.get("data") or {}
        if d.get("country") != action.country or d.get("deal_type") not in RIGHTS_DEAL_TYPES:
            continue
        if data.get("excluded") or data.get("merged_into"):
            continue
        try:
            announced = date.fromisoformat(str(d.get("announced"))[:10])
        except ValueError:
            continue
        if start <= announced <= end and data.get("target") and key(data["target"]) == want:
            out.append(d["id"])
    return out


GAP_SHARE = 0.25


def split_gap_days(found: list[CorporateAction], compared_per_day: dict[date, int], share: float = GAP_SHARE):
    """Set aside the days on which the comparison itself cannot be trusted.

    A reference price is judged against the previous close in our own copy of the lists. When a list is missing or
    mislabelled, the next day's reference matches nothing we hold, and a large part of the board seems to be adjusted
    at once (in 2024 that was 34 to 81 shares on each of 16 days). A real entitlement day touches a few shares.
    Any day on which `share` or more of the shares compared show a difference is returned as a gap day, with the
    number of shares affected, and none of its rows are kept: they are unverifiable, not events.

    Returns (kept rows, {gap day: shares showing a difference}).
    """
    hit: dict[date, int] = {}
    for a in found:
        hit[a.effective_date] = hit.get(a.effective_date, 0) + 1
    gaps = {d: n for d, n in hit.items() if compared_per_day.get(d) and n / compared_per_day[d] >= share}
    return [a for a in found if a.effective_date not in gaps], gaps


MAX_GAP_DAYS = 7


def hold_long_gaps(found: list[CorporateAction], max_days: int = MAX_GAP_DAYS):
    """Hold back rows whose previous close is more than `max_days` calendar days before the ex-day.

    A week covers weekends and the longest run of public holidays. A longer distance means the share is absent from the
    lists in between: it was suspended (a real re-pricing may follow, as with a reconstruction), or our copy has a hole
    (the reference then equals the true previous close and the row is false: TRANSCORP in October 2024 showed 11.05
    against a reference of 44.20). The two cannot be told apart from the lists alone, so these rows are held for a
    source rather than stored or discarded.

    Returns (kept rows, held rows).
    """
    kept, held = [], []
    for a in found:
        far = a.previous_day is not None and (a.effective_date - a.previous_day).days > max_days
        (held if far else kept).append(a)
    return kept, held


MAX_ADJUSTED_PER_DAY = 10


def split_crowded_days(found: list[CorporateAction], limit: int = MAX_ADJUSTED_PER_DAY):
    """Set aside the days on which `limit` or more shares show a re-pricing.

    `split_gap_days` catches a day when a quarter of the board differs. A missing or mislabelled list can also touch
    only part of the board, and in the 2014 to 2026 scan six days carried 16 to 27 shares each while no other day
    carried more than six: the two groups did not overlap, so the limit sits between them. On those days more than half
    of the references were above the previous close, against 6% on all other days, which is what a stale previous close
    looks like and not what an entitlement looks like. None of their rows are kept: they are unverifiable.

    Returns (kept rows, {crowded day: shares showing a difference}).
    """
    hit: dict[date, int] = {}
    for a in found:
        hit[a.effective_date] = hit.get(a.effective_date, 0) + 1
    crowded = {d: n for d, n in hit.items() if n >= limit}
    return [a for a in found if a.effective_date not in crowded], crowded


def split_raised_references(found: list[CorporateAction]):
    """Set aside rows whose reference is above the previous close.

    A cash dividend, a bonus issue, a rights issue and a split all lower the reference. Only a consolidation raises it,
    and by a multiple, not by a few per cent. Every upward row in the scan was a rise of 11% or less, which fits a
    previous close taken from a list that is no longer the day before: the share moved in a list we do not hold.
    These rows are neither stored as actions nor discarded from the record: they are returned for the report to list.

    Returns (kept rows, raised rows).
    """
    kept, raised = [], []
    for a in found:
        up = a.reference is not None and a.prev_close is not None and a.reference > a.prev_close
        (raised if up else kept).append(a)
    return kept, raised
