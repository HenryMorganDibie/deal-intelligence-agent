/** The financial model's inputs and outputs as the API (/api/valuation/model) takes and returns them. Rates are
 * decimals (0.18 = 18%); amounts are in the model currency's units. */

export type DriverKey =
  | "revenue_growth" | "gross_margin" | "opex_pct" | "da_pct" | "capex_pct" | "dso" | "dio" | "dpo"
  | "other_ca_pct" | "other_cl_pct" | "tax_rate" | "interest_rate_debt" | "interest_rate_cash" | "payout_ratio"
  | "debt_repayment" | "new_debt" | "min_cash_pct" | "revolver_rate";

export type HistKey =
  | "revenue" | "cogs" | "opex" | "da" | "interest_expense" | "interest_income" | "tax" | "net_income" | "cash"
  | "receivables" | "inventory" | "other_current_assets" | "ppe" | "other_noncurrent_assets" | "payables"
  | "other_current_liabilities" | "debt" | "revolver" | "other_noncurrent_liabilities" | "equity" | "capex" | "dividends";

export type HistYear = { year: number } & Partial<Record<HistKey, number>>;
export type Multiples = { name: string; ev_ebitda?: number | null; ev_sales?: number | null; pe?: number | null; pb?: number | null };
export type ScenarioInput = { name: string; probability: number; growth_shift: number; margin_shift: number; wacc_shift: number };

export type CorrelationKey = "growth_margin" | "growth_wacc" | "margin_wacc" | "growth_terminal" | "margin_terminal" | "wacc_terminal";
/** The correlations between the simulation's shocks. A few annual observations cannot estimate them, so they are stated
 * judgements, and every one can be edited. They mirror DEFAULT_CORRELATION in the engine. */
export const DEFAULT_CORRELATION: Record<CorrelationKey, number> = {
  growth_margin: 0.4, growth_wacc: -0.3, margin_wacc: -0.2, growth_terminal: 0.3, margin_terminal: 0.1, wacc_terminal: 0.4,
};
export const CORRELATION_LABELS: [CorrelationKey, string][] = [
  ["growth_margin", "Growth and margin"], ["growth_wacc", "Growth and WACC"], ["margin_wacc", "Margin and WACC"],
  ["growth_terminal", "Growth and terminal growth"], ["margin_terminal", "Margin and terminal growth"], ["wacc_terminal", "WACC and terminal growth"],
];

export type ModelInputs = {
  company: string;
  currency: string;
  sector?: string;
  years: number;
  valuation_date: string;
  base_period_end: string;
  mid_year: boolean;
  historicals: HistYear[];
  drivers: Partial<Record<DriverKey, number[]>> & { nol_opening?: number };
  capital: {
    basis: "usd" | "local"; risk_free: number; erp: number; crp: number; lambda: number; unlevered_beta: number;
    levered_beta?: number | null; size_premium?: number; target_debt_weight: number; marginal_tax: number;
    pretax_cost_of_debt?: number | null; country_default_spread: number; local_inflation?: number | null;
    us_inflation: number; wacc_override?: number | null;
  };
  terminal: { method: "gordon" | "value_driver" | "exit_multiple"; growth: number; ronic?: number | null; exit_multiple: number };
  bridge: {
    shares_basic: number | null; price?: number | null; cash?: number | null; debt?: number | null; investments?: number;
    leases?: number; minority_interest?: number; preferred?: number; pensions?: number;
    options?: { count: number; strike: number }[];
  };
  scenarios: ScenarioInput[];
  monte_carlo: { runs: number; seed: number; growth_sd: number; margin_sd: number; wacc_sd: number; terminal_sd: number;
    correlation: Record<CorrelationKey, number>; independent: boolean };
  comps: Multiples[];
  precedents: Multiples[];
  /** Where each assumption came from (seeded models fill this; the register shows it). */
  assumptions?: Record<string, { basis?: string; source?: string; detail?: string }>;
  /** Peers with measured betas, capital structures and EV multiples, from the seed. */
  capital_peers?: PeerRow[];
  /** Precedent transactions in the sector, from the deal record. */
  precedent_deals?: PrecedentDeal[];
  /** Historical lines the seed estimated (by year), and the totals the statements reported. */
  historicals_estimated?: Record<string, string[]>;
  historicals_reported?: Record<string, Record<string, number>>;
  /** Debt by tranche: sets the yearly repayments and the interest rate. */
  debt_schedule?: { tranches: Tranche[] } | null;
  /** The IFRS 16 lease liability and its run-off. */
  leases?: { balance: number; rate: number; years: number; basis?: string } | null;
  /** The last twelve months, where an interim report or a trailing series gives them. */
  ltm?: { period_end: string; items: Record<string, number>; basis?: string; source?: string } | null;
  /** Units of the model currency per US dollar, for the precedent benchmark. */
  usd_rate?: number | null;
  lbo?: { enabled: boolean; entry_multiple: number; exit_multiple: number; leverage: number; interest_rate: number; hold_years: number; fees_pct: number; sweep: number } | null;
  bank?: { enabled: boolean; book_equity: number; roe: number[]; payout: number[]; cost_of_equity?: number | null; growth?: number } | null;
};

