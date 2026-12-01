"""
Debt by tranche, leases, and the last twelve months.

Debt: each tranche has an amount, an interest rate, a remaining term and an amortisation (bullet at maturity, or
straight-line over the term). The tranches give the model its yearly repayments and, weighted by opening balances,
its interest rate, so interest still falls on opening balances and the model stays free of circularity.

Leases (IFRS 16): the lease liability at the base date is a claim on the enterprise, deducted in the equity bridge
like debt, because EBITDA after IFRS 16 carries no lease cost. Its run-off (straight-line principal over the
remaining term, interest on the opening balance) is shown as a maturity profile; leases signed in future years are
not modelled.

Last twelve months: the latest financial year plus the interim period since, less the same interim period a year
before. Flows only; balance-sheet lines are the interim's own.
"""
from __future__ import annotations

import math
from typing import Any, Optional

MAX_TRANCHES = 12
LTM_FLOWS = ("revenue", "cost_of_sales", "operating_profit", "depreciation", "finance_costs", "interest_income",
             "profit_before_tax", "income_tax", "profit_after_tax", "capex", "dividends_paid", "ebitda")


def _f(v: Any) -> Optional[float]:
    return float(v) if isinstance(v, (int, float)) and math.isfinite(v) else None


def tranches(raw: Any) -> list[dict]:
    out = []
    for t in (raw or [])[:MAX_TRANCHES] if isinstance(raw, list) else ():
        if not isinstance(t, dict):
            continue
        amount, rate = _f(t.get("amount")), _f(t.get("rate"))
        years = int(_f(t.get("maturity_years")) or 0)
        if not amount or amount <= 0 or rate is None or not 0 <= rate <= 1 or not 1 <= years <= 30:
            continue
        out.append({"name": str(t.get("name") or "Tranche")[:60], "amount": amount, "rate": rate,
                    "maturity_years": years,
                    "amortisation": "straight" if t.get("amortisation") == "straight" else "bullet",
                    "basis": str(t.get("basis") or "")[:200]})
    return out


def debt_schedule(trs: list[dict], years: int) -> dict:
    """Year by year: each tranche's opening balance, interest and repayment, and the totals the model uses."""
    rows, repay, rate = [], [0.0] * years, [None] * years
    opening_total = [0.0] * years
    interest_total = [0.0] * years
    for t in trs:
        bal = t["amount"]
        line = {"name": t["name"], "amount": t["amount"], "rate": t["rate"], "maturity_years": t["maturity_years"],
                "amortisation": t["amortisation"], "basis": t["basis"], "repayments": [], "interest": []}
        for i in range(years):
            due = 0.0
            if i < t["maturity_years"]:
                due = bal if (t["amortisation"] == "bullet" and i == t["maturity_years"] - 1) else \
                    (t["amount"] / t["maturity_years"] if t["amortisation"] == "straight" else 0.0)
            due = min(due, bal)
            interest = bal * t["rate"]
            opening_total[i] += bal
            interest_total[i] += interest
            repay[i] += due
            line["repayments"].append(due)
            line["interest"].append(interest)
            bal -= due
        line["beyond_horizon"] = bal
        rows.append(line)
    for i in range(years):
        rate[i] = interest_total[i] / opening_total[i] if opening_total[i] > 0 else (trs[0]["rate"] if trs else 0.0)
    maturity = [{"year": i + 1, "repayment": repay[i]} for i in range(years)]
    return {"tranches": rows, "repayment": repay, "rate": rate, "opening": opening_total,
            "total": sum(t["amount"] for t in trs), "beyond_horizon": sum(r["beyond_horizon"] for r in rows),
            "maturity": maturity}


def leases(raw: Any, years: int) -> Optional[dict]:
    if not isinstance(raw, dict):
        return None
    bal, rate = _f(raw.get("balance")), _f(raw.get("rate"))
    term = int(_f(raw.get("years")) or 0)
    if not bal or bal <= 0 or rate is None or not 0 <= rate <= 1 or not 1 <= term <= 40:
        return None
    rows, b = [], bal
    for i in range(years):
        principal = min(b, bal / term)
        rows.append({"year": i + 1, "opening": b, "interest": b * rate, "principal": principal, "closing": b - principal})
        b -= principal
    return {"balance": bal, "rate": rate, "years": term, "rows": rows, "beyond_horizon": b,
            "basis": str(raw.get("basis") or "")[:200]}


def ltm(annual: dict, interim: Optional[dict]) -> Optional[dict]:
    """Twelve months to the interim date: the financial year, plus the interim period, less the same period a year
    before. None unless the interim falls after the year end and covers 3 to 9 months."""
    if not interim or not annual:
        return None
    months = (interim.get("period") or {}).get("months")
    end = (interim.get("period") or {}).get("end")
    fy_end = max(annual)
    if not end or not months or not 3 <= months <= 9 or end <= fy_end:
        return None
    fy, cur, pri = annual[fy_end], interim.get("current") or {}, interim.get("prior") or {}
    out = {}
    for k in LTM_FLOWS:
        a, c, p = _f(fy.get(k)), _f(cur.get(k)), _f(pri.get(k))
        if a is not None and c is not None and p is not None:
            out[k] = a + c - p
    if "revenue" not in out:
        return None
    return {"period_end": end, "months_added": months, "fiscal_year_end": fy_end, "items": out,
            "source": interim.get("source_url"), "title": interim.get("title"),
            "basis": f"Financial year to {fy_end}, plus {months} months to {end}, less the same {months} months a year before"}
