import {
  callSupabaseRpc,
  constantTimeEqual,
  corsHeaders,
  jsonResponse,
  visiblePageSignature,
  type EnvGetter,
  type Fetcher,
} from "../_shared/visible_cdn.ts";

export function createHandler(getEnv: EnvGetter, fetcher: Fetcher = fetch) {
  return async (request: Request): Promise<Response> => {
    if (request.method === "OPTIONS") return new Response(null, { status: 204, headers: corsHeaders });
    if (request.method !== "GET") return jsonResponse({ detail: "Method not allowed." }, 405);

    const params = new URL(request.url).searchParams;
    const kind = params.get("kind") ?? "";
    const version = params.get("v") ?? "";
    const since = params.get("since") ?? "";
    const limitText = params.get("limit") ?? "";
    const after = params.has("after") ? params.get("after") : null;
    const maxId = params.has("max_id") ? params.get("max_id") : null;
    const supplied = params.get("k") ?? "";
    const secret = getEnv("DEAL_INTEL_API_SECRET")?.trim() ?? "";

    if (!/^\\d+$/.test(limitText)) return jsonResponse({ detail: "Bad page request." }, 400);
    const limit = Number(limitText);
    if (!secret || !supplied) return jsonResponse({ detail: "Not found." }, 404);

    const expected = await visiblePageSignature(secret, kind, version, since, limit, after, maxId);
    if (!constantTimeEqual(supplied, expected)) return jsonResponse({ detail: "Not found." }, 404);
    if (!["deals", "events"].includes(kind) || !Number.isInteger(limit) || limit < 1 || limit > 1000) {
      return jsonResponse({ detail: "Bad page request." }, 400);
    }

    return await callSupabaseRpc(
      getEnv,
      fetcher,
      "list_visible_page",
      {
        secret,
        p_kind: kind,
        p_since: since,
        p_limit: limit,
        p_after_id: after,
        p_max_id: maxId,
      },
      "public, max-age=0, s-maxage=86400",
    );
  };
}

if (import.meta.main) Deno.serve(createHandler((name) => Deno.env.get(name)));
