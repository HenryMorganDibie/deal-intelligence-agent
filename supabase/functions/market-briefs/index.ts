import {
  callSupabaseRpc,
  corsHeaders,
  jsonResponse,
  type EnvGetter,
  type Fetcher,
} from "../_shared/visible_cdn.ts";

const UUID = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;
const LIST_CACHE = "public, max-age=0, s-maxage=300";
const DETAIL_CACHE = "public, max-age=0, s-maxage=1800";

export function createHandler(getEnv: EnvGetter, fetcher: Fetcher = fetch) {
  return async (request: Request): Promise<Response> => {
    if (request.method === "OPTIONS") return new Response(null, { status: 204, headers: corsHeaders });
    if (request.method !== "GET") return jsonResponse({ detail: "Method not allowed." }, 405);

    const pathname = new URL(request.url).pathname;
    const marker = "/market-briefs";
    const markerIndex = pathname.indexOf(marker);
    const suffix = markerIndex >= 0 ? pathname.slice(markerIndex + marker.length) : "";
    if (!suffix || suffix === "/") {
      const response = await callSupabaseRpc(
        getEnv,
        fetcher,
        "list_market_briefs",
        { p_limit: 20 },
        LIST_CACHE,
      );
      if (!response.ok) return response;
      try {
        const rows = await response.json();
        return jsonResponse({ briefs: Array.isArray(rows) ? rows : [] }, 200, LIST_CACHE);
      } catch {
        return jsonResponse({ detail: "Could not load recent market briefs." }, 502);
      }
    }

    let id = "";
    try {
      const match = suffix.match(/^\/([^/]+)\/?$/);
      id = match ? decodeURIComponent(match[1]) : "";
    } catch {
      id = "";
    }
    if (!UUID.test(id)) return jsonResponse({ detail: "Market brief not found." }, 404);

    const response = await callSupabaseRpc(getEnv, fetcher, "get_market_brief", { p_id: id }, DETAIL_CACHE);
    if (!response.ok) return response;
    try {
      const rows = await response.json();
      if (!Array.isArray(rows) || !rows.length) return jsonResponse({ detail: "Market brief not found." }, 404);
      const row = rows[0] as Record<string, unknown>;
      return jsonResponse({
        id: row.id,
        title: row.title,
        report: row.report,
        markdown: row.markdown,
        created_at: row.created_at,
      }, 200, DETAIL_CACHE);
    } catch {
      return jsonResponse({ detail: "Could not load market brief." }, 502);
    }
  };
}

if (import.meta.main) Deno.serve(createHandler((name) => Deno.env.get(name)));
