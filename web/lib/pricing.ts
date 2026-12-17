/** Plans as the pricing page and the account's billing page show them. Prices come from the database
 * (billing_catalog); what each plan includes is described here. */

export type CatalogPlan = {
  id: "free" | "pro" | "team" | "institutional";
  label: string;
  monthly_requests: number;
  seats: number;
  self_serve: boolean;
  price_month_ngn: number | null;
  price_year_ngn: number | null;
  price_month_usd?: number | null;
  price_year_usd?: number | null;
  /** Currencies offered at checkout (dollars only once the Paystack account accepts them). */
  currencies?: Currency[];
  /** Limits, as the owner sets them in admin; the plan's feature list quotes these numbers. */
  ai_monthly?: number;
  alerts_max?: number;
  exports?: boolean;
  /** Financial model: company loads a month, and whether Monte Carlo, LBO, the bank model and Excel are included. */
  model_loads_monthly?: number;
  model_advanced?: boolean;
};

export type Currency = "NGN" | "USD";

/** Used only if the database cannot be reached, so the page still renders; the database is the source of truth. */
export const FALLBACK_CATALOG: CatalogPlan[] = [
  { id: "free", label: "Free", monthly_requests: 30, seats: 1, self_serve: false, price_month_ngn: 0, price_year_ngn: 0, price_month_usd: 0, price_year_usd: 0, currencies: ["NGN"], model_loads_monthly: 3, model_advanced: false },
  { id: "pro", label: "Pro", monthly_requests: 3000, seats: 1, self_serve: true, price_month_ngn: 15000, price_year_ngn: 150000, price_month_usd: 11, price_year_usd: 110, currencies: ["NGN"], model_advanced: true },
  { id: "team", label: "Team", monthly_requests: 15000, seats: 5, self_serve: true, price_month_ngn: 75000, price_year_ngn: 750000, price_month_usd: 54, price_year_usd: 540, currencies: ["NGN"], model_advanced: true },
  { id: "institutional", label: "Institutional", monthly_requests: 100000, seats: 25, self_serve: false, price_month_ngn: null, price_year_ngn: null, price_month_usd: null, price_year_usd: null, currencies: ["NGN"], model_advanced: true },
];

/** Shown under the Pro and Team prices; matches the pricing, billing and developers pages: early subscribers keep today's price while they stay subscribed. */
export const FOUNDING_NOTE = "Founding price, kept while you stay subscribed";

export const PLAN_FEATURES: Record<CatalogPlan["id"], { blurb: string; features: string[] }> = {
  free: {
    blurb: "Explore African private markets, no time limit.",
    features: ["Browse every deal, company, investor and fund", "Markets: 1,300+ listed companies, sectors, currencies, Treasury bills",
      "Comparables, country risk and financial statements",
      "Financial model on screen: three statements, DCF, scenarios; 3 company loads a month",
      "30 company briefs and research runs a month to try",
      "3 alerts by email, Slack or Teams", "Public deal pages to share", "30 API requests a month"],
  },
  pro: {
    blurb: "For analysts, founders and investors.",
    features: ["Everything in Free", "100 company briefs and research runs a month, no daily cap",
      "Full financial model: Monte Carlo, LBO and Excel with live formulas; unlimited company loads",
      "100 alerts by email, Slack or Teams", "CSV export of the screener", "3,000 API requests a month"],
  },
  team: {
    blurb: "For funds, advisers and corporate teams.",
    features: ["Everything in Pro", "Up to 5 people", "500 briefs and research runs a month", "500 alerts",
      "15,000 API requests a month", "Priority support"],
  },
  institutional: {
    blurb: "For institutions that need more.",
    features: ["Everything in Team", "Custom data and coverage", "100,000 API requests a month",
      "Invoices in USD, GBP, EUR or naira", "Purchase orders, vendor onboarding and W-8BEN-E", "Annual terms"],
  },
};

export function naira(amount: number): string {
  return `₦${amount.toLocaleString("en-NG")}`;
}

export function money(amount: number, currency: Currency): string {
  return currency === "USD" ? `$${amount.toLocaleString("en-US")}` : naira(amount);
}

export function priceOf(p: CatalogPlan, currency: Currency, yearly: boolean): number | null {
  const v = currency === "USD" ? (yearly ? p.price_year_usd : p.price_month_usd) : (yearly ? p.price_year_ngn : p.price_month_ngn);
  return v ?? null;
}

/** Naira for visitors in Nigeria, dollars elsewhere, when dollars are offered. */
export function defaultCurrency(offered: Currency[]): Currency {
  if (!offered.includes("USD")) return "NGN";
  try {
    const zone = Intl.DateTimeFormat().resolvedOptions().timeZone || "";
    const lang = typeof navigator !== "undefined" ? navigator.language || "" : "";
    return zone === "Africa/Lagos" || /-NG$/i.test(lang) ? "NGN" : "USD";
  } catch {
    return "NGN";
  }
}

/** "about $5.56": a naira amount in dollars at the current market rate. */
export function approxDollars(naira: number, ngnPerUsd: number): string {
  return `about $${(naira / ngnPerUsd).toFixed(2)}`;
}

const n = (v: number) => v.toLocaleString("en-US");

/** A plan's description with its numbers taken from the catalog, so a limit changed in admin shows here at once. */
export function planFeatures(p: CatalogPlan): { blurb: string; features: string[] } {
  const base = PLAN_FEATURES[p.id];
  if (!base) return { blurb: "", features: [] };
  const ai = p.ai_monthly, alerts = p.alerts_max, requests = p.monthly_requests;
  const swap = (line: string): string => {
    if (ai !== undefined && /briefs and research runs a month/.test(line)) {
      return line.replace(/^\d[\d,]*/, n(ai));
    }
    if (alerts !== undefined && /^\d[\d,]* alerts/.test(line)) return line.replace(/^\d[\d,]*/, n(alerts));
    if (requests !== undefined && /API requests a month/.test(line)) return line.replace(/^\d[\d,]*/, n(requests));
    if (/^Up to \d+ people/.test(line) && p.seats > 1) return `Up to ${n(p.seats)} people sharing the plan`;
    if (p.model_loads_monthly !== undefined && /; \d[\d,]* company loads a month$/.test(line)) {
      return line.replace(/\d[\d,]* company loads a month$/, `${n(p.model_loads_monthly)} company loads a month`);
    }
    return line;
  };
  let features = base.features.map(swap);
  if (p.exports === false) features = features.filter((f) => !/CSV export/.test(f));
  if (p.model_advanced === false) features = features.filter((f) => !/^Full financial model/.test(f));
  return { blurb: base.blurb, features };
}