type Num = number | null;
export type Tranche = { name: string; amount: number; rate: number; maturity_years: number; amortisation: "bullet" | "straight"; basis?: string };
export type PeerRow = {
  name: string; exchange?: string; symbol?: string; mcap?: number; debt?: number; cash?: number; ev?: number; ebitda?: number;
  revenue?: number; ev_ebitda?: number; ev_sales?: number; pe?: number; pb?: number; levered_beta?: number; raw_beta?: number;
  beta_r2?: number; beta_weeks?: number; zero_weeks?: number; beta_note?: string; tax_rate?: number; period?: string; source?: string;
  debt_to_equity?: Num; debt_weight?: Num; unlevered_beta?: Num;
};
export type PrecedentDeal = {
  target?: string; buyer?: string; seller?: string; date?: string; country?: string; record?: string; url?: string;
  value_usd?: number; stake_pct?: number; implied_value_usd?: number; basis?: string; ev_ebitda?: number; ev_sales?: number;
};
export type RegisterRow = {
  key: string; label: string; kind: "pct" | "days" | "x" | "beta"; first: Num; last: Num; hist_avg: Num; hist_low: Num; hist_high: Num;
  hist_years: number[]; basis: string; source?: string | null; detail?: string | null; flag?: string | null;
};
export type ReviewYear = {
  year: number; provided: number; of: number; missing: string[]; income_gap?: number; income_gap_pct?: Num;
  total_assets?: number; balance_gap?: number; balance_gap_pct?: Num; balance_basis?: string;
  cash_change?: number; cash_explained?: number; cash_unexplained?: number; cash_unexplained_pct?: Num;
};
export type ProjYear = Record<string, Num> & { year: number };
export type Check = { name: string; passed: boolean; detail: string; severity: "ok" | "warning" | "error" };
export type ModelOutput = {
  company: string; currency: string; years: number; valuation_date: string; base_year: number;
  historicals: HistYear[];
  projection: { opening: Record<string, Num>; years: ProjYear[] };
  cost_of_capital: Record<string, Num | string | boolean> & { wacc: number; synthetic_rating: string | null };
  dcf: {
    rows: { year: number; fraction: number; time: number; discount_factor: number; fcff: number; pv: number }[];
    stub: number; pv_forecast: number; terminal_values: Record<string, Num>; pv_terminal: Record<string, Num>;
    enterprise_values: Record<string, Num>; method: string; enterprise_value: Num; terminal_share: Num;
    implied_exit_multiple: Num; implied_perpetuity_growth: Num; terminal_growth: number; exit_multiple: number; wacc: number;
  };
  bridge: Record<string, Num | string | undefined> & { per_share?: Num; equity_value?: Num; enterprise_value?: Num; upside?: Num; price?: Num; diluted_shares?: Num; note?: string };
  per_share_by_method: Record<"gordon" | "value_driver" | "exit_multiple", Num>;
  sensitivities: {
    wacc: number[]; growth: number[]; exit_multiple: number[]; growth_shift: number[]; margin_shift: number[];
    wacc_by_growth: Num[][]; wacc_by_exit_multiple: Num[][]; growth_by_margin: Num[][]; perpetuity_method: string;
  };
  scenarios: { rows: (ScenarioInput & { wacc: Num; enterprise_value: Num; per_share: Num; revenue_final: Num; ebitda_margin_final: Num })[]; probability_total: number; weighted_per_share: Num };
  monte_carlo: null | { runs: number; valid: number; failed: number; mean?: number; sd?: number; percentiles?: Record<string, number>;
    correlated?: boolean; comparison?: null | { label: string; mean: number; sd: number; p5: number; p50: number; p95: number };
    probability_above_price?: Num; histogram?: { start: number; width: number; counts: number[] } };
  relative: {
    net_claims: number; metric_basis?: string;
    comps: RelRow[]; precedents: RelRow[]; peers: Multiples[]; transactions: Multiples[];
  };
  lbo: null | { error?: string; entry_ev: number; fees: number; entry_debt: number; entry_equity: number; exit_ev: number; exit_debt: number; exit_cash: number;
    exit_equity: number; moic: Num; irr: Num; ebitda_entry: number; entry_multiples: number[]; exit_multiples: number[]; irr_grid: Num[][];
    schedule: { year: number; ebitda: number; interest: number; levered_fcf: number; debt: number; debt_to_ebitda: Num; interest_cover: Num }[] };
  bank: null | { error?: string; cost_of_equity: number; growth: number; per_share_excess_return: number; per_share_ddm: number;
    equity_value_excess_return: number; equity_value_ddm: number; justified_pb: number; implied_pb: number;
    rows: { year: number; opening_book: number; roe: number; net_income: number; dividends: number; excess_return: number }[] };
  checks: Check[];
  /** Analyses the account's plan does not include (Free): monte_carlo, lbo, bank. */
  locked?: string[];
  football_field: { label: string; low: number; high: number; mid: Num }[];
  debt_schedule?: null | { tranches: (Tranche & { repayments: number[]; interest: number[]; beyond_horizon: number })[];
    repayment: number[]; rate: number[]; opening: number[]; total: number; beyond_horizon: number };
  leases?: null | { balance: number; rate: number; years: number; basis?: string; beyond_horizon: number;
    rows: { year: number; opening: number; interest: number; principal: number; closing: number }[] };
  ltm?: null | { period_end: string; items: Record<string, number>; basis?: string; source?: string };
  historical_review?: { years: ReviewYear[]; completeness: number; issues: string[]; income_ties: boolean; balance_ties: boolean;
    income_tested: number; balance_tested: number; note: string };
  assumptions?: { rows: RegisterRow[]; outside_range: string[]; placeholders: string[] };
  peer_capital?: null | { rows: PeerRow[]; betas: number; median_unlevered_beta: Num; q1_unlevered_beta: Num; q3_unlevered_beta: Num;
    median_debt_weight: Num; structures: number; note: string };
  precedent_benchmark?: null | { deals: PrecedentDeal[]; valued: number; median_implied_usd: Num; q1_implied_usd: Num; q3_implied_usd: Num;
    model_ev_usd: Num; model_rank: Num; with_multiples: number; note: string };
  validation?: null | { rows: { year: number; metric: string; forecast: number; actual: number; error: number; naive_error: number }[];
    summary: Record<string, { mape: number; naive_mape: number; n: number }>; method: string };
};
export type RelRow = { multiple: "ev_ebitda" | "ev_sales" | "pe" | "pb"; peers: number; low: number; median: number; high: number;
  per_share_low: Num; per_share_median: Num; per_share_high: Num };

