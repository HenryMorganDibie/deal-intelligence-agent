import { createIpRateLimiter } from "../_shared/request_limits.ts";
import {
  callSupabaseRpc,
  constantTimeEqual,
  corsHeaders,
  jsonResponse,
  type EnvGetter,
  type Fetcher,
} from "../_shared/visible_cdn.ts";
import { searchDeals, behaviouralInterestScores, type Deal } from "./logic.ts";

const PAGE_SIZE = 1000;
const MAX_PAGES = 100;
const HISTORY_START = "2010-01-01";
const CACHE_MS = 5 * 60 * 1000;

type RateLimit = (request: Request) => Promise<boolean>;

export function createHandler(
  getEnv: EnvGetter,
  fetcher: Fetcher = fetch,
  rateLimit?: RateLimit,
) {
  let cachedDeals: { expiresAt: number; rows: Deal[] } | null = null;
  let loadingDeals: Promise<Deal[] | Response> | null = null;
  let cachedInterest: { expiresAt: number; scores: Record<string, number> } | null = null;
  const isRateLimited = rateLimit ?? createIpRateLimiter(getEnv, fetcher);

  async function loadDeals(): Promise<Deal[] | Response> {
    if (cachedDeals && cachedDeals.expiresAt > Date.now()) return cachedDeals.rows;
    if (loadingDeals) return await loadingDeals;

    loadingDeals = (async () => {
      const secret = getEnv("DEAL_INTEL_API_SECRET")?.trim() ?? "";
      if (!secret) return jsonResponse({ detail: "Data store unavailable." }, 503);

      const rows: Deal[] = [];
      let afterId: string | null = null;
      let maxId: string | null = null;

      for (let page = 0; page < MAX_PAGES; page++) {
        const response = await callSupabaseRpc(
          getEnv,
          fetcher,
          "list_visible_page",
          {
            secret,
            p_kind: "deals",
            p_since: HISTORY_START,
            p_limit: PAGE_SIZE,
            p_after_id: afterId,
            p_max_id: maxId,
          },
          "no-store",
        );
        if (!response.ok) return response;

        let payload: { max_id?: unknown; rows?: unknown };
        try {
          payload = await response.json();
        } catch {
          return jsonResponse({ detail: "Could not load deal records." }, 502);
        }
        if (!Array.isArray(payload.rows)) return jsonResponse({ detail: "Could not load deal records." }, 502);
        if (page === 0) maxId = payload.max_id == null ? null : String(payload.max_id);
        const pageRows = payload.rows.filter((row): row is Deal => !!row && typeof row === "object");
        if (!pageRows.length) break;
        rows.push(...pageRows);

        const lastId = pageRows[pageRows.length - 1]?.id;
        if (pageRows.length < PAGE_SIZE || lastId == null || maxId == null) break;
        afterId = String(lastId);
      }

      cachedDeals = { expiresAt: Date.now() + CACHE_MS, rows };
      return rows;
    })();

    try {
      return await loadingDeals;
    } finally {
      loadingDeals = null;
    }
  }

  async function loadInterest(): Promise<Record<string, number>> {
    if (cachedInterest && cachedInterest.expiresAt > Date.now()) return cachedInterest.scores;
    const secret = getEnv("DEAL_INTEL_API_SECRET")?.trim() ?? "";
    if (!secret) return {};

    const response = await callSupabaseRpc(
      getEnv,
      fetcher,
      "behavioral_signal_stats",
      { secret, p_days: 30 },
      "no-store",
    );
    if (!response.ok) return {};
    try {
      const scores = behaviouralInterestScores(await response.json());
      cachedInterest = { expiresAt: Date.now() + CACHE_MS, scores };
      return scores;
    } catch {
      return {};
    }
  }

  return async (request: Request): Promise<Response> => {
    if (request.method === "OPTIONS") return new Response(null, { status: 204, headers: corsHeaders });
    if (request.method !== "GET") return jsonResponse({ detail: "Method not allowed." }, 405);

    const expectedWebSecret = getEnv("DEAL_INTEL_WEB_SECRET")?.trim() ?? "";
    if (!expectedWebSecret) return jsonResponse({ detail: "Deals Edge Function is not configured." }, 503);
    const suppliedWebSecret = request.headers.get("x-deal-intel-client")?.trim() ?? "";
    if (!constantTimeEqual(suppliedWebSecret, expectedWebSecret)) {
      return jsonResponse({ detail: "Unauthorized." }, 401);
    }

    try {
      if (await isRateLimited(request)) {
        return new Response(JSON.stringify({ detail: "Rate limit exceeded." }), {
          status: 429,
          headers: { ...corsHeaders, "content-type": "application/json; charset=utf-8", "retry-after": "60" },
        });
      }
    } catch {
      return jsonResponse({ detail: "Rate limiter unavailable." }, 503);
    }

    const params = new URL(request.url).searchParams;
    const limitText = params.get("limit") ?? "50";
    const offsetText = params.get("offset") ?? "0";
    if (!/^\d+$/.test(limitText) || !/^\d+$/.test(offsetText)) {
      return jsonResponse({ detail: "Invalid pagination." }, 400);
    }
    const limit = Number(limitText);
    const offset = Number(offsetText);
    if (!Number.isInteger(limit) || limit < 1 || limit > 100 || !Number.isInteger(offset) || offset < 0 || offset > 100000) {
      return jsonResponse({ detail: "Invalid pagination." }, 400);
    }

    const countryRaw = params.get("country")?.trim() ?? "";
    const country = countryRaw ? countryRaw.toUpperCase() : null;
    if (country && !/^[A-Z]{2}$/.test(country)) return jsonResponse({ detail: "Country not found." }, 404);

    const minUsdText = params.get("min_usd");
    const minUsd = minUsdText === null ? null : Number(minUsdText);
    if (minUsdText !== null && !Number.isFinite(minUsd)) return jsonResponse({ detail: "Invalid minimum amount." }, 400);

    const chronologicalText = params.get("chronological") ?? "false";
    if (!["true", "false", "1", "0"].includes(chronologicalText.toLowerCase())) {
      return jsonResponse({ detail: "Invalid chronological flag." }, 400);
    }
    const chronological = chronologicalText.toLowerCase() === "true" || chronologicalText === "1";

    const loaded = await loadDeals();
    if (loaded instanceof Response) return loaded;

    const interest = chronological ? {} : await loadInterest();
    const result = searchDeals(loaded, {
      q: params.get("q") ?? "",
      country,
      type: params.get("type"),
      sector: params.get("sector"),
      investor: params.get("investor"),
      since: params.get("since"),
      until: params.get("until"),
      minUsd,
      limit,
      offset,
      chronological,
      interest,
    });
    return jsonResponse(result, 200, "public, max-age=0, s-maxage=60");
  };
}

if (import.meta.main) Deno.serve(createHandler((name) => Deno.env.get(name)));
