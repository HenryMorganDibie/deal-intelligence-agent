"""
The financial model as an Excel workbook.

  Cover        what the model is, the answer, and the colour convention (blue on yellow = input, black = formula)
  Model        drivers and the three statements, every forecast cell a formula of the drivers and the prior year
  Valuation    WACC build, DCF with stub and mid-year timing, three terminal values, the equity bridge
  Historicals, Sensitivity, Scenarios, Monte Carlo, Comparables, LBO, Bank, Football field, Checks
               the platform's computed results, as values

Change a blue cell on Model or Valuation and the statements, free cash flow and value per share recalculate. The
analysis sheets are computed by Deal Intelligence for the inputs as exported. Diluted shares are a value (the treasury
stock method iterates on the price), as is the pre-tax cost of debt (from the synthetic rating, in the model currency).
"""
from __future__ import annotations

from typing import Any, Optional

from src.engines import financial_model as fm
from src.engines.xlsx_writer import Sheet, Workbook, col_letter

FIRST = 3          # column C: first forecast year; column B is the base year


def _cover(s: Sheet, m: dict, out: dict, V: dict) -> None:
    s.width(1, 46)
    s.width(2, 22)
    s.set(1, 1, f"{m['company'] or 'Company'}: financial model", "title")
    s.set(2, 1, f"Deal Intelligence · currency {m['currency'] or 'model units'} · valuation date {m['valuation_date']}", "note")
    s.set(4, 1, "Value per share (Valuation sheet, live)", "bold")
    s.set(4, 2, f"=Valuation!B{V['per_share']}", "dec_bold")
    s.set(5, 1, "Enterprise value")
    s.set(5, 2, f"=Valuation!B{V['ev']}", "num")
    s.set(6, 1, "Equity value")
    s.set(6, 2, f"=Valuation!B{V['equity']}", "num")
    s.set(7, 1, "WACC")
    s.set(7, 2, f"=Valuation!B{V['wacc']}", "pct")
    s.set(8, 1, "Terminal method")
    s.set(8, 2, f"=Valuation!B{V['method']}")
    r = 10
    s.set(r, 1, "Value per share by method (as exported)", "header")
    s.set(r, 2, None, "header")
    names = {"gordon": "Perpetuity growth", "value_driver": "Value driver (RONIC)", "exit_multiple": "Exit multiple"}
    for k, v in out["per_share_by_method"].items():
        r += 1
        s.set(r, 1, names[k])
        s.set(r, 2, v, "dec")
    if out["scenarios"]["weighted_per_share"] is not None:
        r += 1
        s.set(r, 1, "Probability-weighted scenarios")
        s.set(r, 2, out["scenarios"]["weighted_per_share"], "dec")
    r += 2
    for line in ("How to use: blue figures on yellow are inputs; black figures are formulas.",
                 "Change any input on Model or Valuation and the statements, free cash flow and value recalculate.",
                 "Sensitivity, Scenarios, Monte Carlo, Comparables, LBO and Checks are values computed by Deal Intelligence",
                 "for the inputs as exported; re-run the model on the platform after changing inputs to refresh them.",
                 "Interest is charged on opening balances, so the model has no circular references.",
                 "Diluted shares (treasury stock method) and the pre-tax cost of debt are entered as values."):
        s.set(r, 1, line, "note")
        r += 1


# ── Model sheet ───────────────────────────────────────────────────────────────

