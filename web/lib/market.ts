import { ApiError } from "./api";
import { trackProductAction, type ProductAction } from "./tracking";

import { API_CONFIGURED, apiUrl as baseApiUrl, apiHeaders } from "./api-base";

export async function get<T>(path: string, params?: Record<string, string | number | undefined | null>): Promise<T> {
  return request<T>(path + query(params));
}

export async function post<T>(path: string, body?: unknown): Promise<T> {
  return request<T>(path, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: body === undefined ? undefined : JSON.stringify(body),
  });
}

/** POST that returns a file (e.g. the Excel model): the bytes and the server's file name. */
export async function postFile(path: string, body: unknown): Promise<{ blob: Blob; filename: string }> {
  // In the browser calls go through this site's /api/data proxy, which answers the same 503 when the API is unset.
  if (!API_CONFIGURED && typeof window === "undefined") throw new ApiError("The API is not configured.", 503);
  let resp: Response;
  try {
    resp = await fetch(baseApiUrl(path), { method: "POST", body: JSON.stringify(body),
      headers: apiHeaders({ "Content-Type": "application/json" }) });
  } catch {
    throw new ApiError("Could not reach the service. Check your connection and try again.", 0);
  }
  if (!resp.ok) {
    const err = await resp.json().catch(() => null);
    throw new ApiError(typeof err?.detail === "string" ? err.detail : "The file could not be prepared. Try again.", resp.status);
  }
  const name = /filename="([^"]+)"/.exec(resp.headers.get("content-disposition") || "")?.[1] || "download";
  return { blob: await resp.blob(), filename: name };
}

/** GET that returns a file (e.g. a CSV export): the bytes and the server's file name. */
export async function getFile(path: string, params?: Record<string, string | number | undefined | null>): Promise<{ blob: Blob; filename: string }> {
  if (!API_CONFIGURED && typeof window === "undefined") throw new ApiError("The API is not configured.", 503);
  let resp: Response;
  try {
    resp = await fetch(baseApiUrl(path + query(params)), { headers: apiHeaders() });
  } catch {
    throw new ApiError("Could not reach the service. Check your connection and try again.", 0);
  }
  if (!resp.ok) throw new ApiError("The file could not be prepared. Try again.", resp.status);
  const name = /filename="([^"]+)"/.exec(resp.headers.get("content-disposition") || "")?.[1] || "download.csv";
  return { blob: await resp.blob(), filename: name };
}

export async function del<T>(path: string): Promise<T> {
  return request<T>(path, { method: "DELETE" });
}

export function apiUrl(path: string): string {
  return baseApiUrl(path);
}

function query(params?: Record<string, string | number | undefined | null>): string {
  if (!params) return "";
  const q = Object.entries(params).filter(([, v]) => v !== undefined && v !== null && v !== "");
  return q.length ? "?" + new URLSearchParams(q.map(([k, v]) => [k, String(v)])).toString() : "";
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  // In the browser calls go through this site's /api/data proxy, which answers the same 503 when the API is unset.
  if (!API_CONFIGURED && typeof window === "undefined") throw new ApiError("The API is not configured.", 503);
  let resp: Response;
  try {
    resp = await fetch(baseApiUrl(path), { ...init, headers: apiHeaders(init?.headers) });
  } catch {
    throw new ApiError("Could not reach the service. Check your connection and try again.", 0);
  }
  const body = await resp.json().catch(() => null);
  if (!resp.ok) {
    const detail = typeof body?.detail === "string" ? body.detail : "Something went wrong. Try again in a minute.";
    throw new ApiError(detail, resp.status);
  }
  const action = productAction(path);
  if (action) {
    const pathname = path.split("?", 1)[0];
    const targetId = pathname.startsWith("/api/deals/") ? decodeURIComponent(pathname.slice("/api/deals/".length)).split("/")[0] : undefined;
    const briefId = pathname.startsWith("/api/market-briefs/") ? decodeURIComponent(pathname.slice("/api/market-briefs/".length)).split("/")[0] : undefined;
    trackProductAction(action, targetId || briefId);
  }
  return body as T;
}

