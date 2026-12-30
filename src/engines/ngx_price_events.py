"""
Price events in the NGX daily close history that trading alone cannot explain.

NGX holds a share to a 10% move a day, so a close that differs from the previous close by more than 10% for each
trading day between them (1.10 or 0.90 compounded, with 1% for rounding) cannot be trading alone against that
previous close. On an ex-entitlement day the exchange first lowers the share's reference price for the dividend,
bonus or reconstruction, and the close then moves within 10% of the adjusted reference, so the raw change can
legitimately exceed the limit. The stored history holds closes only, so it cannot tell that apart from a bad print;
the exchange's own price list can (see "Primary-source check" below and `check_against_reference`).

This module finds those moves and sorts them by what the history itself shows, nothing more:

  reverts       the price goes back within days: the close is a print error or a one-day dislocation.
  last_point    the move is on the newest close, so what follows cannot be seen yet.
  lasting       the price stays at the new level. A lasting move whose ratio sits on a clean corporate-action
                factor (a bonus of 1 for 4 is 0.8, a 1 for 2 split is 0.5, a 1 for 5 consolidation is 5.0) is marked
                `clean_factor` and is a candidate corporate action; any other lasting move is `unexplained`.

Primary-source check (30 December 2026). NGX's daily price list ("Gainers and Price list", PRICES1.pdf) shows each
share's reference price for the day (PCLOSE) beside its close. All 107 events this detector found in the stored
history were read against the list for their own day. Two were ETFs that had slipped past the symbol list (VETGOODS,
VETGRIF30; now excluded), which leaves 105 shares:
  103 are exchange adjustments: PCLOSE differs from the previous close (factors 0.16 to 10, median 0.88; 77 are
      dividend-sized, 0.75 to 1.00) and the close sits within the daily limit of that adjusted reference. These
      are ex-entitlement days, not errors and not trading.
   12 of those 103 closed 8.5% or more above the adjusted reference (limit-up after the adjustment), and 20 closed
      8.5% or more below it. That, not a wrong factor, is why the close-to-close ratio can sit 7 to 10% from what a
      notice implies: CILEASING's 2 for 3 bonus gives a reference of 3.08, exactly 0.600 of 5.13, and it closed at 3.38.
    2 are not adjusted by the exchange and still break the limit: IMG on 10 June 2022 (11.00 to 9.15) and NAHCO on
      4 May 2026 (258.00 to 198.65, after the 1 May holiday). No notice was found for either; they stay unexplained.
The ratio test therefore finds the right days, and the reference price says which are entitlements. price_history_years
stores closes only, so PCLOSE is not in the database yet; `check_against_reference` applies the rule where it is known.

A candidate is not a finding: only a published corporate-action notice can confirm what the action was, so every
event here carries no explanation until a source is matched to it. Bonds, sukuk, ETFs, funds and REITs are not
subject to the share limit and are left out (`is_equity_symbol`).

The clean-factor test is checked against the `reverts` group as a control, because a loose tolerance would match
almost anything; the rate at which print errors land on a clean factor is the false-match rate to expect.
Measured on NGX equities (261 shares, 308,393 closes, 30 December 2026), 86 lasting moves and 22 reverting ones:
  tolerance   lasting on a factor   reverting on a factor
  0.5%        8 of 86               1 of 22
  1.0%        15 of 86              3 of 22
  1.5%        26 of 86              3 of 22     (used)
  2.5%        34 of 86              6 of 22
A factor match is therefore weak evidence by itself: expect about one in seven of the 1.5% matches to be chance.

Checked against published notices and press reports (14 large lasting moves, chosen by size, so not a random sample):
  10 sit on the record or register-closure date of a corporate action (bonus, reconstruction or redenomination);
  1 is plausible but the sources disagree on the ratio; 3 found no notice.
The factor list is the weak part: only 4 of the 10 land on a listed factor, for the reason given above. Treat
`clean_factor` as a hint and the date as the signal; where PCLOSE is known, use its ratio to the previous close as
the exchange's own factor instead of a list.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date, timedelta
from typing import Iterable, Optional

DAILY_LIMIT = 0.10
ROUNDING = 0.01
REVERT_NEXT_DAY = 0.06          # the next close is within this of the close before the move
REVERT_WITHIN_3 = 0.10          # or the close three trading days on is within this of it
FACTOR_TOLERANCE = 0.015        # relative distance from a clean factor; see the control rates below

# Price factors a corporate action leaves behind. A bonus of a new shares for every b held multiplies the price by
# b / (a + b); a split into n shares multiplies it by 1 / n; a consolidation of n into 1 multiplies it by n.
DOWN_FACTORS = (1 / 2, 2 / 3, 3 / 4, 4 / 5, 5 / 6, 1 / 3, 1 / 4, 1 / 5, 1 / 10)
UP_FACTORS = (2.0, 3.0, 4.0, 5.0, 10.0)

_NON_EQUITY_PATTERNS = (re.compile(r"^FG"), re.compile(r"^TAJSUKS"), re.compile(r"^DIF\d"))
_NON_EQUITY_SYMBOLS = frozenset({
    # exchange-traded funds and mutual funds
    "GREENWETF", "LOTUSHAL15", "MERGROWTH", "MERVALUE", "NEWGOLD", "SIAMLETF40", "STANBICETF30", "VALUEFUND",
    "VETINDETF", "VSPBONDETF", "VETBANK", "VETGOODS", "VETGRIF30",
    # listed property funds
    "NREIT", "SFSREIT", "UHOMREIT", "UHREIT", "UPDCREIT",
})


def is_equity_symbol(symbol: str) -> bool:
    """False for the instruments on NGX's price list that are not ordinary shares: FGN bonds (FG...), sukuk, ETFs,
    funds and REITs. The list was read off the stored symbols on 30 December 2026; a new kind of instrument
    would pass as an equity until it is added here, which `review_symbols` is there to show."""
    s = (symbol or "").upper()
    return bool(s) and s not in _NON_EQUITY_SYMBOLS and not any(p.match(s) for p in _NON_EQUITY_PATTERNS)


@dataclass(frozen=True)
class PriceEvent:
    symbol: str
    day: date
    previous_day: date
    previous_close: float
    close: float
    trading_days: int
    ratio: float
    kind: str                         # reverts | last_point | lasting
    clean_factor: Optional[float]     # the factor a lasting move sits on, else None


def weekdays_between(previous: date, day: date) -> int:
    """Weekdays in (previous, day]: the trading days the exchange could have moved the price over."""
    n, d = 0, previous
    while d < day:
        d += timedelta(days=1)
        if d.weekday() < 5:
            n += 1
    return n


def beyond_limit(ratio: float, trading_days: int) -> bool:
    n = max(trading_days, 1)
    return ratio > (1 + DAILY_LIMIT) ** n * (1 + ROUNDING) or ratio < (1 - DAILY_LIMIT) ** n * (1 - ROUNDING)


def clean_factor(ratio: float) -> Optional[float]:
    """The nearest clean corporate-action factor within tolerance, else None."""
    pool = UP_FACTORS if ratio > 1 else DOWN_FACTORS
    best = min(pool, key=lambda f: abs(ratio / f - 1))
    return best if abs(ratio / best - 1) <= FACTOR_TOLERANCE else None


def find_events(symbol: str, points: Iterable[tuple[date, float]]) -> list[PriceEvent]:
    """Every beyond-the-limit move in one share's closes, in date order. `points` are (day, close), any order."""
    rows = sorted((d, float(c)) for d, c in points if c and c > 0)
    out: list[PriceEvent] = []
    returned_by = -1          # a print error's return to the old level is part of that error, not a second event
    for i in range(1, len(rows)):
        if i <= returned_by:
            continue
        (pd, pc), (d, c) = rows[i - 1], rows[i]
        ratio = c / pc
        if not 1 + DAILY_LIMIT >= ratio >= 1 - DAILY_LIMIT:
            n = weekdays_between(pd, d)
            if not beyond_limit(ratio, n):
                continue
            nxt = rows[i + 1][1] if i + 1 < len(rows) else None
            n3 = rows[i + 3][1] if i + 3 < len(rows) else None
            if nxt is None:
                kind = "last_point"
            elif abs(nxt / pc - 1) < REVERT_NEXT_DAY or (n3 is not None and abs(n3 / pc - 1) < REVERT_WITHIN_3):
                kind = "reverts"
            else:
                kind = "lasting"
            if kind == "reverts":
                for j in range(i + 1, min(i + 4, len(rows))):
                    if abs(rows[j][1] / pc - 1) < (REVERT_NEXT_DAY if j == i + 1 else REVERT_WITHIN_3):
                        returned_by = j
                        break
            out.append(PriceEvent(symbol.upper(), d, pd, pc, c, n, ratio, kind,
                                  clean_factor(ratio) if kind == "lasting" else None))
    return out