def _model_sheet(s: Sheet, m: dict) -> dict:
    n, base, d = m["years"], m["base"], m["drivers"]
    ob = fm.opening_balance_sheet(base)
    s.width(1, 44)
    for c in range(2, FIRST + n):
        s.width(c, 14)
    s.freeze = (4, 1)
    s.set(1, 1, f"{m['company'] or 'Company'}: three-statement model", "title")
    s.set(2, 1, f"Amounts in {m['currency'] or 'model currency'} units. Column B is the base year (actual).", "note")
    s.set(4, 1, "Fiscal year", "header")
    s.set(4, 2, base["year"], "header")
    for i in range(n):
        s.set(4, FIRST + i, base["year"] + i + 1, "header")
    R: dict[str, int] = {}
    r = 5

    def section(title: str) -> None:
        nonlocal r
        r += 1
        s.set(r, 1, title, "section")
        for c in range(2, FIRST + n):
            s.set(r, c, None, "section")
        r += 1

    def line(key: str, label: str, base_val: Any, fn, style: str = "num", base_style: Optional[str] = None) -> None:
        nonlocal r
        R[key] = r
        s.set(r, 1, label, "bold" if style.endswith("_bold") else "default")
        if base_val is not None:
            s.set(r, 2, base_val, base_style or style)
        for i in range(n):
            c = col_letter(FIRST + i)
            p = col_letter(FIRST + i - 1)
            v = fn(c, p, i)
            s.set(r, FIRST + i, v, style)
        r += 1

    def driver(key: str, label: str, values: list[float], style: str) -> None:
        line(key, label, None, lambda c, p, i: values[i], style)

    section("Drivers")
    driver("g", "Revenue growth", d["revenue_growth"], "pct_input")
    driver("gm", "Gross margin", d["gross_margin"], "pct_input")
    driver("opex_pct", "Operating costs (% of revenue)", d["opex_pct"], "pct_input")
    driver("da_pct", "D&A (% of revenue)", d["da_pct"], "pct_input")
    driver("capex_pct", "Capex (% of revenue)", d["capex_pct"], "pct_input")
    driver("dso", "Receivable days (on revenue)", d["dso"], "int_input")
    driver("dio", "Inventory days (on cost of sales; on revenue where there is none)", d["dio"], "int_input")
    driver("dpo", "Payable days (on cost of sales; on revenue where there is none)", d["dpo"], "int_input")
    driver("oca_pct", "Other current assets (% of revenue)", d["other_ca_pct"], "pct_input")
    driver("ocl_pct", "Other current liabilities (% of revenue)", d["other_cl_pct"], "pct_input")
    driver("tax_rate", "Effective tax rate", d["tax_rate"], "pct_input")
    driver("ir_debt", "Interest rate on opening debt", d["interest_rate_debt"], "pct_input")
    driver("ir_cash", "Interest rate on opening cash", d["interest_rate_cash"], "pct_input")
    driver("payout", "Dividend payout (% of profit)", d["payout_ratio"], "pct_input")
    driver("repay", "Scheduled debt repayment", d["debt_repayment"], "num_input")
    driver("new_debt", "New borrowing", d["new_debt"], "num_input")
    driver("min_cash_pct", "Minimum cash (% of revenue)", d["min_cash_pct"], "pct_input")
    driver("rev_rate", "Revolver interest rate", d["revolver_rate"], "pct_input")

    # Row numbers are fixed below before the formulas that refer forward are written.
    section("Income statement")
    rows_is = ["rev", "cogs", "gp", "opex", "ebitda", "da", "ebit", "int_exp", "int_inc", "ebt", "nol_open", "nol_used",
               "tax", "nol_close", "ni"]
    start_is = r
    for k_i, k in enumerate(rows_is):
        R[k] = start_is + k_i
    r_after_is = start_is + len(rows_is)
    # Balance sheet rows
    bs_start = r_after_is + 2
    rows_bs = ["cash", "ar", "inv", "oca", "ppe", "onca", "ta", "ap", "ocl", "debt", "revolver", "oncl", "tl", "eq",
               "tle", "check"]
    for k_i, k in enumerate(rows_bs):
        R[k] = bs_start + k_i
    cf_start = bs_start + len(rows_bs) + 2
    rows_cf = ["nwc", "dnwc", "capex", "div", "ddebt", "cfo", "cfi", "cash_pre", "min_cash", "draw", "repay_rev", "cff",
               "net_change"]
    for k_i, k in enumerate(rows_cf):
        R[k] = cf_start + k_i
    un_start = cf_start + len(rows_cf) + 2
    rows_un = ["nolu_open", "nolu_used", "op_tax", "nolu_close", "nopat", "fcff", "fcfe", "roic"]
    for k_i, k in enumerate(rows_un):
        R[k] = un_start + k_i

    def F(expr: str) -> Any:
        return lambda c, p, i: "=" + expr.format(c=c, p=p, **{k: v for k, v in R.items()})

    r = start_is
    line("rev", "Revenue", base["revenue"], F("{p}{rev}*(1+{c}{g})"), "num_bold", "num_input")
    line("cogs", "Cost of sales", base["cogs"], F("{c}{rev}*(1-{c}{gm})"), "num", "num_input")
    s.set(R["gp"], 2, f"=B{R['rev']}-B{R['cogs']}", "num_bold")
    line("gp", "Gross profit", None, F("{c}{rev}-{c}{cogs}"), "num_bold")
    line("opex", "Operating costs (excl. D&A)", base["opex"], F("{c}{rev}*{c}{opex_pct}"), "num", "num_input")
    s.set(R["ebitda"], 2, f"=B{R['gp']}-B{R['opex']}", "num_bold")
    line("ebitda", "EBITDA", None, F("{c}{gp}-{c}{opex}"), "num_bold")
    line("da", "Depreciation and amortisation", base["da"], F("{c}{rev}*{c}{da_pct}"), "num", "num_input")
    s.set(R["ebit"], 2, f"=B{R['ebitda']}-B{R['da']}", "num_bold")
    line("ebit", "EBIT", None, F("{c}{ebitda}-{c}{da}"), "num_bold")
    line("int_exp", "Interest expense", base["interest_expense"], F("{c}{ir_debt}*{p}{debt}+{c}{rev_rate}*{p}{revolver}"), "num", "num_input")
    line("int_inc", "Interest income", base["interest_income"], F("{c}{ir_cash}*{p}{cash}"), "num", "num_input")
    s.set(R["ebt"], 2, f"=B{R['ebit']}-B{R['int_exp']}+B{R['int_inc']}", "num_bold")
    line("ebt", "Profit before tax", None, F("{c}{ebit}-{c}{int_exp}+{c}{int_inc}"), "num_bold")
    line("nol_open", "Tax losses brought forward", None, F("{p}{nol_close}"), "num")
    line("nol_used", "Tax losses used", None, F("IF({c}{ebt}>0,MIN({c}{nol_open},{c}{ebt}),0)"), "num")
    line("tax", "Income tax", base["tax"], F("MAX({c}{ebt}-{c}{nol_used},0)*{c}{tax_rate}"), "num", "num_input")
    line("nol_close", "Tax losses carried forward", m["nol_opening"], F("{c}{nol_open}-{c}{nol_used}+MAX(-{c}{ebt},0)"), "num", "num_input")
    line("ni", "Net income", base["net_income"], F("{c}{ebt}-{c}{tax}"), "num_bold", "num_input")

    r = bs_start - 1
    s.set(r, 1, "Balance sheet", "section")
    for c in range(2, FIRST + n):
        s.set(r, c, None, "section")
    r = bs_start
    line("cash", "Cash", ob["cash"], F("{c}{cash_pre}+{c}{draw}-{c}{repay_rev}"), "num", "num_input")
    line("ar", "Receivables", ob["receivables"], F("{c}{rev}*{c}{dso}/365"), "num", "num_input")
    line("inv", "Inventory", ob["inventory"], F("IF($B${cogs}>0,{c}{cogs},{c}{rev})*{c}{dio}/365"), "num", "num_input")
    line("oca", "Other current assets", ob["other_current_assets"], F("{c}{rev}*{c}{oca_pct}"), "num", "num_input")
    line("ppe", "PP&E", ob["ppe"], F("{p}{ppe}+{c}{capex}-{c}{da}"), "num", "num_input")
    line("onca", "Other non-current assets", ob["other_noncurrent_assets"], F("{p}{onca}"), "num", "num_input")
    s.set(R["ta"], 2, f"=SUM(B{R['cash']}:B{R['onca']})", "num_bold")
    line("ta", "Total assets", None, F("SUM({c}{cash}:{c}{onca})"), "num_bold")
    line("ap", "Payables", ob["payables"], F("IF($B${cogs}>0,{c}{cogs},{c}{rev})*{c}{dpo}/365"), "num", "num_input")
    line("ocl", "Other current liabilities", ob["other_current_liabilities"], F("{c}{rev}*{c}{ocl_pct}"), "num", "num_input")
    line("debt", "Term debt", ob["debt"], F("MAX(0,{p}{debt}-{c}{repay}+{c}{new_debt})"), "num", "num_input")
    line("revolver", "Revolver", ob["revolver"], F("{p}{revolver}+{c}{draw}-{c}{repay_rev}"), "num", "num_input")
    line("oncl", "Other non-current liabilities", ob["other_noncurrent_liabilities"], F("{p}{oncl}"), "num", "num_input")
    s.set(R["tl"], 2, f"=SUM(B{R['ap']}:B{R['oncl']})", "num_bold")
    line("tl", "Total liabilities", None, F("SUM({c}{ap}:{c}{oncl})"), "num_bold")
    line("eq", "Shareholders' equity", ob["equity"], F("{p}{eq}+{c}{ni}-{c}{div}"), "num", "num_input")
    s.set(R["tle"], 2, f"=B{R['tl']}+B{R['eq']}", "num_bold")
    line("tle", "Total liabilities and equity", None, F("{c}{tl}+{c}{eq}"), "num_bold")
    s.set(R["check"], 2, f"=ROUND(B{R['ta']}-B{R['tle']},2)", "num")
    line("check", "Check: assets less liabilities and equity (0 = balanced)", None, F("ROUND({c}{ta}-{c}{tle},2)"), "num")

    r = cf_start - 1
    s.set(r, 1, "Cash flow", "section")
    for c in range(2, FIRST + n):
        s.set(r, c, None, "section")
    r = cf_start
    s.set(R["nwc"], 2, f"=B{R['ar']}+B{R['inv']}+B{R['oca']}-B{R['ap']}-B{R['ocl']}", "num")
    line("nwc", "Net working capital", None, F("{c}{ar}+{c}{inv}+{c}{oca}-{c}{ap}-{c}{ocl}"), "num")
    line("dnwc", "Increase in net working capital", None, F("{c}{nwc}-{p}{nwc}"), "num")
    line("capex", "Capital expenditure", base["capex"], F("{c}{rev}*{c}{capex_pct}"), "num", "num_input")
    line("div", "Dividends", base["dividends"], F("MAX({c}{ni},0)*{c}{payout}"), "num", "num_input")
    line("ddebt", "Net term-debt issued (repaid)", None, F("{c}{debt}-{p}{debt}"), "num")
    line("cfo", "Cash from operations", None, F("{c}{ni}+{c}{da}-{c}{dnwc}"), "num_bold")
    line("cfi", "Cash from investing", None, F("-{c}{capex}"), "num_bold")
    line("cash_pre", "Cash before revolver", None, F("{p}{cash}+{c}{cfo}+{c}{cfi}+{c}{ddebt}-{c}{div}"), "num")
    line("min_cash", "Minimum cash", None, F("{c}{rev}*{c}{min_cash_pct}"), "num")
    line("draw", "Revolver drawn", None, F("MAX(0,{c}{min_cash}-{c}{cash_pre})"), "num")
    line("repay_rev", "Revolver repaid", None, F("MIN({p}{revolver},MAX(0,{c}{cash_pre}-{c}{min_cash}))"), "num")
    line("cff", "Cash from financing", None, F("{c}{ddebt}+{c}{draw}-{c}{repay_rev}-{c}{div}"), "num_bold")
    line("net_change", "Net change in cash", None, F("{c}{cash}-{p}{cash}"), "num_bold")

    r = un_start - 1
    s.set(r, 1, "Free cash flow", "section")
    for c in range(2, FIRST + n):
        s.set(r, c, None, "section")
    r = un_start
    line("nolu_open", "Unlevered tax losses brought forward", None, F("{p}{nolu_close}"), "num")
    line("nolu_used", "Unlevered tax losses used", None, F("IF({c}{ebit}>0,MIN({c}{nolu_open},{c}{ebit}),0)"), "num")
    line("op_tax", "Operating taxes on EBIT (marginal rate)", None, lambda c, p, i: "OPTAX", "num")
    line("nolu_close", "Unlevered tax losses carried forward", m["nol_opening"],
         F("{c}{nolu_open}-{c}{nolu_used}+MAX(-{c}{ebit},0)"), "num", "num_input")
    line("nopat", "NOPAT", None, F("{c}{ebit}-{c}{op_tax}"), "num_bold")
    line("fcff", "Free cash flow to the firm (FCFF)", None, F("{c}{nopat}+{c}{da}-{c}{capex}-{c}{dnwc}"), "num_bold")
    line("fcfe", "Free cash flow to equity (FCFE)", None,
         F("{c}{ni}+{c}{da}-{c}{capex}-{c}{dnwc}+{c}{ddebt}+{c}{draw}-{c}{repay_rev}"), "num_bold")
    line("roic", "ROIC on opening invested capital", None,
         F("IFERROR({c}{nopat}/({p}{nwc}+{p}{ppe}+{p}{onca}-{p}{oncl}),0)"), "pct")
    return R