function productAction(path: string): ProductAction | null {
  const pathname = path.split("?", 1)[0];
  if (pathname.startsWith("/api/deals/")) return "deal_opened";
  if (pathname === "/api/deals" || pathname === "/api/comparables") return "deals_loaded";
  if (pathname === "/api/investors" || pathname.startsWith("/api/investors/") || pathname === "/api/funds") {
    return "investors_loaded";
  }
  if (pathname === "/api/events") return "events_loaded";
  if (
    pathname === "/api/countries" ||
    pathname.startsWith("/api/countries/") ||
    pathname === "/api/currencies" ||
    pathname === "/api/coverage" ||
    pathname.startsWith("/api/sectors/")
  ) {
    return "risk_data_loaded";
  }
  if (pathname === "/api/companies/profile" || pathname === "/api/valuation") return "company_data_loaded";
  if (pathname === "/api/watchlists" || pathname.startsWith("/api/watchlists/")) return "watchlists_used";
  if (pathname === "/api/evaluation") return "performance_data_loaded";
  return null;
}

export type Source = { publisher?: string; publisher_url?: string; url?: string; date?: string; title?: string; stage?: string | null };

export type Interval = { value: number; low: number; high: number; k: number; n: number } | null;

export type FieldCheck = {
  field: string;
  value: string | number | null;
  status: "corroborated" | "reported" | "derived" | "classified" | "uncertain" | "not disclosed";
  basis: string;
  independent_stories?: number;
};

export type Verification = {
  tier: "official" | "corroborated" | "single source";
  tier_label: string;
  sources: number;
  independent_stories: number;
  syndicated_copies: number;
  dates: { first_reported: string | null; announced_or_rumoured: string | null; completed_reported: string | null; note: string };
  fields: FieldCheck[];
  story_groups: { publisher: string | null; publisher_url?: string | null; date: string | null; title: string | null; url: string | null }[][];
  official_source_verification?: { status: string; official_host_matched_sources: number; note: string };
};

export type FieldAccuracy = {
  set: string;
  fields: Record<string, Interval>;
  fully_correct_record: Interval;
  detection: { precision: Interval; recall: Interval } | null;
} | null;

export type Deal = {
  id: string;
  record_type?: "transaction" | "investment_opportunity";
  opportunity_title?: string;
  opportunity_status?: string;
  soliciting_party?: string;
  amount_sought_usd?: number | null;
  prospective_investors?: string[];
  sectors?: string[];
  commitment_confirmed?: boolean;
  deal_type: string;
  stage: string | null;
  /** A reviewed note on where the deal stands, for example approvals received and what is still pending. */
  stage_note?: string | null;
  round: string | null;
  target: string | null;
  buyer: string | null;
  seller: string | null;
  investors: string[];
  amount: number | null;
  currency: string | null;
  amount_usd: number | null;
  stake_pct: number | null;
  implied_valuation_usd: number | null;
  reported_valuation_usd: number | null;
  sector: string | null;
  country: string | null;
  countries: string[];
  announced: string | null;
  headline: string;
  sources: Source[];
  similarity?: number;
  why?: string[];
  independent_stories?: number;
  verification?: "corroborated" | "single source";
  /** Reasons the automatic checks hold this deal back from posts (dated window searches only). */
  review_flags?: string[];
  /** Deterministic data-quality signals that warrant human review; not automatic rejection, and never used to hold a deal back. */
  quality_signals?: string[];
  /** Fields the sources did not state (a country or a sector); a gap, not a suspected error. */
  data_gaps?: string[];
  /** Set when the sector was read by a reviewer or a rule, not stated by a source: where it came from. */
  sector_basis?: string;
};

export type Stats = { n: number; min: number; p25: number; median: number; p75: number; max: number } | null;

export type Comparables = {
  deals: Deal[];
  size_usd: Stats;
  implied_valuation_usd: Stats;
  method: string;
};

export type RiskComponent = { name: string; weight: number; risk: number | null; formula?: string };

export type CountryRisk = {
  country: string;
  iso2: string;
  score: number | null;
  tier: string | null;
  coverage: number;
  partial?: boolean;
  missing_components?: string[];
  stale_inputs?: string[];
  redenominated?: number | null;
  components: RiskComponent[];
  indicators: Record<string, { value: number | null; year: number; label: string; stale?: boolean }>;
  spot_usd_rate: number | null;
  data_as_of: string | null;
  method: string;
};

export type CurrencyRisk = {
  currency: string;
  countries: string[];
  regime: string;
  regime_note: string;
  spot_per_usd: number | null;
  official_per_usd: { value: number; year: number } | null;
  spot_vs_official_pct: number | null;
  last_year_depreciation_pct: number | null;
  five_year_annualised_depreciation_pct: number | null;
  volatility_pct: number | null;
  score: number | null;
  tier: string | null;
  method: string;
};

