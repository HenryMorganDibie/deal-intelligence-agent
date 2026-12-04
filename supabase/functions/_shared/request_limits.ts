export type EnvGetter = (name: string) => string | undefined;

export function clientIp(request: Request): string {
  const claimed = request.headers.get("x-deal-intel-client-ip")?.trim() ?? "";
  if (/^[0-9a-fA-F:.]{3,45}$/.test(claimed)) return claimed;

  const forwarded = request.headers.get("x-forwarded-for") ?? "";
  const firstForwarded = forwarded.split(",")[0].trim();
  return firstForwarded || request.headers.get("x-real-ip")?.trim() || "unknown";
}

async function hashClient(secret: string, ip: string): Promise<string> {
  const digest = await crypto.subtle.digest(
    "SHA-256",
    new TextEncoder().encode(`${secret}:${ip}`),
  );
  return [...new Uint8Array(digest)]
    .map((byte) => byte.toString(16).padStart(2, "0"))
    .join("");
}

/**
 * Uses a Postgres upsert RPC so concurrent Edge Function isolates share one
 * fixed-window counter. Only a keyed SHA-256 digest of the IP reaches Postgres.
 */
export function createIpRateLimiter(
  getEnv: EnvGetter,
  fetcher: typeof fetch = fetch,
): (request: Request) => Promise<boolean> {
  const configuredLimit = Number(getEnv("DEAL_INTEL_IP_PER_MINUTE") ?? "120");
  const perMinute = Number.isFinite(configuredLimit) && configuredLimit >= 0
    ? Math.floor(configuredLimit)
    : 120;

  return async (request: Request): Promise<boolean> => {
    if (perMinute === 0) return false;

    const supabaseUrl = getEnv("SUPABASE_URL")?.replace(/\/+$/, "") ?? "";
    const supabaseKey = getEnv("SUPABASE_ANON_KEY") ?? getEnv("SUPABASE_PUBLISHABLE_KEY") ?? "";
    const apiSecret = getEnv("DEAL_INTEL_API_SECRET")?.trim() ?? "";
    if (!supabaseUrl || !supabaseKey || !apiSecret) {
      throw new Error("Shared rate limiter is not configured.");
    }

    const keyHash = await hashClient(apiSecret, clientIp(request));
    const result = await fetcher(`${supabaseUrl}/rest/v1/rpc/check_edge_request_limit`, {
      method: "POST",
      headers: {
        apikey: supabaseKey,
        authorization: `Bearer ${supabaseKey}`,
        "content-type": "application/json",
      },
      body: JSON.stringify({
        secret: apiSecret,
        p_key_hash: keyHash,
        p_limit: perMinute,
        p_window_seconds: 60,
      }),
      signal: AbortSignal.timeout(4000),
    });
    if (!result.ok) throw new Error("Shared rate limiter RPC failed.");

    const allowed: unknown = await result.json();
    if (typeof allowed !== "boolean") throw new Error("Shared rate limiter returned an invalid response.");
    return !allowed;
  };
}