def _valuation_sheet(s: Sheet, m: dict, out: dict, R: dict) -> dict:
    c, t, b = m["capital"], m["terminal"], m["bridge"]
    w = out["cost_of_capital"]
    n = m["years"]
    last = col_letter(FIRST + n - 1)
    s.width(1, 46)
    s.width(2, 16)
    for col in range(FIRST, FIRST + n):
        s.width(col, 14)
    s.set(1, 1, f"{m['company'] or 'Company'}: valuation", "title")
    s.set(2, 1, "Discount rate, DCF and equity bridge. Blue on yellow = input.", "note")
    V: dict[str, int] = {}
    r = 4

    def head(title: str) -> None:
        nonlocal r
        r += 1
        s.set(r, 1, title, "section")
        s.set(r, 2, None, "section")
        r += 1

    def put(key: str, label: str, value: Any, style: str, note: str = "") -> None:
        nonlocal r
        V[key] = r
        s.set(r, 1, label)
        s.set(r, 2, value, style)
        if note:
            s.set(r, 3, note, "note")
        r += 1

    head("Cost of capital")
    put("rf", "Risk-free rate (US dollar)", c["risk_free"], "pct_input")
    put("erp", "Mature-market equity risk premium", c["erp"], "pct_input")
    put("crp", "Country risk premium", c["crp"], "pct_input")
    put("lambda", "Company exposure to country risk (lambda)", c["lambda"], "dec_input")
    put("beta_u", "Unlevered beta", c["unlevered_beta"], "dec_input")
    put("beta_ovr", "Levered beta override (leave blank to relever)", c["levered_beta"], "dec_input")
    put("size", "Size or specific-risk premium", c["size_premium"], "pct_input")
    put("w", "Target debt / (debt + equity)", c["target_debt_weight"], "pct_input")
    put("t_marg", "Marginal tax rate", c["marginal_tax"], "pct_input")
    rating = f"synthetic rating {w['synthetic_rating']}" if w.get("synthetic_rating") else "entered"
    put("kd", "Pre-tax cost of debt (model currency)", w["pretax_cost_of_debt"], "pct_input", rating)
    put("local", "Convert dollar rates to local currency (1 = yes)", 1 if c["basis"] == "local" else 0, "int_input")
    put("pi_l", "Local inflation", c["local_inflation"] or 0, "pct_input")
    put("pi_us", "US inflation", c["us_inflation"], "pct_input")
    put("wacc_ovr", "WACC override (leave blank to use the build)", c["wacc_override"], "pct_input")
    put("de", "Debt / equity", f"=B{V['w']}/(1-B{V['w']})", "pct")
    put("beta_l", "Levered beta", f"=IF(ISBLANK(B{V['beta_ovr']}),B{V['beta_u']}*(1+(1-B{V['t_marg']})*B{V['de']}),B{V['beta_ovr']})", "ratio")
    put("ke_usd", "Cost of equity (US dollar)", f"=B{V['rf']}+B{V['beta_l']}*B{V['erp']}+B{V['lambda']}*B{V['crp']}+B{V['size']}", "pct")
    put("ke", "Cost of equity (model currency)", f"=IF(B{V['local']}=1,(1+B{V['ke_usd']})*(1+B{V['pi_l']})/(1+B{V['pi_us']})-1,B{V['ke_usd']})", "pct_bold")
    put("kd_at", "After-tax cost of debt", f"=B{V['kd']}*(1-B{V['t_marg']})", "pct")
    put("wacc_c", "WACC (build)", f"=(1-B{V['w']})*B{V['ke']}+B{V['w']}*B{V['kd_at']}", "pct")
    put("wacc", "WACC used", f"=IF(ISBLANK(B{V['wacc_ovr']}),B{V['wacc_c']},B{V['wacc_ovr']})", "pct_bold")

    head("Terminal value and timing")
    put("g", "Terminal growth", t["growth"], "pct_input")
    put("ronic", "Return on new invested capital (value driver; blank = not used)", t["ronic"], "pct_input")
    put("mult", "Exit EV / EBITDA", t["exit_multiple"], "mult_input")
    put("method", "Terminal method (gordon, value_driver or exit_multiple)", t["method"], "text_input")
    put("stub", "Fraction of the first forecast year remaining at the valuation date", out["dcf"]["stub"], "dec_input")
    put("mid", "Mid-year discounting (1 = yes)", 1 if m["mid_year"] else 0, "int_input")

    r += 1
    s.set(r, 1, "Discounted cash flow", "section")
    for col in range(2, FIRST + n):
        s.set(r, col, None, "section")
    r += 1
    rows = ["year", "frac", "end", "time", "df", "cf", "pv"]
    for k_i, k in enumerate(rows):
        V["d_" + k] = r + k_i
    labels = {"year": "Fiscal year", "frac": "Fraction of year counted", "end": "Years to period end",
              "time": "Discount period", "df": "Discount factor", "cf": "FCFF counted", "pv": "Present value"}
    for k in rows:
        s.set(V["d_" + k], 1, labels[k], "header" if k == "year" else "default")
    s.set(V["d_year"], 2, None, "header")
    for i in range(n):
        col = col_letter(FIRST + i)
        prev = col_letter(FIRST + i - 1)
        s.set(V["d_year"], FIRST + i, f"=Model!{col}4", "header")
        s.set(V["d_frac"], FIRST + i, f"=$B${V['stub']}" if i == 0 else 1, "dec")
        s.set(V["d_end"], FIRST + i, f"=$B${V['stub']}" if i == 0 else f"={prev}{V['d_end']}+1", "dec")
        s.set(V["d_time"], FIRST + i, f"={col}{V['d_end']}-IF($B${V['mid']}=1,{col}{V['d_frac']}/2,0)", "dec")
        s.set(V["d_df"], FIRST + i, f"=1/(1+$B${V['wacc']})^{col}{V['d_time']}", "ratio")
        s.set(V["d_cf"], FIRST + i, f"=Model!{col}{R['fcff']}*{col}{V['d_frac']}", "num")
        s.set(V["d_pv"], FIRST + i, f"={col}{V['d_cf']}*{col}{V['d_df']}", "num")
    r = V["d_pv"] + 2
    fc, fe, fn_, nop = f"Model!{last}{R['fcff']}", f"Model!{last}{R['ebitda']}", f"Model!{last}{R['fcff']}", f"Model!{last}{R['nopat']}"
    g, wacc, ronic, mult = f"B{V['g']}", f"B{V['wacc']}", f"B{V['ronic']}", f"B{V['mult']}"
    put("pv_sum", "Present value of forecast FCFF", f"=SUM({col_letter(FIRST)}{V['d_pv']}:{last}{V['d_pv']})", "num_bold")
    put("perp_t", "Discount period for perpetuity values", f"={last}{V['d_end']}-IF(B{V['mid']}=1,0.5,0)", "dec")
    put("tv_g", "Terminal value: perpetuity growth", f"={fc}*(1+{g})/({wacc}-{g})", "num")
    put("tv_vd", "Terminal value: value driver", f'=IF(ISBLANK({ronic}),"",{nop}*(1+{g})*(1-{g}/{ronic})/({wacc}-{g}))', "num")
    put("tv_x", "Terminal value: exit multiple", f"={fe}*{mult}", "num")
    put("ev_g", "Enterprise value: perpetuity growth", f"=B{V['pv_sum']}+B{V['tv_g']}/(1+{wacc})^B{V['perp_t']}", "num")
    put("ev_vd", "Enterprise value: value driver", f'=IF(B{V["tv_vd"]}="","",B{V["pv_sum"]}+B{V["tv_vd"]}/(1+{wacc})^B{V["perp_t"]})', "num")
    put("ev_x", "Enterprise value: exit multiple", f"=B{V['pv_sum']}+B{V['tv_x']}/(1+{wacc})^{last}{V['d_end']}", "num")
    put("impl_mult", "Implied exit multiple (perpetuity value / final EBITDA)", f"=IFERROR(B{V['tv_g']}/{fe},0)", "mult")
    put("impl_g", "Implied perpetuity growth (from exit value)", f"=IFERROR((B{V['tv_x']}*{wacc}-{fn_})/(B{V['tv_x']}+{fn_}),0)", "pct")

    head("Equity bridge")
    put("ev", "Enterprise value (selected method)",
        f'=IF(B{V["method"]}="exit_multiple",B{V["ev_x"]},IF(B{V["method"]}="value_driver",B{V["ev_vd"]},B{V["ev_g"]}))', "num_bold")
    put("tv_share", "Terminal value share of enterprise value",
        f'=IFERROR(1-B{V["pv_sum"]}/B{V["ev"]},0)', "pct")
    put("cash", "Plus: cash", b["cash"], "num_input")
    put("inv", "Plus: non-operating investments", b["investments"], "num_input")
    put("debt", "Less: debt", b["debt"], "num_input")
    put("leases", "Less: lease liabilities", b["leases"], "num_input")
    put("mi", "Less: minority interest", b["minority_interest"], "num_input")
    put("pref", "Less: preferred equity", b["preferred"], "num_input")
    put("pens", "Less: pension deficit", b["pensions"], "num_input")
    put("equity", "Equity value",
        f"=B{V['ev']}+B{V['cash']}+B{V['inv']}-B{V['debt']}-B{V['leases']}-B{V['mi']}-B{V['pref']}-B{V['pens']}", "num_bold")
    shares = out["bridge"].get("diluted_shares") or b["shares_basic"]
    put("shares", "Diluted shares (treasury stock method, as exported)", shares, "num_input")
    # Withheld when claims exceed enterprise value, as the platform does: a negative value per share means nothing.
    put("per_share", "Value per share", f'=IF(B{V["equity"]}<=0,"n/a: claims exceed enterprise value",B{V["equity"]}/B{V["shares"]})', "dec_bold")
    put("price", "Share price", b["price"] or 0, "dec_input")
    put("upside", "Upside (downside) to price", f'=IF(AND(B{V["price"]}>0,ISNUMBER(B{V["per_share"]})),B{V["per_share"]}/B{V["price"]}-1,"")', "pct_bold")
    return V


