import {
  callSupabaseRpc,
  corsHeaders,
  jsonResponse,
  type EnvGetter,
  type Fetcher,
} from "../_shared/visible_cdn.ts";

const UUID = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;

export function createHandler(getEnv: EnvGetter, fetcher: Fetcher = fetch) {
  return async (request: Request): Promise<Response> => {
    if (request.method === "OPTIONS") return new Response(null, { status: 204, headers: corsHeaders });
    if (request.method !== "GET") return jsonResponse({ detail: "Method not allowed." }, 405);

    const pathname = new URL(request.url).pathname;
    const marker = "/briefs";
    const markerIndex = pathname.indexOf(marker);
    const suffix = markerIndex >= 0 ? pathname.slice(markerIndex + marker.length) : "";
    let id = "";
    try {
      const match = suffix.match(/^\/([^/]+)\/?$/);
      id = match ? decodeURIComponent(match[1]) : "";
    } catch {
      id = "";
    }
    if (!UUID.test(id)) return jsonResponse({ detail: "Brief not found." }, 404);

    const response = await callSupabaseRpc(getEnv, fetcher, "get_brief", { p_id: id }, "no-store");
    if (!response.ok) return response;
    try {
      const rows = await response.json();
      if (!Array.isArray(rows) || !rows.length) return jsonResponse({ detail: "Brief not found." }, 404);
      return jsonResponse(rows[0], 200, "no-store");
    } catch {
      return jsonResponse({ detail: "Could not load brief." }, 502);
    }
  };
}

if (import.meta.main) Deno.serve(createHandler((name) => Deno.env.get(name)));