export const MULTIPLE_NAMES: Record<string, string> = { ev_ebitda: "EV/EBITDA", ev_sales: "EV/Sales", pe: "P/E", pb: "P/B" };

export const DRIVERS: { key: DriverKey; label: string; kind: "pct" | "days" | "amount" }[] = [
  { key: "revenue_growth", label: "Revenue growth", kind: "pct" },
  { key: "gross_margin", label: "Gross margin", kind: "pct" },
  { key: "opex_pct", label: "Operating costs, % of revenue", kind: "pct" },
  { key: "da_pct", label: "D&A, % of revenue", kind: "pct" },
  { key: "capex_pct", label: "Capex, % of revenue", kind: "pct" },
  { key: "dso", label: "Receivable days", kind: "days" },
  { key: "dio", label: "Inventory days", kind: "days" },
  { key: "dpo", label: "Payable days", kind: "days" },
  { key: "other_ca_pct", label: "Other current assets, % of revenue", kind: "pct" },
  { key: "other_cl_pct", label: "Other current liabilities, % of revenue", kind: "pct" },
  { key: "tax_rate", label: "Effective tax rate", kind: "pct" },
  { key: "interest_rate_debt", label: "Interest rate on debt", kind: "pct" },
  { key: "interest_rate_cash", label: "Interest rate on cash", kind: "pct" },
  { key: "payout_ratio", label: "Dividend payout", kind: "pct" },
  { key: "debt_repayment", label: "Scheduled debt repayment", kind: "amount" },
  { key: "new_debt", label: "New borrowing", kind: "amount" },
  { key: "min_cash_pct", label: "Minimum cash, % of revenue", kind: "pct" },
  { key: "revolver_rate", label: "Revolver rate", kind: "pct" },
];