def _fix_optax(model: Sheet, R: dict, V: dict) -> None:
    """Operating taxes on the Model sheet use the marginal rate on the Valuation sheet, whose row is known only once
    that sheet is laid out."""
    for (row, col), (v, st) in list(model.cells.items()):
        if v == "OPTAX":
            c = col_letter(col)
            model.cells[(row, col)] = (f"=MAX({c}{R['ebit']}-{c}{R['nolu_used']},0)*Valuation!$B${V['t_marg']}", st)


# ── Value sheets ──────────────────────────────────────────────────────────────

def _grid(s: Sheet, r: int, title: str, row_label: str, col_label: str, rows: list, cols: list, grid: list,
          row_fmt: str, col_fmt: str, cell_fmt: str = "dec") -> int:
    s.set(r, 1, title, "section")
    for c in range(2, 3 + len(cols)):
        s.set(r, c, None, "section")
    r += 1
    s.set(r, 1, f"{row_label} \\ {col_label}", "header")
    s.set(r, 2, None, "header")
    for j, v in enumerate(cols):
        s.set(r, 3 + j, v, "header" if col_fmt == "raw" else col_fmt)
    for i, rv in enumerate(rows):
        s.set(r + 1 + i, 2, rv, row_fmt)
        for j, v in enumerate(grid[i]):
            s.set(r + 1 + i, 3 + j, v, cell_fmt)
    return r + len(rows) + 3