def summarise(events: Iterable[PriceEvent]) -> dict:
    """Counts by kind, with the clean-factor rate for lasting moves and for the print-error control group."""
    ev = list(events)
    lasting = [e for e in ev if e.kind == "lasting"]
    reverts = [e for e in ev if e.kind == "reverts"]

    def rate(group: list[PriceEvent]) -> Optional[float]:
        hit = sum(1 for e in group if clean_factor(e.ratio) is not None)
        return round(hit / len(group), 3) if group else None

    return {"events": len(ev), "reverts": len(reverts), "lasting": len(lasting),
            "last_point": sum(1 for e in ev if e.kind == "last_point"),
            "lasting_on_clean_factor": sum(1 for e in lasting if e.clean_factor is not None),
            "clean_factor_rate_lasting": rate(lasting), "clean_factor_rate_control_reverts": rate(reverts)}


def review_symbols(flag_counts: dict[str, int], point_counts: dict[str, int], min_rate: float = 0.03) -> list[str]:
    """Symbols that pass as equities yet break the limit on min_rate or more of their closes: almost certainly
    a bond, fund or note that the symbol list does not know yet."""
    return sorted(s for s, n in flag_counts.items()
                  if is_equity_symbol(s) and point_counts.get(s) and n / point_counts[s] >= min_rate)