export const HIST_ROWS: { key: HistKey; label: string }[] = [
  { key: "revenue", label: "Revenue" }, { key: "cogs", label: "Cost of sales" }, { key: "opex", label: "Operating costs (excl. D&A)" },
  { key: "da", label: "D&A" }, { key: "interest_expense", label: "Interest expense" }, { key: "interest_income", label: "Interest income" },
  { key: "tax", label: "Income tax" }, { key: "net_income", label: "Net income" }, { key: "cash", label: "Cash" },
  { key: "receivables", label: "Receivables" }, { key: "inventory", label: "Inventory" },
  { key: "other_current_assets", label: "Other current assets" }, { key: "ppe", label: "PP&E" },
  { key: "other_noncurrent_assets", label: "Other non-current assets" }, { key: "payables", label: "Payables" },
  { key: "other_current_liabilities", label: "Other current liabilities" }, { key: "debt", label: "Debt" },
  { key: "revolver", label: "Revolver" }, { key: "other_noncurrent_liabilities", label: "Other non-current liabilities" },
  { key: "equity", label: "Equity" }, { key: "capex", label: "Capex" }, { key: "dividends", label: "Dividends" },
];

/** A straight line from the first year's value to the last year's. */
export function fade(start: number, end: number, years: number): number[] {
  if (years <= 1) return [start];
  return Array.from({ length: years }, (_, i) => start + ((end - start) * i) / (years - 1));
}

/** Each driver's list resized to the number of forecast years (the last value carries forward). */
export function resizeDrivers(drivers: ModelInputs["drivers"], years: number): ModelInputs["drivers"] {
  const out: ModelInputs["drivers"] = { ...drivers };
  for (const { key } of DRIVERS) {
    const v = drivers[key];
    if (!v || !v.length) continue;
    out[key] = Array.from({ length: years }, (_, i) => v[Math.min(i, v.length - 1)]);
  }
  return out;
}

export const SCALES: { id: string; label: string; div: number }[] = [
  { id: "1", label: "Units", div: 1 }, { id: "1e3", label: "Thousands", div: 1e3 },
  { id: "1e6", label: "Millions", div: 1e6 }, { id: "1e9", label: "Billions", div: 1e9 },
];