def _historicals(s: Sheet, m: dict) -> None:
    """The historicals as entered, then the reconciliation as live formulas of those cells: the income statement
    against reported net income, and the balance sheet (on the lines given, or on the reported totals where the
    lines include a residual)."""
    s.width(1, 46)
    s.set(1, 1, "Historical financials as entered", "title")
    s.set(3, 1, "Fiscal year", "header")
    for j, h in enumerate(m["historicals"]):
        s.set(3, 2 + j, h["year"], "header")
        s.width(2 + j, 16)
    row = {}
    for i, k in enumerate(fm.HIST_KEYS):
        row[k] = 4 + i
        s.set(4 + i, 1, k.replace("_", " ").capitalize())
        for j, h in enumerate(m["historicals"]):
            s.set(4 + i, 2 + j, h[k], "num")
    r = 4 + len(fm.HIST_KEYS) + 1
    s.set(r, 1, "Reconciliation (live formulas)", "section")
    for j in range(len(m["historicals"])):
        s.set(r, 2 + j, None, "section")
    labels = ("Income statement: computed net income", "Income statement: reported less computed",
              "Income statement gap, % of revenue", "Balance sheet: total assets", "Balance sheet: claims",
              "Balance sheet gap, % of assets", "Balance sheet basis")
    for i, lab in enumerate(labels):
        s.set(r + 1 + i, 1, lab)
    for j, h in enumerate(m["historicals"]):
        c = col_letter(2 + j)
        ref = lambda k: f"{c}{row[k]}"  # noqa: E731
        s.set(r + 1, 2 + j, f"={ref('revenue')}-{ref('cogs')}-{ref('opex')}-{ref('da')}-{ref('interest_expense')}"
                            f"+{ref('interest_income')}-{ref('tax')}", "num")
        s.set(r + 2, 2 + j, f"={ref('net_income')}-{c}{r + 1}", "num")
        s.set(r + 3, 2 + j, f"=IF({ref('revenue')}=0,0,{c}{r + 2}/{ref('revenue')})", "pct")
        totals = m["hist_reported"].get(h["year"])
        if totals:
            s.set(r + 4, 2 + j, totals["total_assets"], "num_input")
            s.set(r + 5, 2 + j, totals["total_liabilities"] + totals["equity"] + totals.get("minority_interest", 0.0), "num_input")
            s.set(r + 7, 2 + j, "reported totals")
        else:
            s.set(r + 4, 2 + j, f"={ref('cash')}+{ref('receivables')}+{ref('inventory')}+{ref('other_current_assets')}"
                                f"+{ref('ppe')}+{ref('other_noncurrent_assets')}", "num")
            s.set(r + 5, 2 + j, f"={ref('payables')}+{ref('other_current_liabilities')}+{ref('debt')}+{ref('revolver')}"
                                f"+{ref('other_noncurrent_liabilities')}+{ref('equity')}", "num")
            s.set(r + 7, 2 + j, "lines given")
        s.set(r + 6, 2 + j, f"=IF({c}{r + 4}=0,0,({c}{r + 4}-{c}{r + 5})/{c}{r + 4})", "pct")


def _assumptions(s: Sheet, out: dict) -> None:
    reg = out["assumptions"]
    for c, w in ((1, 34), (2, 13), (3, 13), (4, 13), (5, 13), (6, 13), (7, 44), (8, 60)):
        s.width(c, w)
    s.set(1, 1, "Assumption register", "title")
    s.set(2, 1, "Each driver against the company's own record, with its basis and source.", "note")
    for j, h in enumerate(["Assumption", "Forecast yr 1", "Final year", "Company avg", "Low", "High", "Basis", "Source and detail"]):
        s.set(4, 1 + j, h, "header")
    for i, x in enumerate(reg["rows"]):
        r = 5 + i
        fmt = "dec" if x["kind"] in ("days", "x", "beta") else "pct"
        s.set(r, 1, x["label"] + ("  [outside the company's record]" if x.get("flag") else ""))
        for j, k in enumerate(("first", "last", "hist_avg", "hist_low", "hist_high")):
            s.set(r, 2 + j, x.get(k), fmt)
        s.set(r, 7, x["basis"])
        s.set(r, 8, ". ".join(t for t in (x.get("source"), x.get("detail")) if t))


