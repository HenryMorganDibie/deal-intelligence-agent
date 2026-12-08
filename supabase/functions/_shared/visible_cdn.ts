export const corsHeaders = {
  "access-control-allow-origin": "*",
  "access-control-allow-methods": "GET, OPTIONS",
  "access-control-allow-headers": "authorization, apikey, content-type, x-client-info",
  "access-control-max-age": "86400",
};

export const snapshotKinds = ["quotes", "indices", "fx", "intraday", "instruments"] as const;

export type EnvGetter = (name: string) => string | undefined;
export type Fetcher = typeof fetch;

export function jsonResponse(body: unknown, status: number, cacheControl = "no-store"): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: {
      ...corsHeaders,
      "content-type": "application/json; charset=utf-8",
      "cache-control": cacheControl,
    },
  });
}

export function constantTimeEqual(left: string, right: string): boolean {
  if (left.length !== right.length) return false;
  let difference = 0;
  for (let index = 0; index < left.length; index++) {
    difference |= left.charCodeAt(index) ^ right.charCodeAt(index);
  }
  return difference === 0;
}

async function hmacHex(secret: string, message: string): Promise<string> {
  const key = await crypto.subtle.importKey(
    "raw",
    new TextEncoder().encode(secret),
    { name: "HMAC", hash: "SHA-256" },
    false,
    ["sign"],
  );
  const signature = new Uint8Array(await crypto.subtle.sign("HMAC", key, new TextEncoder().encode(message)));
  return [...signature].map((byte) => byte.toString(16).padStart(2, "0")).join("").slice(0, 40);
}

/** Matches src/visible_cdn.py exactly so existing server-side signatures remain valid. */
export function visiblePageSignature(
  secret: string,
  kind: string,
  version: string,
  since: string,
  limit: number,
  after: string | null,
  maxId: string | null,
): Promise<string> {
  return hmacHex(secret, [kind, version, since, String(limit), after || "", maxId || ""].join("|"));
}

/** Matches src/visible_cdn.py snapshot_signature exactly. */
export function marketSnapshotSignature(secret: string, kind: string, bucket: string): Promise<string> {
  return hmacHex(secret, "snapshot|" + kind + "|" + bucket);
}

export async function callSupabaseRpc(
  getEnv: EnvGetter,
  fetcher: Fetcher,
  rpcName: "list_visible_page" | "list_market_snapshots" | "list_market_briefs" | "get_market_brief" | "get_brief" | "behavioral_signal_stats",
  payload: Record<string, unknown>,
  cacheControl: string,
): Promise<Response> {
  const supabaseUrl = getEnv("SUPABASE_URL")?.replace(/\/+$/, "") ?? "";
  const supabaseKey = getEnv("SUPABASE_ANON_KEY") ?? getEnv("SUPABASE_PUBLISHABLE_KEY") ?? "";
  if (!supabaseUrl || !supabaseKey) {
    return jsonResponse({ detail: "Data store unavailable." }, 503);
  }

  try {
    const result = await fetcher(supabaseUrl + "/rest/v1/rpc/" + rpcName, {
      method: "POST",
      headers: {
        apikey: supabaseKey,
        authorization: "Bearer " + supabaseKey,
        "content-type": "application/json",
      },
      body: JSON.stringify(payload),
      signal: AbortSignal.timeout(15_000),
    });
    if (!result.ok) return jsonResponse({ detail: "Data store unavailable." }, 502);

    return new Response(await result.text(), {
      status: 200,
      headers: {
        ...corsHeaders,
        "content-type": result.headers.get("content-type") ?? "application/json; charset=utf-8",
        "cache-control": cacheControl,
      },
    });
  } catch {
    return jsonResponse({ detail: "Data store unavailable." }, 502);
  }
}