/** A sensible display scale for a model whose revenue is this size. */
export function autoScale(revenue: number | undefined): string {
  const r = Math.abs(revenue || 0);
  return r >= 5e9 ? "1e9" : r >= 5e6 ? "1e6" : r >= 5e3 ? "1e3" : "1";
}

export function amount(v: Num | undefined, div = 1, digits = 0): string {
  if (v == null || !Number.isFinite(v)) return "–";
  const x = v / div;
  const s = Math.abs(x).toLocaleString("en-US", { maximumFractionDigits: digits, minimumFractionDigits: digits });
  return x < 0 ? `(${s})` : s;
}

export function pct(v: Num | undefined, digits = 1): string {
  return v == null || !Number.isFinite(v) ? "–" : `${(v * 100).toFixed(digits)}%`;
}

export function mult(v: Num | undefined, digits = 1): string {
  return v == null || !Number.isFinite(v) ? "–" : `${v.toFixed(digits)}x`;
}

export function perShare(v: Num | undefined, currency = ""): string {
  if (v == null || !Number.isFinite(v)) return "–";
  const s = v.toLocaleString("en-US", { maximumFractionDigits: 2, minimumFractionDigits: 2 });
  return currency ? `${currency} ${s}` : s;
}

/** An illustrative company, for exploring the model before loading a real one. Not a real issuer. */
export function exampleInputs(today = new Date()): ModelInputs {
  const y = today.getUTCFullYear() - 1;
  return {
    company: "Illustrative Manufacturing Co.", currency: "NGN", sector: "Industrial goods", years: 5,
    valuation_date: today.toISOString().slice(0, 10), base_period_end: `${y}-12-31`, mid_year: true,
    historicals: [
      { year: y - 2, revenue: 61_000_000_000 },
      { year: y - 1, revenue: 72_500_000_000 },
      { year: y, revenue: 85_000_000_000, cogs: 51_000_000_000, opex: 17_000_000_000, da: 2_550_000_000,
        interest_expense: 4_800_000_000, tax: 2_900_000_000, net_income: 6_750_000_000, cash: 9_000_000_000,
        receivables: 10_500_000_000, inventory: 7_000_000_000, ppe: 38_000_000_000, other_noncurrent_assets: 4_000_000_000,
        payables: 8_400_000_000, other_current_liabilities: 2_000_000_000, debt: 24_000_000_000,
        other_noncurrent_liabilities: 3_100_000_000, equity: 31_000_000_000, capex: 3_800_000_000, dividends: 2_000_000_000 },
    ],
    drivers: {
      revenue_growth: [0.18, 0.16, 0.14, 0.12, 0.1], gross_margin: [0.4, 0.4, 0.405, 0.41, 0.41],
      opex_pct: [0.2, 0.195, 0.19, 0.19, 0.19], da_pct: [0.03, 0.03, 0.03, 0.03, 0.03], capex_pct: [0.045, 0.045, 0.04, 0.04, 0.04],
      dso: [45, 45, 45, 45, 45], dio: [50, 50, 50, 50, 50], dpo: [60, 60, 60, 60, 60],
      other_ca_pct: [0, 0, 0, 0, 0], other_cl_pct: [0.0235, 0.0235, 0.0235, 0.0235, 0.0235],
      tax_rate: [0.3, 0.3, 0.3, 0.3, 0.3], interest_rate_debt: [0.2, 0.2, 0.19, 0.18, 0.18],
      interest_rate_cash: [0.08, 0.08, 0.08, 0.08, 0.08], payout_ratio: [0.3, 0.3, 0.35, 0.4, 0.4],
      debt_repayment: [3_000_000_000, 3_000_000_000, 3_000_000_000, 3_000_000_000, 3_000_000_000],
      new_debt: [0, 0, 0, 0, 0], min_cash_pct: [0.05, 0.05, 0.05, 0.05, 0.05], revolver_rate: [0.22, 0.22, 0.22, 0.22, 0.22],
      nol_opening: 0,
    },
    capital: { basis: "local", risk_free: 0.042, erp: 0.046, crp: 0.07, lambda: 1, unlevered_beta: 0.9, levered_beta: null,
      size_premium: 0.01, target_debt_weight: 0.3, marginal_tax: 0.3, pretax_cost_of_debt: null, country_default_spread: 0.05,
      local_inflation: 0.18, us_inflation: 0.025, wacc_override: null },
    terminal: { method: "gordon", growth: 0.1, ronic: 0.3, exit_multiple: 3.5 },
    bridge: { shares_basic: 2_000_000_000, price: 22, cash: null, debt: null, investments: 0, leases: 1_200_000_000,
      minority_interest: 0, preferred: 0, pensions: 0, options: [] },
    scenarios: [
      { name: "Bear", probability: 0.25, growth_shift: -0.04, margin_shift: -0.03, wacc_shift: 0.01 },
      { name: "Base", probability: 0.5, growth_shift: 0, margin_shift: 0, wacc_shift: 0 },
      { name: "Bull", probability: 0.25, growth_shift: 0.04, margin_shift: 0.03, wacc_shift: -0.01 },
    ],
    monte_carlo: { runs: 1000, seed: 7, growth_sd: 0.03, margin_sd: 0.02, wacc_sd: 0.01, terminal_sd: 0.005,
      correlation: { ...DEFAULT_CORRELATION }, independent: false },
    comps: [
      { name: "Peer A", ev_ebitda: 4.8, pe: 7.5, pb: 1.3 }, { name: "Peer B", ev_ebitda: 6.2, pe: 9.8, pb: 1.9 },
      { name: "Peer C", ev_ebitda: 5.5, pe: 8.6, pb: 1.5 }, { name: "Peer D", ev_ebitda: 7.1, pe: 11.2, pb: 2.2 },
    ],
    precedents: [{ name: "Transaction 1", ev_ebitda: 6.5 }, { name: "Transaction 2", ev_ebitda: 7.8 }],
    lbo: { enabled: true, entry_multiple: 5.5, exit_multiple: 5.5, leverage: 2.5, interest_rate: 0.2, hold_years: 5, fees_pct: 0.02, sweep: 1 },
    bank: null,
  };
}

