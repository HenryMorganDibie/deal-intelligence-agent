"""
Full country research report, assembled from data the platform already holds.

Every section is built by rule from a published dataset, and every figure keeps its source and period. Nothing is
estimated: a figure the sources do not carry is shown as n/a with the reason, and the report lists its own limits.
The result is a list of blocks (headings, paragraphs, bullets, tables) that a web page or a PDF renders the same way,
plus CSV tables with the underlying numbers.

Deal records are screened by the platform's own rules (deal_quality, deal_scope, deal_sanity). That screening is
mechanical and is labelled as such: it is not a person reading each headline.
"""
from __future__ import annotations

import re
from datetime import date
from typing import Optional

from src.engines import deal_quality, deal_sanity, deal_scope

RISK_NOTE = ("The risk score is a macroeconomic and institutional context measure. It is not a sector risk indicator, "
             "not a credit rating, and it does not predict default or recession.")
SCREEN_NOTE = ("Deal records were screened by the platform's rules, not read one by one by a person. Records the rules "
               "exclude are listed with the reason, and records they flag are shown but kept out of the totals.")

_MACRO_COLUMNS = [("Real GDP growth", "Real GDP growth, %"), ("Consumer price inflation", "Inflation, %"),
                  ("Official exchange rate", "Official exchange rate, LCU per US$"),
                  ("Foreign reserves", "Reserves, months of imports"),
                  ("Current account balance", "Current account, % of GDP"),
                  ("External debt stocks", "External debt, % of GNI"), ("Debt service", "Debt service, % of exports")]


# ── formatting ───────────────────────────────────────────────────────────────

def _num(v, places: int = 1) -> str:
    return "n/a" if v is None else f"{v:,.{places}f}"


def _pc(v, places: int = 1) -> str:
    return "n/a" if v is None else f"{v:.{places}f}%"


def _usd(v) -> str:
    if v is None:
        return "n/a"
    return f"${v / 1e9:.1f}bn" if abs(v) >= 1e8 else f"${v / 1e6:.1f}M"


def _label(key: str) -> str:
    return str(key).replace("_", " ").capitalize()


# ── deal screening ───────────────────────────────────────────────────────────

# Headlines that read like a financing but are something else. These raise a flag (the record is shown, kept out of
# the totals), because a pattern on a headline is a reason to look, not a verdict.
_NOT_FINANCING = [
    (re.compile(r"(?i)\b(judg(e)?ment|court (orders?|awards?)|recover(s|y|ed)? (of )?(debts?|loans?))\b"), "reads as a court judgement or debt recovery, not a financing"),
    (re.compile(r"(?i)\b(urged to|ahead of|calls? (on|for)|woos?|seeks?)\b"), "reads as advice, a call for investment or a forecast, not a completed transaction"),
]
MIN_SOURCES = 2

def _source_count(d: dict) -> int:
    pubs = {str(x.get("publisher") or x.get("url") or "") for x in d.get("sources") or [] if isinstance(x, dict)}
    return max(int(d.get("independent_stories") or 0), len(pubs - {""}))


def screen_deals(deals: list[dict]) -> dict:
    """Split a country's deal records into kept, flagged and excluded, each with the rule that decided it."""
    kept, excluded = [], []
    for d in deals:
        review = deal_quality.review(d) or {}
        reason = str(review.get("excluded") or "").removeprefix("reviewed: ") or None
        reason = reason or deal_scope.exclusion(str(d.get("headline") or ""), d)
        if reason:
            excluded.append({"deal": d, "reason": reason})
            continue
        checks = deal_sanity.display_flags(d, deals)
        head = str(d.get("headline") or "")
        checks += [why for rx, why in _NOT_FINANCING if rx.search(head)]
        kept.append({"deal": d, "checks": checks})
    counted = [k for k in kept if not k["checks"] and (k["deal"].get("amount_usd") or 0) > 0 and _source_count(k["deal"]) >= MIN_SOURCES]
    return {"kept": kept, "excluded": excluded, "counted": counted,
            "flagged": [k for k in kept if k["checks"]]}


# ── sections ─────────────────────────────────────────────────────────────────

class _Blocks:
    def __init__(self):
        self.blocks: list[dict] = []
        self.tables: dict[str, list[list]] = {}

    def h(self, text: str, level: int = 1):
        self.blocks.append({"t": "h", "l": level, "x": text})

    def p(self, text: str, note: bool = False):
        self.blocks.append({"t": "p", "x": text, "note": note})

    def ul(self, items: list[str]):
        if items:
            self.blocks.append({"t": "ul", "items": items})

    def table(self, rows: list[list], right: tuple = (), header: bool = True):
        self.blocks.append({"t": "table", "rows": [[str(c) for c in r] for r in rows], "right": list(right), "header": header})

    def csv(self, name: str, header: list[str], rows: list[list]):
        self.tables.setdefault(name, [header]).extend(rows)


