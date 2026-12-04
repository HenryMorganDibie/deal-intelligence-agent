import {
  behavioralActions,
  eventIdPattern,
  parseTrackPayload,
  referrerPattern,
  utmPattern,
  validSource,
} from "./logic.ts";

const corsHeaders = {
  "access-control-allow-origin": "*",
  "access-control-allow-methods": "POST, OPTIONS",
  "access-control-allow-headers": "authorization, apikey, content-type, x-client-info",
  "access-control-max-age": "86400",
};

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

type EnvGetter = (name: string) => string | undefined;
type Fetcher = typeof fetch;
type Clock = () => number;

interface WindowCount {
  minute: number;
  count: number;
}

function clientIp(request: Request): string {
  // Only trust this header after authenticating the server-side web proxy below.
  return request.headers.get("x-deal-intel-client-ip")?.trim() || "unknown";
}

function constantTimeEqual(left: string, right: string): boolean {
  if (!left || left.length !== right.length) return false;
  let difference = 0;
  for (let index = 0; index < left.length; index++) {
    difference |= left.charCodeAt(index) ^ right.charCodeAt(index);
  }
  return difference === 0;
}

/** Factory keeps HTTP, RPC, and rate-limit behavior testable without a hosted project. */
export function createHandler(
  getEnv: EnvGetter,
  fetcher: Fetcher = fetch,
  clock: Clock = Date.now,
) {
  const windows = new Map<string, WindowCount>();
  const configuredLimit = Number(getEnv("DEAL_INTEL_IP_PER_MINUTE") ?? "120");
  const perMinute = Number.isFinite(configuredLimit) && configuredLimit >= 0
    ? Math.floor(configuredLimit)
    : 120;

  function isRateLimited(ip: string, now: number): boolean {
    if (perMinute === 0) return false;
    const minute = Math.floor(now / 60_000);
    const current = windows.get(ip);
    const count = current?.minute === minute ? current.count + 1 : 1;
    windows.set(ip, { minute, count });

    if (windows.size > 5000) {
      for (const [key, value] of windows) {
        if (value.minute !== minute) windows.delete(key);
      }
    }
    return count > perMinute;
  }

  return async (request: Request): Promise<Response> => {
    if (request.method === "OPTIONS") return new Response(null, { status: 204, headers: corsHeaders });
    if (request.method !== "POST") return json({ detail: "Method not allowed." }, 405);

    const webSecret = getEnv("DEAL_INTEL_WEB_SECRET")?.trim() ?? "";
    const presentedSecret = request.headers.get("x-deal-intel-client")?.trim() ?? "";
    if (!webSecret) return json({ ok: false }, 503);
    if (!constantTimeEqual(presentedSecret, webSecret)) return json({ ok: false }, 401);

    if (isRateLimited(clientIp(request), clock())) {
      return json(
        { detail: "Too many requests. Try again in a minute." },
        429,
        { "retry-after": "60" },
      );
    }

    const supabaseUrl = getEnv("SUPABASE_URL")?.replace(/\/+$/, "") ?? "";
    const supabaseKey = getEnv("SUPABASE_ANON_KEY") ?? getEnv("SUPABASE_PUBLISHABLE_KEY") ?? "";
    const apiSecret = getEnv("DEAL_INTEL_API_SECRET")?.trim() ?? "";
    if (!supabaseUrl || !supabaseKey || !apiSecret) return json({ ok: false });

    const parsed = parseTrackPayload(await request.text());
    // The existing FastAPI route acknowledges invalid beacons with {ok:false}, HTTP 200.
    if (!parsed.ok) return json({ ok: false });
    const { visitor, path, action, targetId, eventId, referrer, utmSource, utmMedium, utmCampaign, context } = parsed.value;

    const headers = {
      apikey: supabaseKey,
      authorization: `Bearer ${supabaseKey}`,
      "content-type": "application/json",
    };
    const rpc = async (name: string, args: Record<string, unknown>): Promise<Response> =>
      await fetcher(`${supabaseUrl}/rest/v1/rpc/${name}`, {
        method: "POST",
        headers,
        body: JSON.stringify({ secret: apiSecret, ...args }),
        signal: AbortSignal.timeout(9000),
      });

    try {
      if (path) {
        const response = await rpc("log_visit_with_source", {
          p_visitor: visitor,
          p_path: path.split("?")[0],
          p_referrer: validSource(referrer, referrerPattern),
          p_utm_source: validSource(utmSource, utmPattern),
          p_utm_medium: validSource(utmMedium, utmPattern),
          p_utm_campaign: validSource(utmCampaign, utmPattern),
        });
        if (!response.ok) return json({ ok: false });
      }

      if (action) {
        const response = await rpc("log_product_action", { p_visitor: visitor, p_action: action });
        if (!response.ok) return json({ ok: false });

        if (behavioralActions.has(action)) {
          const behavioral = await rpc("log_behavioral_event", {
            p_event_type: action,
            p_visitor: visitor,
            p_target_id: targetId || null,
            p_context: context,
            p_event_id: eventIdPattern.test(eventId) ? eventId : null,
          });
          if (!behavioral.ok) return json({ ok: false });
        }
      }
      return json({ ok: true });
    } catch {
      return json({ ok: false });
    }
  };
}

if (import.meta.main) Deno.serve(createHandler((name) => Deno.env.get(name)));