/** Defaults for any field a seeded or stored draft lacks, so the form always has every input. */
export function completeInputs(raw: Partial<ModelInputs>): ModelInputs {
  const ex = exampleInputs();
  const years = Math.min(10, Math.max(3, raw.years || 5));
  const given = raw.drivers || {};
  const neutral: Partial<Record<DriverKey, number>> = {
    other_ca_pct: 0, other_cl_pct: 0, debt_repayment: 0, new_debt: 0, interest_rate_cash: 0, min_cash_pct: 0.02,
    dso: 45, dio: 45, dpo: 60, payout_ratio: 0.3,
    revolver_rate: given.interest_rate_debt?.[0] ?? 0.2,
  };
  const filled: ModelInputs["drivers"] = { nol_opening: given.nol_opening ?? 0 };
  for (const { key } of DRIVERS) {
    const v = given[key];
    filled[key] = v && v.length ? v : [neutral[key] ?? ex.drivers[key]?.[0] ?? 0];
  }
  return {
    ...ex, ...raw, years,
    drivers: resizeDrivers(filled, years),
    capital: { ...ex.capital, ...(raw.capital || {}) },
    terminal: { ...ex.terminal, ...(raw.terminal || {}) },
    bridge: { ...ex.bridge, cash: null, debt: null, leases: 0, ...(raw.bridge || {}) },
    scenarios: raw.scenarios?.length ? raw.scenarios : ex.scenarios,
    monte_carlo: { ...ex.monte_carlo, ...(raw.monte_carlo || {}), correlation: { ...DEFAULT_CORRELATION, ...(raw.monte_carlo?.correlation || {}) } },
    comps: raw.comps ?? [], precedents: raw.precedents ?? [],
    lbo: raw.lbo === undefined ? { ...ex.lbo!, enabled: false } : raw.lbo,
    bank: raw.bank ?? null,
  };
}