def _macro(b: _Blocks, intel: dict):
    macro = intel.get("macro") or {}
    rows = {r["label"]: r for r in macro.get("rows") or []}
    years = sorted({h["year"] for r in rows.values() for h in r.get("history") or []})[-10:]
    cols = [(k, lab) for k, lab in _MACRO_COLUMNS if k in rows]
    b.h("Macroeconomic conditions", 2)
    if not cols or not years:
        b.p("No annual macroeconomic series are available for this country in the sources used.")
        return
    by = {k: {h["year"]: h["value"] for h in rows[k].get("history") or []} for k, _ in cols}
    table = [["Year"] + [lab for _, lab in cols]]
    for y in years:
        table.append([y] + [_num(by[k].get(y), 0 if k == "Official exchange rate" else 1) for k, _ in cols])
        for k, _ in cols:
            if by[k].get(y) is not None:
                b.csv("macro", ["indicator", "year", "value", "unit", "source"], [[rows[k]["label"], y, by[k][y], rows[k].get("unit"), macro.get("source")]])
    b.table(table, right=range(1, len(cols) + 1))
    b.p(f"Source: {macro.get('source')}, retrieved {macro.get('retrieved')}. Series are annual and the latest year is the latest the source has published.", note=True)

    outlook = intel.get("imf_outlook") or {}
    if outlook.get("rows"):
        yrs = outlook.get("years") or []
        b.p("IMF projections (World Economic Outlook)")
        b.table([["Indicator"] + [f"{y}{' (projection)' if outlook.get('projected_from') and str(y) >= str(outlook['projected_from']) else ''}" for y in yrs]]
                + [[r["label"]] + [_num((r.get("values") or {}).get(str(y)) if (r.get("values") or {}).get(str(y)) is not None else (r.get("values") or {}).get(y)) for y in yrs] for r in outlook["rows"]],
                right=range(1, len(yrs) + 1))
        for r in outlook["rows"]:
            for y in yrs:
                v = (r.get("values") or {}).get(str(y), (r.get("values") or {}).get(y))
                if v is not None:
                    b.csv("macro", ["indicator", "year", "value", "unit", "source"], [["IMF " + r["label"], y, v, "%", "IMF World Economic Outlook"]])


def _latest(b: _Blocks, current: dict):
    """Latest readings from the current-signals snapshot, leaving out values the snapshot flags as stale or inconsistent."""
    keep = {}
    for ob in (current or {}).get("observations") or []:
        if ob.get("inconsistent") or ob.get("value") is None:
            continue
        if ob.get("metric_key") in ("policy_rate_pct", "inflation_cpi_latest_yoy_pct") and ob.get("out_of_date"):
            continue
        keep.setdefault(ob["metric_key"], ob)
    names = {"inflation_cpi_latest_yoy_pct": "Consumer price inflation, year on year", "policy_rate_pct": "Policy rate",
             "official_exchange_rate_latest_lcu_per_usd": "Official exchange rate, local currency per US$",
             "fx_usd_daily": "Daily exchange rate, local currency per US$"}
    rows = [["Measure", "Value", "Period or date", "Source key as supplied"]]
    for k, lab in names.items():
        ob = keep.get(k)
        if ob:
            pct = k in ("inflation_cpi_latest_yoy_pct", "policy_rate_pct")
            rows.append([lab, _pc(ob["value"], 2) if pct else _num(ob["value"], 2), ob.get("as_of_period"), ob.get("source")])
            b.csv("latest", ["measure", "value", "unit", "period_or_date", "source_key_as_supplied"], [[lab, ob["value"], ob.get("unit"), ob.get("as_of_period"), ob.get("source")]])
    b.h("Latest readings", 2)
    if len(rows) == 1:
        b.p("No current readings are available for this country, or the source flags them as out of date.")
        return
    b.table(rows, right=(1,))
    b.p(f"Source: {(current or {}).get('source', 'Africa API')} country signals, generated {str((current or {}).get('generated_at') or 'n/a')[:10]}. "
        "Readings the source flags as out of date, and official rates that disagree with the daily rate by more than half, are left out. "
        "Policy rate dates are observation periods as supplied, not confirmed decision dates. These readings are not inputs to the risk score.", note=True)