REFERENCE_TOLERANCE = 0.005     # a reference this close to the previous close counts as left alone


@dataclass(frozen=True)
class ReferenceCheck:
    adjustment: float       # reference price / previous close: the exchange's own factor, 1.0 when left alone
    vs_reference: float     # close / reference price: the move the share actually made that day
    kind: str               # within_limit | entitlement_adjustment | adjusted_beyond_limit | unadjusted_beyond_limit


def check_against_reference(previous_close: float, reference: float, close: float,
                            trading_days: int = 1) -> ReferenceCheck:
    """Read one move against the exchange's own reference price (PCLOSE in the daily price list).

    entitlement_adjustment   the exchange moved the reference and the close is within the limit of it: an ex-day.
    adjusted_beyond_limit    the exchange moved the reference and the close still breaks the limit.
    unadjusted_beyond_limit  the reference is the previous close and the close breaks the limit: the one case that
                             needs an explanation (a print error, a halt re-pricing or an unlisted adjustment).
    within_limit             the reference is left alone and the move is ordinary trading.
    `trading_days` is the weekdays since the previous close, as for `beyond_limit`; across a holiday or a
    suspension the allowance compounds."""
    if min(previous_close, reference, close) <= 0:
        raise ValueError("prices must be positive")
    adjustment, vs_reference = reference / previous_close, close / reference
    adjusted = abs(adjustment - 1) > REFERENCE_TOLERANCE
    outside = beyond_limit(vs_reference, trading_days)
    kind = (("adjusted_beyond_limit" if outside else "entitlement_adjustment") if adjusted
            else ("unadjusted_beyond_limit" if outside else "within_limit"))
    return ReferenceCheck(round(adjustment, 4), round(vs_reference, 4), kind)
