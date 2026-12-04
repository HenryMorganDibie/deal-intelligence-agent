import {
  callSupabaseRpc,
  constantTimeEqual,
  corsHeaders,
  jsonResponse,
  marketSnapshotSignature,
  snapshotKinds,
  type EnvGetter,
  type Fetcher,
} from "../_shared/visible_cdn.ts";

export function createHandler(getEnv: EnvGetter, fetcher: Fetcher = fetch) {
  return async (request: Request): Promise<Response> => {
    if (request.method === "OPTIONS") return new Response(null, { status: 204, headers: corsHeaders });
    if (request.method !== "GET") return jsonResponse({ detail: "Method not allowed." }, 405);

    const params = new URL(request.url).searchParams;
    const kind = params.get("kind") ?? "";
    const bucket = params.get("b") ?? "";
    const supplied = params.get("k") ?? "";
    const secret = getEnv("DEAL_INTEL_API_SECRET")?.trim() ?? "";

    if (!secret || !supplied) return jsonResponse({ detail: "Not found." }, 404);
    const expected = await marketSnapshotSignature(secret, kind, bucket);
    if (!constantTimeEqual(supplied, expected)) return jsonResponse({ detail: "Not found." }, 404);
    if (!(snapshotKinds as readonly string[]).includes(kind)) {
      return jsonResponse({ detail: "Bad snapshot request." }, 400);
    }

    return await callSupabaseRpc(
      getEnv,
      fetcher,
      "list_market_snapshots",
      { secret, p_kind: kind },
      "public, max-age=0, s-maxage=3600",
    );
  };
}

if (import.meta.main) Deno.serve(createHandler((name) => Deno.env.get(name)));