def _debt(b: _Blocks, intel: dict):
    sd = intel.get("sovereign_debt") or {}
    b.h("External debt and government debt", 2)
    if sd.get("status") != "available":
        b.p("Sovereign debt data is not available for this country in the sources used.")
        return
    annual = {a["code"]: a for a in sd.get("annual") or []}
    dsv = annual.get("DT.TDS.DPPG.CD")
    if dsv:
        hist = [(h["period"], h["value"]) for h in dsv.get("history") or [] if h.get("value") is not None][-11:]
        rows = [["Year", f"{dsv['label']}", "Change on previous year"]]
        prev = None
        for y, v in hist:
            rows.append([y, _usd(v), _pc((v / prev - 1) * 100) if prev else "n/a"])
            prev = v
            b.csv("debt_service", ["year", "debt_service_ppg_external_usd"], [[y, v]])
        b.table(rows, right=(1, 2))
    stocks = [["Measure", "Latest value", "Period"]]
    for code, a in annual.items():
        if code != "DT.TDS.DPPG.CD" and a.get("latest"):
            stocks.append([a["label"], _usd(a["latest"]["value"]), a["latest"]["period"]])
    if len(stocks) > 1:
        b.table(stocks, right=(1,))
    imf = sd.get("imf_gross_debt")
    if imf:
        b.p(f"IMF {imf['label'].lower()}, {imf['unit']}: " + ", ".join(f"{y} {_pc(v)}" for y, v in sorted((imf.get("values") or {}).items()))
            + f" (projected from {imf.get('projected_from')}). Source: {imf.get('source')}.")
    q = sd.get("quarterly")
    if q:
        b.p(f"Central government debt by creditor, currency, instrument and maturity, {q['period']}, {q['unit']} ({q['basis']}). Total {_pc(q.get('total'))}.")
        for key, title in (("by_creditor", "By creditor"), ("by_currency", "By currency"), ("by_instrument", "By instrument"), ("by_maturity", "By maturity")):
            part = list((q.get(key) or {}).items()) if isinstance(q.get(key), dict) else list(q.get(key) or [])
            if part:
                b.table([[title, "% of GDP"]] + [[_label(k), _pc(v)] for k, v in part], right=(1,))
                for k, v in part:
                    b.csv("debt_split", ["period", "split", "item", "pct_gdp"], [[q["period"], key, k, v]])
        if q.get("note"):
            b.p(q["note"], note=True)
    elif sd.get("quarterly_reason"):
        b.p(sd["quarterly_reason"], note=True)
    for item in sd.get("not_covered") or []:
        b.p(f"Not covered: {item.get('item')}. {item.get('reason')}", note=True)


def _trade(b: _Blocks, intel: dict):
    t = intel.get("trade") or {}
    b.h("Goods trade as declared by the country", 2)
    if t.get("status") != "available":
        b.p(t.get("reason") or "Trade data is not available for this country.")
        return
    rows = [["Year", "Exports", "Imports", "Exports less imports"]]
    for r in (t.get("series") or [])[-8:]:
        rows.append([r["year"], _usd(r["exports"]), _usd(r["imports"]), _usd(r["exports"] - r["imports"])])
        b.csv("trade_series", ["year", "exports_usd", "imports_usd"], [[r["year"], r["exports"], r["imports"]]])
    b.table(rows, right=(1, 2, 3))
    for flow in ("exports", "imports"):
        part = (t.get("partners") or {}).get(flow) or []
        if part:
            b.table([[f"Top {flow[:-1]} partners, {t.get('latest_year')}", "Value", "Share of total"]]
                    + [[p["name"], _usd(p["value"]), _pc(p["share"] * 100)] for p in part[:8]], right=(1, 2))
            for p in part:
                b.csv("trade_partners", ["year", "flow", "partner", "value_usd", "share"], [[t.get("latest_year"), flow, p["name"], p["value"], p["share"]]])
        prod = (t.get("products") or {}).get(flow) or []
        if prod:
            b.table([[f"Top {flow[:-1]} commodity chapters, {t.get('latest_year')}", "Value", "Share of total"]]
                    + [[p["name"].split(";")[0], _usd(p["value"]), _pc(p["share"] * 100)] for p in prod[:8]], right=(1, 2))
            for p in prod:
                b.csv("trade_products", ["year", "flow", "chapter", "value_usd", "share"], [[t.get("latest_year"), flow, p["name"], p["value"], p["share"]]])
    b.p(f"{t.get('basis') or ''} Source: UN Comtrade, retrieved {t.get('retrieved')}.".strip(), note=True)