def _peers(s: Sheet, pc: dict) -> dict:
    """Peers' betas unlevered at their own structure and EV multiples, as live formulas, with the set's medians."""
    heads = ["Peer", "Exchange", "Levered beta", "Market cap", "Debt", "Cash", "Minorities", "Tax rate", "EBITDA",
             "Revenue", "Debt / equity", "Unlevered beta", "Debt / capital", "EV", "EV/EBITDA", "EV/Sales"]
    s.width(1, 30)
    for c in range(2, len(heads) + 1):
        s.width(c, 13)
    s.set(1, 1, "Peer set: beta, capital structure and EV multiples", "title")
    s.set(2, 1, pc["note"], "note")
    for j, h in enumerate(heads):
        s.set(4, 1 + j, h, "header")
    first, rows = 5, pc["rows"]
    for i, p in enumerate(rows):
        r = first + i
        s.set(r, 1, p.get("name"))
        s.set(r, 2, f"{(p.get('exchange') or '').upper()} {p.get('symbol') or ''}".strip())
        for col, k, f in ((3, "levered_beta", "dec_input"), (4, "mcap", "num_input"), (5, "debt", "num_input"),
                          (6, "cash", "num_input"), (7, "minority_interest", "num_input"), (8, "tax_used", "pct_input"),
                          (9, "ebitda", "num_input"), (10, "revenue", "num_input")):
            s.set(r, col, p.get(k), f)
        s.set(r, 11, f'=IF(OR(D{r}="",E{r}="",D{r}=0),"",E{r}/D{r})', "dec")
        s.set(r, 12, f'=IF(OR(C{r}="",K{r}=""),"",C{r}/(1+(1-H{r})*K{r}))', "dec")
        s.set(r, 13, f'=IF(K{r}="","",E{r}/(E{r}+D{r}))', "pct")
        s.set(r, 14, f'=IF(OR(D{r}="",E{r}="",F{r}=""),"",D{r}+E{r}-F{r}+N(G{r}))', "num")
        s.set(r, 15, f'=IF(OR(N{r}="",N(I{r})<=0),"",N{r}/I{r})', "mult")
        s.set(r, 16, f'=IF(OR(N{r}="",N(J{r})<=0),"",N{r}/J{r})', "dec")
    last = first + max(len(rows), 1) - 1
    r = last + 2
    out = {}
    for lab, formula, f in (("Median unlevered beta", f"=MEDIAN(L{first}:L{last})", "dec"),
                            ("Unlevered beta, 25th percentile", f"=QUARTILE(L{first}:L{last},1)", "dec"),
                            ("Unlevered beta, 75th percentile", f"=QUARTILE(L{first}:L{last},3)", "dec"),
                            ("Median debt / capital", f"=MEDIAN(M{first}:M{last})", "pct"),
                            ("Median EV/EBITDA", f"=MEDIAN(O{first}:O{last})", "mult")):
        s.set(r, 1, lab, "bold")
        s.set(r, 2, formula, f)
        out[lab] = r
        r += 1
    return out


def _precedents(s: Sheet, pb: dict) -> None:
    heads = ["Date", "Target", "Buyer", "Country", "Price ($)", "Stake", "Value of 100% ($)", "Basis", "EV/EBITDA", "EV/Sales", "Record"]
    for c, w in enumerate((12, 30, 28, 9, 15, 9, 17, 34, 11, 11, 52), 1):
        s.width(c, w)
    s.set(1, 1, "Precedent transactions in the sector", "title")
    s.set(2, 1, pb["note"], "note")
    for j, h in enumerate(heads):
        s.set(4, 1 + j, h, "header")
    for i, d in enumerate(pb["deals"]):
        r = 5 + i
        s.set(r, 1, d.get("date"))
        s.set(r, 2, d.get("target"))
        s.set(r, 3, d.get("buyer"))
        s.set(r, 4, d.get("country"))
        s.set(r, 5, d.get("value_usd"), "num_input")
        stake = d.get("stake_pct")
        s.set(r, 6, (stake / 100 if stake and stake > 1 else stake), "pct_input")
        if (d.get("basis") or "").startswith("price over"):
            s.set(r, 7, f"=E{r}/F{r}", "num")
        else:
            s.set(r, 7, d.get("implied_value_usd"), "num_input")
        s.set(r, 8, d.get("basis"))
        s.set(r, 9, d.get("ev_ebitda"), "mult")
        s.set(r, 10, d.get("ev_sales"), "dec")
        s.set(r, 11, d.get("url"))
    r = 6 + len(pb["deals"])
    s.set(r, 1, "Median value of 100% ($)", "bold")
    s.set(r, 7, f"=IF(COUNT(G5:G{r - 2})=0,\"\",MEDIAN(G5:G{r - 2}))", "num_bold")
    if pb.get("model_ev_usd") is not None:
        s.set(r + 1, 1, "This model's enterprise value ($), as exported", "bold")
        s.set(r + 1, 7, pb["model_ev_usd"], "num")


def _debt_leases(s: Sheet, out: dict, n: int, first_year: int) -> None:
    """Repayments by tranche and the lease run-off, as live formulas of each tranche's amount, rate and term."""
    d, ls = out.get("debt_schedule"), out.get("leases")
    s.width(1, 44)
    for c in range(2, 6 + n):
        s.width(c, 13)
    s.set(1, 1, "Debt maturity and leases", "title")
    s.set(2, 1, "Repayments: bullet in the final year, or the amount over the term each year. Leases: straight-line principal over the remaining term, interest on the opening balance.", "note")
    heads = ["Tranche", "Amount", "Rate", "Years", "Straight-line (1) / bullet (0)"] + [str(first_year + i) for i in range(n)]
    for j, h in enumerate(heads):
        s.set(4, 1 + j, h, "header")
    r = 5
    if d:
        top = r
        for t in d["tranches"]:
            s.set(r, 1, t["name"])
            s.set(r, 2, t["amount"], "num_input")
            s.set(r, 3, t["rate"], "pct_input")
            s.set(r, 4, t["maturity_years"], "int_input")
            s.set(r, 5, 1 if t["amortisation"] == "straight" else 0, "int_input")
            for i in range(n):
                c = col_letter(6 + i)
                yr = i + 1
                s.set(r, 6 + i, f"=IF(E{r}=1,IF({yr}<=D{r},B{r}/D{r},0),IF({yr}=D{r},B{r},0))", "num")
            r += 1
        s.set(r, 1, "Total repayments", "bold")
        for i in range(n):
            c = col_letter(6 + i)
            s.set(r, 6 + i, f"=SUM({c}{top}:{c}{r - 1})", "num_bold")
        r += 2
    if ls:
        s.set(r, 1, "Lease liability", "section")
        s.set(r + 1, 1, "Balance at the base date")
        s.set(r + 1, 2, ls["balance"], "num_input")
        s.set(r + 2, 1, "Rate")
        s.set(r + 2, 2, ls["rate"], "pct_input")
        s.set(r + 3, 1, "Remaining term (years)")
        s.set(r + 3, 2, ls["years"], "int_input")
        b, rt, yrs = f"$B${r + 1}", f"$B${r + 2}", f"$B${r + 3}"
        for k, lab in enumerate(("Lease: opening", "Lease: interest", "Lease: principal", "Lease: closing")):
            s.set(r + 4 + k, 1, lab)
        for i in range(n):
            c, p = col_letter(6 + i), col_letter(5 + i)
            s.set(r + 4, 6 + i, f"={b}" if i == 0 else f"={p}{r + 7}", "num")
            s.set(r + 5, 6 + i, f"={c}{r + 4}*{rt}", "num")
            s.set(r + 6, 6 + i, f"=MIN({c}{r + 4},{b}/{yrs})", "num")
            s.set(r + 7, 6 + i, f"={c}{r + 4}-{c}{r + 6}", "num")