export type CoverageRow = {
  iso2: string;
  country: string;
  region: string;
  exchange: string | null;
  currency: string;
  prices: string | null;
  statements: string | null;
  filings: string | null;
  news: { edition: string; national_edition: boolean; languages: string[] };
  regulators: string[];
  regulator_acronyms: string[];
  country_risk: { score: number | null; tier: string | null; coverage: number };
  deals_with_amount?: number;
  deals: number;
  deal_value_usd: number;
  events: number;
  tier: "A" | "B" | "C";
};

export type Event = {
  id: string;
  day: string | null;
  headline: string;
  publisher: string;
  url: string;
  signal_type: string;
  direction: string | null;
  country: string | null;
  sector: string | null;
};

export type InvestorRow = {
  name: string;
  type: string | null;
  type_inferred?: boolean;
  lead_count?: number;
  typical_round_usd?: number | null;
  hq: string | null;
  deal_count: number;
  roles: Record<string, number>;
  disclosed_usd: number;
  countries: Record<string, number>;
  last_seen: string | null;
};

export type EvidenceItem = {
  n: number;
  kind: string;
  title: string;
  text: string;
  url: string | null;
  date: string | null;
  source: string | null;
  source_quality?: "Official / primary" | "Established publisher" | "Database-derived" | "No direct source link" | "Aggregator / unresolved" | "Unrated publisher";
  source_quality_note?: string;
  content_status?: "article_text_retrieved" | "snippet_only" | "injected_search_snippet" | "non_html_source";
  content_url?: string;
  publisher_url?: string;
  syndication_key?: string;
  syndication_group_size?: number;
  syndicated_publishers?: string[];
};

export type ResearchResult = {
  result_id: string;
  shareable?: boolean;
  share_expires_at?: string;
  question: string;
  answer: string;
  mode: "llm" | "deterministic";
  model: string | null;
  evidence: EvidenceItem[];
  evidence_coverage: {
    kind: string; items: number; latest_source_date: string | null;
    direct_article_text_items?: number; snippet_only_items?: number;
    distinct_source_domains?: number; source_domains?: string[];
    distinct_headlines?: number; likely_syndicated_items?: number;
  }[];
  conflicts?: {
    type: string;
    company: string;
    currency: string;
    values: { value: number; evidence: number[] }[];
    message: string;
  }[];
  limitations?: string[];
  query_plan?: string[];
  query_execution?: { planned_queries: number; successful_queries: number; unique_results_before_filters: number; provider_failures: number };
  validation: {
    grounded_share: number;
    uncited_sentences: string[];
    invalid_citations_removed: number[];
    cited_items: number[];
    weakly_supported_sentences?: { sentence: string; cited_items: number[]; overlap: number }[];
    claim_audit?: Array<Record<string, unknown>>;
  };
};

export const SECTORS = [
  "fintech", "banking", "insurance", "energy", "oil_gas", "mining", "telecom", "agriculture", "healthcare", "logistics",
  "mobility", "ecommerce_retail", "real_estate", "infrastructure", "education", "media_tech", "manufacturing", "hospitality",
];

export const DEAL_TYPES = ["acquisition", "merger", "equity_funding", "debt_financing", "fund_raise", "exit", "ipo", "joint_venture"];

export const SIGNAL_TYPES = [
  "m_and_a_activity", "credit_risk", "distressed_asset", "earnings_surprise", "leadership_change",
  "regulatory_action", "debt_restructuring", "insider_activity",
];

/** One entry per story: the same headline from the same publisher on the same day, often a news-aggregator link
 * beside the publisher's own, is shown once, keeping the publisher's own link. */
export function distinctSources(sources: Source[]): Source[] {
  const key = (s: Source) => `${(s.title ?? "").trim().toLowerCase()}|${(s.publisher ?? "").trim().toLowerCase()}|${s.date ?? ""}`;
  const aggregator = (s: Source) => /news\.google\.com/i.test(s.url ?? "");
  const out = new Map<string, Source>();
  for (const s of sources) {
    const k = key(s);
    const have = out.get(k);
    if (!have || (aggregator(have) && !aggregator(s))) out.set(k, s);
  }
  return [...out.values()];
}