def _risk(b: _Blocks, risk: dict, intel: dict):
    b.h("Risk score and sensitivities", 2)
    b.p(RISK_NOTE)
    if risk.get("score") is None:
        b.p("No score: the country has no recent indicator data.")
        return
    b.p(f"Score <b>{risk['score']}</b> out of 100 ({risk['tier']}), component coverage {risk['coverage']:.0%}."
        + (" Partial score, no recent data for " + ", ".join(_label(m) for m in risk.get("missing_components") or []) + "." if risk.get("partial") else ""))
    b.table([["Component", "Weight", "Component risk (0 to 100)", "Formula"]]
            + [[_label(c["name"]), _pc(c["weight"] * 100, 0), _num(c.get("risk")), c.get("formula") or ""] for c in risk.get("components") or []], right=(1, 2))
    sc = intel.get("scenarios") or {}
    if sc.get("available") and sc.get("scenarios"):
        rows = [["Scenario", "What it repeats", "Input now", "Input in scenario", "Score", "Change"]]
        for s in sc["scenarios"]:
            rows.append([s["name"], s.get("evidence") or "", _num(s.get("now")), _num(s.get("after")), _num(s.get("score")), f"{s.get('score_change', 0):+.1f}"])
            b.csv("scenarios", ["scenario", "score", "score_change"], [[s["name"], s.get("score"), s.get("score_change")]])
        b.table(rows, right=(2, 3, 4, 5))
        b.p((sc.get("methodology") or "") + " Scenarios are sensitivities, not forecasts, and carry no probabilities.", note=True)


def _deals(b: _Blocks, screened: dict, deals_total: int):
    b.h("Private capital", 2)
    b.p(SCREEN_NOTE)
    kept, counted, excluded, flagged = screened["kept"], screened["counted"], screened["excluded"], screened["flagged"]
    total = sum(k["deal"].get("amount_usd") or 0 for k in counted)
    b.ul([f"{deals_total} deal {'record is' if deals_total == 1 else 'records are'} held for this country. {len(excluded)} excluded by rule, {len(flagged)} shown with a check flag, "
          f"and {len(counted)} with a stated amount, no flag and at least two sources.",
          f"Disclosed value across the {len(counted)} counted {'record' if len(counted) == 1 else 'records'}: {_usd(total) if counted else 'n/a'}. Amounts are as recorded, converted to US dollars at the time, and are not audited."])
    top = sorted(kept, key=lambda k: str(k["deal"].get("announced") or ""), reverse=True)[:15]
    if top:
        b.p("Most recent records that passed screening")
        rows = [["Announced", "Company", "Type", "Amount", "Headline", "Checks"]]
        for k in top:
            d = k["deal"]
            rows.append([str(d.get("announced") or "")[:10], d.get("target") or "n/a", _label(d.get("deal_type") or "unclassified"),
                         _usd(d.get("amount_usd")) if d.get("amount_usd") else "n/a", str(d.get("headline") or "")[:120], "; ".join(k["checks"]) or "none"])
        b.table(rows, right=(3,))
    for k in kept:
        d = k["deal"]
        b.csv("deals_screened", ["id", "announced", "company", "deal_type", "amount_usd", "headline", "checks", "counted"],
              [[d.get("id"), str(d.get("announced") or "")[:10], d.get("target"), d.get("deal_type"), d.get("amount_usd"), d.get("headline"), "; ".join(k["checks"]), k in counted]])
    if excluded:
        b.p("Records excluded by rule")
        b.table([["Announced", "Headline", "Reason"]] + [[str(e["deal"].get("announced") or "")[:10], str(e["deal"].get("headline") or "")[:120], e["reason"]] for e in excluded[:25]])
        for e in excluded:
            b.csv("deals_excluded", ["id", "announced", "headline", "reason"], [[e["deal"].get("id"), str(e["deal"].get("announced") or "")[:10], e["deal"].get("headline"), e["reason"]]])