def _validation(s: Sheet, v: dict) -> None:
    for c, w in enumerate((14, 8, 18, 18, 12, 18, 14), 1):
        s.width(c, w)
    s.set(1, 1, "Validation: the forecasting method on the company's own years", "title")
    s.set(2, 1, v["method"], "note")
    for j, h in enumerate(["Line", "Year", "Forecast", "Actual", "Error", "Repeating last year", "Absolute error"]):
        s.set(4, 1 + j, h, "header")
    n = len(v["rows"])
    for i, x in enumerate(v["rows"]):
        r = 5 + i
        s.set(r, 1, x["metric"])
        s.set(r, 2, x["year"], "int")
        s.set(r, 3, x["forecast"], "num")
        s.set(r, 4, x["actual"], "num")
        s.set(r, 5, f"=C{r}/D{r}-1", "pct")
        s.set(r, 6, x["naive_error"], "pct")
        s.set(r, 7, f"=ABS(E{r})", "pct")
    r = 6 + n
    for metric in v["summary"]:
        s.set(r, 1, f"Mean absolute error: {metric}", "bold")
        s.set(r, 7, f'=AVERAGEIF(A5:A{4 + n},"{metric}",G5:G{4 + n})', "pct_bold")
        r += 1


def _sensitivity(s: Sheet, out: dict) -> None:
    se = out["sensitivities"]
    s.width(1, 34)
    s.width(2, 12)
    for c in range(3, 8):
        s.width(c, 12)
    s.set(1, 1, "Sensitivity of value per share", "title")
    r = 3
    r = _grid(s, r, "WACC (rows) by terminal growth (columns)", "WACC", "g", se["wacc"], se["growth"],
              se["wacc_by_growth"], "pct", "pct")
    r = _grid(s, r, "WACC (rows) by exit EV/EBITDA (columns)", "WACC", "Exit multiple", se["wacc"], se["exit_multiple"],
              se["wacc_by_exit_multiple"], "pct", "mult")
    _grid(s, r, "Revenue growth shift (rows) by gross margin shift (columns)", "Growth shift", "Margin shift",
          se["growth_shift"], se["margin_shift"], se["growth_by_margin"], "pct", "pct")


def _scenarios(s: Sheet, out: dict) -> None:
    sc = out["scenarios"]
    s.width(1, 18)
    for c in range(2, 9):
        s.width(c, 15)
    s.set(1, 1, "Scenarios", "title")
    heads = ["Scenario", "Probability", "Growth shift", "Margin shift", "WACC shift", "WACC", "Enterprise value", "Value per share"]
    for j, h in enumerate(heads):
        s.set(3, 1 + j, h, "header")
    for i, row in enumerate(sc["rows"]):
        vals = [row["name"], row["probability"], row["growth_shift"], row["margin_shift"], row["wacc_shift"], row["wacc"],
                row["enterprise_value"], row["per_share"]]
        fmts = ["default", "pct", "pct", "pct", "pct", "pct", "num", "dec"]
        for j, (v, f) in enumerate(zip(vals, fmts)):
            s.set(4 + i, 1 + j, v, f)
    r = 5 + len(sc["rows"])
    s.set(r, 1, "Probability-weighted value per share", "bold")
    s.set(r, 8, sc["weighted_per_share"], "dec_bold")


def _monte_carlo(s: Sheet, out: dict) -> None:
    mc = out["monte_carlo"]
    s.width(1, 40)
    s.width(2, 16)
    s.set(1, 1, "Monte Carlo simulation", "title")
    sp = mc["spec"]
    s.set(2, 1, f"{mc['valid']} valid runs of {mc['runs']}; growth sd {sp['growth_sd']:.1%}, margin sd {sp['margin_sd']:.1%}, "
                f"WACC sd {sp['wacc_sd']:.1%}, terminal growth sd {sp['terminal_sd']:.2%}; seed {sp['seed']}; "
                f"{'independent shocks' if sp.get('independent') else 'correlated shocks (growth and margin ' + format(sp['correlation']['growth_margin'], '+.2f') + ', growth and WACC ' + format(sp['correlation']['growth_wacc'], '+.2f') + ')'}", "note")
    r = 4
    for k, v in (("Mean", mc["mean"]), ("Standard deviation", mc["sd"])):
        s.set(r, 1, k)
        s.set(r, 2, v, "dec")
        r += 1
    for q, v in mc["percentiles"].items():
        s.set(r, 1, f"{q}th percentile")
        s.set(r, 2, v, "dec")
        r += 1
    if mc.get("probability_above_price") is not None:
        s.set(r, 1, "Probability value exceeds the share price", "bold")
        s.set(r, 2, mc["probability_above_price"], "pct_bold")
        r += 1
    r += 1
    s.set(r, 1, "Distribution: bin from", "header")
    s.set(r, 2, "Runs", "header")
    h = mc["histogram"]
    for i, cnt in enumerate(h["counts"]):
        s.set(r + 1 + i, 1, h["start"] + i * h["width"], "dec")
        s.set(r + 1 + i, 2, cnt, "int")


def _comparables(s: Sheet, out: dict) -> None:
    rel = out["relative"]
    s.width(1, 38)
    for c in range(2, 9):
        s.width(c, 13)
    s.set(1, 1, "Trading comparables and precedent transactions", "title")
    r = 3
    names = {"ev_ebitda": "EV/EBITDA", "ev_sales": "EV/Sales", "pe": "P/E", "pb": "P/B"}
    for title, rows in (("Trading comparables", rel["comps"]), ("Precedent transactions", rel["precedents"])):
        if not rows:
            continue
        s.set(r, 1, title, "section")
        for c in range(2, 9):
            s.set(r, c, None, "section")
        r += 1
        for j, h in enumerate(["Multiple", "Peers", "25th pct", "Median", "75th pct", "Value/share low", "Median", "High"]):
            s.set(r, 1 + j, h, "header")
        r += 1
        for row in rows:
            vals = [names[row["multiple"]], row["peers"], row["low"], row["median"], row["high"], row["per_share_low"],
                    row["per_share_median"], row["per_share_high"]]
            for j, (v, f) in enumerate(zip(vals, ["default", "int", "mult", "mult", "mult", "dec", "dec", "dec"])):
                s.set(r, 1 + j, v, f)
            r += 1
        r += 1
    for title, peers, keys in (("Peer set", rel["peers"], ("ev_ebitda", "ev_sales", "pe", "pb")),
                               ("Transactions", rel["transactions"], ("ev_ebitda", "ev_sales"))):
        if not peers:
            continue
        s.set(r, 1, title, "header")
        for j, k in enumerate(keys):
            s.set(r, 2 + j, names[k], "header")
        r += 1
        for p in peers:
            s.set(r, 1, p["name"])
            for j, k in enumerate(keys):
                s.set(r, 2 + j, p.get(k), "mult")
            r += 1
        r += 1


