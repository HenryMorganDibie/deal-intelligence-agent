const corsHeaders = {
  "access-control-allow-origin": "*",
  "access-control-allow-methods": "POST, OPTIONS",
  "access-control-allow-headers": "authorization, apikey, content-type, x-client-info",
  "access-control-max-age": "86400",
};

type EnvReader = (name: string) => string | undefined;
type Fetcher = typeof fetch;

const visitorPattern = /^[a-z0-9]{8,40}$/;
const referrerPattern = /^[a-z0-9.-]{1,100}$/;
const utmPattern = /^[A-Za-z0-9._+-]{1,60}$/;
const eventIdPattern = /^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}$/;
const productActions = new Set([
  "deals_loaded", "investors_loaded", "events_loaded", "risk_data_loaded",
  "company_data_loaded", "watchlists_used", "brief_opened", "performance_data_loaded",
  "deal_search_submitted", "deal_opened", "research_submitted", "market_brief_opened", "deal_impression",
]);
const behavioralActions = new Set([
  "deal_search_submitted", "deal_opened", "research_submitted", "market_brief_opened", "deal_impression",
]);

function json(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { ...corsHeaders, "content-type": "application/json; charset=utf-8", "cache-control": "no-store" },
  });
}

function validSource(value: unknown, pattern: RegExp): string | null {
  const candidate = String(value ?? "");
  return pattern.test(candidate) ? candidate : null;
}

export function createHandler(
  env: EnvReader = (name) => Deno.env.get(name),
  fetcher: Fetcher = fetch,
): (request: Request) => Promise<Response> {
  return async (request: Request): Promise<Response> => {
    if (request.method === "OPTIONS") return new Response(null, { status: 204, headers: corsHeaders });
    if (request.method !== "POST") return json({ detail: "Method not allowed." }, 405);

    const supabaseUrl = env("SUPABASE_URL")?.replace(/\/+$/, "") ?? "";
    const supabaseKey = env("SUPABASE_ANON_KEY") ?? env("SUPABASE_PUBLISHABLE_KEY") ?? "";
    const apiSecret = env("DEAL_INTEL_API_SECRET")?.trim() ?? "";
    if (!supabaseUrl || !supabaseKey || !apiSecret) return json({ ok: false }, 503);

    const raw = await request.text();
    if (new TextEncoder().encode(raw).byteLength > 1000) return json({ ok: false }, 413);

    let body: Record<string, unknown>;
    try {
      const parsed: unknown = JSON.parse(raw || "{}");
      if (!parsed || typeof parsed !== "object" || Array.isArray(parsed)) return json({ ok: false }, 400);
      body = parsed as Record<string, unknown>;
    } catch {
      return json({ ok: false }, 400);
    }

    const visitor = String(body.v ?? "");
    const path = String(body.p ?? "");
    const action = String(body.a ?? "");
    const targetId = String(body.t ?? "").slice(0, 160);
    const eventId = String(body.e ?? "");
    const referrer = String(body.r ?? "").toLowerCase();
    const utmSource = String(body.us ?? "");
    const utmMedium = String(body.um ?? "");
    const utmCampaign = String(body.uc ?? "");

    let context: unknown = body.c ?? {};
    try {
      if (typeof context === "string") context = JSON.parse(context);
    } catch {
      return json({ ok: false });
    }

    if (!visitorPattern.test(visitor)) return json({ ok: false });
    if (path && !(path.startsWith("/") && path.length <= 200)) return json({ ok: false });
    if (action && !productActions.has(action)) return json({ ok: false });
    if (!path && !action) return json({ ok: false });
    if (!context || typeof context !== "object" || Array.isArray(context) ||
        new TextEncoder().encode(JSON.stringify(context)).byteLength > 1200) return json({ ok: false });
    if ([...targetId].some((char) => char.charCodeAt(0) < 32)) return json({ ok: false });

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
      return json({ ok: false }, 502);
    }
  };
}

if (import.meta.main) Deno.serve(createHandler());