def _limits(intel: dict, risk: dict, screened: dict) -> list[str]:
    out = []
    cov = intel.get("coverage") or {}
    if cov.get("missing_macro_indicators"):
        out.append("No recent figure from the sources for: " + ", ".join(_label(m) for m in cov["missing_macro_indicators"]) + ". They are shown as n/a, never estimated.")
    if (intel.get("trade") or {}).get("status") != "available":
        out.append("Trade data is not loaded for this country, so no trade section is shown.")
    sd = intel.get("sovereign_debt") or {}
    if not sd.get("quarterly"):
        out.append("No quarterly creditor, currency or maturity split is published for this country. Only annual debt series are shown.")
    if risk.get("partial"):
        out.append("The risk score is partial because some inputs have no recent data.")
    out.append("Health, education and other sector budgets, disease burden and donor disbursements are not covered. They need other sources.")
    out.append("Deal records come from the news sources the platform monitors. Coverage is better for English and French technology and business press than for local-language reporting.")
    out.append(SCREEN_NOTE)
    out.append(RISK_NOTE)
    return out


def build(country, intelligence: dict, risk: dict, deals: list[dict], current_signals: Optional[dict] = None,
          today: Optional[date] = None) -> dict:
    """Assemble the report for one country. `intelligence` is the block country_intelligence.build returns,
    `risk` is country_risk.assess, `deals` are the country's deal records, `current_signals` the Africa API snapshot."""
    today = today or date.today()
    b = _Blocks()
    title = f"{country.name}: public finance, trade and private capital context"
    screened = screen_deals(deals)
    macro_rows = {r["label"]: r for r in (intelligence.get("macro") or {}).get("rows") or []}

    b.h("Summary", 1)
    items = []
    if risk.get("score") is not None:
        items.append(f"<b>Macroeconomic and institutional risk score {risk['score']} out of 100 ({risk['tier']}).</b> It is a context measure, not a sector indicator.")
    g, i = macro_rows.get("Real GDP growth"), macro_rows.get("Consumer price inflation")
    if g and g.get("latest"):
        items.append(f"Real GDP growth was {_pc(g['latest']['value'])} in {g['latest']['year']}" + (f" and inflation {_pc(i['latest']['value'])} in {i['latest']['year']}." if i and i.get("latest") else "."))
    sd = intelligence.get("sovereign_debt") or {}
    dsv = next((a for a in sd.get("annual") or [] if a["code"] == "DT.TDS.DPPG.CD"), None)
    if dsv and dsv.get("latest") and dsv.get("history"):
        hist = [h for h in dsv["history"] if h.get("value")]
        base = next((h for h in hist if int(h["period"]) == int(dsv["latest"]["period"]) - 5), None)
        items.append(f"Debt service on public and publicly guaranteed external debt was {_usd(dsv['latest']['value'])} in {dsv['latest']['period']}"
                     + (f", against {_usd(base['value'])} in {base['period']} ({dsv['latest']['value'] / base['value']:.1f} times)." if base else "."))
    t = intelligence.get("trade") or {}
    if t.get("status") == "available" and (t.get("products") or {}).get("exports") and (t.get("partners") or {}).get("exports"):
        p0, c0 = t["products"]["exports"][0], t["partners"]["exports"][0]
        items.append(f"Top export chapter in {t['latest_year']}: {p0['name'].split(';')[0]} ({_pc(p0['share'] * 100)} of exports). Top export partner: {c0['name']} ({_pc(c0['share'] * 100)}).")
    if screened["counted"]:
        n = len(screened["counted"])
        items.append(f"{n} screened deal {'record' if n == 1 else 'records'} with a stated amount, no flag and at least two sources "
                     f"{'totals' if n == 1 else 'total'} {_usd(sum(k['deal'].get('amount_usd') or 0 for k in screened['counted']))}.")
    b.ul(items)

    b.h("Sources and coverage", 1)
    b.table([["Source", "Link"]] + [[s["name"], s.get("url") or ""] for s in intelligence.get("sources") or []])
    cov = intelligence.get("coverage") or {}
    if cov:
        b.p(f"Annual macro indicators available: {cov.get('macro_indicators_available')} of {cov.get('macro_indicators_expected')}. Availability is not completeness or accuracy.", note=True)

    b.h("Country data", 1)
    _macro(b, intelligence)
    _latest(b, current_signals or {})
    _debt(b, intelligence)
    _trade(b, intelligence)
    _risk(b, risk, intelligence)
    _deals(b, screened, len(deals))

    b.h("Limitations", 1)
    b.ul(_limits(intelligence, risk, screened))
    b.p(f"Generated {today.isoformat()} by Deal Intelligence from published sources. This is not investment advice.", note=True)
    return {"title": title, "country": {"iso2": country.iso2, "iso3": country.iso3, "name": country.name},
            "generated": today.isoformat(), "blocks": b.blocks, "tables": b.tables,
            "screening": {"kept": len(screened["kept"]), "counted": len(screened["counted"]), "flagged": len(screened["flagged"]), "excluded": len(screened["excluded"])}}
