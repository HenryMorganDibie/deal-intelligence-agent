import { createIpRateLimiter, type EnvGetter } from "../_shared/request_limits.ts";

const corsHeaders = {
  "access-control-allow-origin": "*",
  "access-control-allow-methods": "POST, OPTIONS",
  "access-control-allow-headers": "authorization, apikey, content-type, x-client-info",
  "access-control-max-age": "86400",
};

const uuidPattern = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;
type Fetcher = typeof fetch;

function constantTimeEqual(left: string, right: string): boolean {
  if (!left || left.length !== right.length) return false;
  let difference = 0;
  for (let index = 0; index < left.length; index++) {
    difference |= left.charCodeAt(index) ^ right.charCodeAt(index);
  }
  return difference === 0;
}

function json(body: unknown, status = 200, extraHeaders: Record<string, string> = {}): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: {
      ...corsHeaders,
      "content-type": "application/json; charset=utf-8",
      "cache-control": "no-store",
      ...extraHeaders,
    },
  });
}

/** Port of POST /api/plan-event. Account identity is injected only by the verified web proxy. */
export function createHandler(getEnv: EnvGetter, fetcher: Fetcher = fetch, clock: () => number = Date.now) {
  const isRateLimited = createIpRateLimiter(getEnv, fetcher, clock);

  return async (request: Request): Promise<Response> => {
    if (request.method === "OPTIONS") return new Response(null, { status: 204, headers: corsHeaders });
    if (request.method !== "POST") return json({ detail: "Method not allowed." }, 405);

    const webSecret = getEnv("DEAL_INTEL_WEB_SECRET")?.trim() ?? "";
    const presentedSecret = request.headers.get("x-deal-intel-client")?.trim() ?? "";
    if (!webSecret) return json({ ok: false }, 503);
    if (!constantTimeEqual(presentedSecret, webSecret)) return json({ detail: "Not authorized." }, 401);

    try {
      if (await isRateLimited(request)) {
        return json({ detail: "Too many requests. Try again in a minute." }, 429, { "retry-after": "60" });
      }
    } catch {
      // Plan-event analytics are intentionally fail-open, matching the existing Python endpoint.
      return json({ ok: true });
    }

    let body: Record<string, unknown>;
    try {
      const raw = await request.text();
      if (new TextEncoder().encode(raw).byteLength > 1000) return json({ detail: "Invalid request body." }, 422);
      const parsed: unknown = JSON.parse(raw || "{}");
      if (!parsed || typeof parsed !== "object" || Array.isArray(parsed)) {
        return json({ detail: "Invalid request body." }, 422);
      }
      body = parsed as Record<string, unknown>;
    } catch {
      return json({ detail: "Invalid request body." }, 422);
    }

    const event = body.event;
    const source = body.source === undefined ? "" : body.source;
    if (event !== "see_plans" || typeof source !== "string" || source.length > 40 || !/^[a-z0-9_-]*$/.test(source)) {
      return json({ detail: "Invalid plan event." }, 422);
    }

    const user = (request.headers.get("x-deal-intel-user") ?? "").trim().toLowerCase();
    if (!uuidPattern.test(user)) return json({ ok: true });

    const supabaseUrl = getEnv("SUPABASE_URL")?.replace(/\/+$/, "") ?? "";
    const supabaseKey = getEnv("SUPABASE_ANON_KEY") ?? getEnv("SUPABASE_PUBLISHABLE_KEY") ?? "";
    const apiSecret = getEnv("DEAL_INTEL_API_SECRET")?.trim() ?? "";
    if (!supabaseUrl || !supabaseKey || !apiSecret) return json({ ok: true });

    try {
      await fetcher(`${supabaseUrl}/rest/v1/rpc/record_plan_event`, {
        method: "POST",
        headers: {
          apikey: supabaseKey,
          authorization: `Bearer ${supabaseKey}`,
          "content-type": "application/json",
        },
        body: JSON.stringify({
          secret: apiSecret,
          p_user: user,
          p_event: event,
          p_detail: source || null,
        }),
        signal: AbortSignal.timeout(5000),
      });
      // Analytics must never break the plan page; match src.plans.record's fail-open behavior.
      return json({ ok: true });
    } catch {
      return json({ ok: true });
    }
  };
}

if (import.meta.main) Deno.serve(createHandler((name) => Deno.env.get(name)));