def _lbo(s: Sheet, out: dict) -> None:
    L = out["lbo"]
    s.width(1, 36)
    for c in range(2, 12):
        s.width(c, 13)
    s.set(1, 1, "LBO returns", "title")
    sp = L["spec"]
    items = [("Entry EBITDA", L["ebitda_entry"], "num"), ("Entry EV / EBITDA", sp["entry_multiple"], "mult"),
             ("Entry enterprise value", L["entry_ev"], "num"), ("Transaction fees", L["fees"], "num"),
             ("Debt raised (x EBITDA)", sp["leverage"], "mult"), ("Debt raised", L["entry_debt"], "num"),
             ("Sponsor equity", L["entry_equity"], "num_bold"), ("Interest rate", sp["interest_rate"], "pct"),
             ("Cash sweep", sp["sweep"], "pct"), ("Holding period (years)", sp["hold_years"], "int"),
             ("Exit EV / EBITDA", sp["exit_multiple"], "mult"), ("Exit enterprise value", L["exit_ev"], "num"),
             ("Debt at exit", L["exit_debt"], "num"), ("Cash at exit", L["exit_cash"], "num"), ("Equity at exit", L["exit_equity"], "num_bold"),
             ("Money multiple (MOIC)", L["moic"], "mult"), ("IRR", L["irr"], "pct_bold")]
    for i, (k, v, f) in enumerate(items):
        s.set(3 + i, 1, k, "bold" if f.endswith("bold") else "default")
        s.set(3 + i, 2, v, f)
    r = 4 + len(items)
    for j, h in enumerate(["Year", "EBITDA", "Interest", "Levered FCF", "Debt", "Cash", "Debt/EBITDA", "EBITDA/interest"]):
        s.set(r, 1 + j, h, "header")
    for i, y in enumerate(L["schedule"]):
        for j, (k, f) in enumerate((("year", "int"), ("ebitda", "num"), ("interest", "num"), ("levered_fcf", "num"),
                                    ("debt", "num"), ("cash", "num"), ("debt_to_ebitda", "mult"), ("interest_cover", "mult"))):
            s.set(r + 1 + i, 1 + j, y[k], f)
    _grid(s, r + len(L["schedule"]) + 3, "IRR: entry multiple (rows) by exit multiple (columns)", "Entry", "Exit",
          L["entry_multiples"], L["exit_multiples"], L["irr_grid"], "mult", "mult", "pct")


def _bank(s: Sheet, out: dict) -> None:
    B = out["bank"]
    s.width(1, 38)
    for c in range(2, 9):
        s.width(c, 14)
    s.set(1, 1, "Banks and insurers: excess return and dividend discount", "title")
    for j, h in enumerate(["Year", "Opening book", "ROE", "Net income", "Dividends", "Excess return", "Discount factor"]):
        s.set(3, 1 + j, h, "header")
    for i, y in enumerate(B["rows"]):
        for j, (k, f) in enumerate((("year", "int"), ("opening_book", "num"), ("roe", "pct"), ("net_income", "num"),
                                    ("dividends", "num"), ("excess_return", "num"), ("discount_factor", "ratio"))):
            s.set(4 + i, 1 + j, y[k], f)
    r = 5 + len(B["rows"])
    for k, v, f in (("Cost of equity", B["cost_of_equity"], "pct"), ("Terminal growth", B["growth"], "pct"),
                    ("Equity value: excess return", B["equity_value_excess_return"], "num_bold"),
                    ("Value per share: excess return", B["per_share_excess_return"], "dec_bold"),
                    ("Equity value: dividend discount", B["equity_value_ddm"], "num"),
                    ("Value per share: dividend discount", B["per_share_ddm"], "dec"),
                    ("Justified price / book", B["justified_pb"], "mult"), ("Implied price / book", B["implied_pb"], "mult")):
        s.set(r, 1, k, "bold" if f.endswith("bold") else "default")
        s.set(r, 2, v, f)
        r += 1


def _football(s: Sheet, out: dict) -> None:
    s.width(1, 56)
    for c in (2, 3, 4):
        s.width(c, 14)
    s.set(1, 1, "Football field: value per share by method", "title")
    for j, h in enumerate(["Method", "Low", "Mid", "High"]):
        s.set(3, 1 + j, h, "header")
    for i, row in enumerate(out["football_field"]):
        s.set(4 + i, 1, row["label"])
        s.set(4 + i, 2, row["low"], "dec")
        s.set(4 + i, 3, row["mid"], "dec")
        s.set(4 + i, 4, row["high"], "dec")


def _checks(s: Sheet, out: dict) -> None:
    s.width(1, 52)
    s.width(2, 10)
    s.width(3, 90)
    s.set(1, 1, "Model checks", "title")
    for j, h in enumerate(["Check", "Result", "Detail"]):
        s.set(3, 1 + j, h, "header")
    for i, ck in enumerate(out["checks"]):
        s.set(4 + i, 1, ck["name"])
        s.set(4 + i, 2, "Pass" if ck["passed"] else ("Warning" if ck["severity"] == "warning" else "Fail"),
              "bold" if not ck["passed"] else "default")
        s.set(4 + i, 3, ck["detail"])


def build_workbook(raw: dict) -> bytes:
    """The model as .xlsx bytes."""
    m = fm.normalise(raw)
    out = fm.build(raw)
    wb = Workbook()
    cover = wb.add("Cover")
    model = wb.add("Model")
    val = wb.add("Valuation")
    R = _model_sheet(model, m)
    V = _valuation_sheet(val, m, out, R)
    _fix_optax(model, R, V)
    _cover(cover, m, out, V)
    _historicals(wb.add("Historicals"), m)
    if out.get("assumptions") and out["assumptions"]["rows"]:
        _assumptions(wb.add("Assumptions"), out)
    if out.get("peer_capital") and out["peer_capital"]["rows"]:
        _peers(wb.add("Peers"), out["peer_capital"])
    if out.get("precedent_benchmark") and out["precedent_benchmark"]["deals"]:
        _precedents(wb.add("Precedents"), out["precedent_benchmark"])
    if out.get("debt_schedule") or out.get("leases"):
        _debt_leases(wb.add("Debt and leases"), out, m["years"], m["base"]["year"] + 1)
    if out.get("validation") and out["validation"]["rows"]:
        _validation(wb.add("Validation"), out["validation"])
    _sensitivity(wb.add("Sensitivity"), out)
    _scenarios(wb.add("Scenarios"), out)
    if out.get("monte_carlo") and out["monte_carlo"].get("percentiles"):
        _monte_carlo(wb.add("Monte Carlo"), out)
    if out["relative"]["comps"] or out["relative"]["precedents"]:
        _comparables(wb.add("Comparables"), out)
    if out.get("lbo") and not out["lbo"].get("error"):
        _lbo(wb.add("LBO"), out)
    if out.get("bank") and not out["bank"].get("error"):
        _bank(wb.add("Bank"), out)
    _football(wb.add("Football field"), out)
    _checks(wb.add("Checks"), out)
    return wb.to_bytes()
