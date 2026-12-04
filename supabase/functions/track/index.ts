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

function json(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { ...corsHeaders, "content-type": "application/json; charset=utf-8", "cache-control": "no-store" },
  });
}

Deno.serve(async (request: Request) => {
  if (request.method === "OPTIONS") return new Response(null, { status: 204, headers: corsHeaders });
  if (request.method !== "POST") return json({ detail: "Method not allowed." }, 405);

  const supabaseUrl = Deno.env.get("SUPABASE_URL")?.replace(/\\/+$/, "") ?? "";
  const supabaseKey = Deno.env.get("SUPABASE_ANON_KEY") ?? Deno.env.get("SUPABASE_PUBLISHABLE_KEY") ?? "";
  const apiSecret = Deno.env.get("DEAL_INTEL_API_SECRET")?.trim() ?? "";
  if (!supabaseUrl || !supabaseKey || !apiSecret) return json({ ok: false }, 503);

  const parsed = parseTrackPayload(await request.text());
  if (!parsed.ok) return json({ ok: false }, parsed.status);
  const { visitor, path, action, targetId, eventId, referrer, utmSource, utmMedium, utmCampaign, context } = parsed.value;

  const headers = {
    apikey: supabaseKey,
    authorization: `Bearer ${supabaseKey}`,
    "content-type": "application/json",
  };
  const rpc = async (name: string, args: Record<string, unknown>): Promise<Response> =>
    await fetch(`${supabaseUrl}/rest/v1/rpc/${name}`, {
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
});
