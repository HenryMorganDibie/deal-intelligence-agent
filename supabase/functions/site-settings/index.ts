const corsHeaders = {
  "access-control-allow-origin": "*",
  "access-control-allow-methods": "GET, OPTIONS",
  "access-control-allow-headers": "authorization, apikey, content-type, x-client-info",
  "access-control-max-age": "86400",
};

Deno.serve(async (request: Request) => {
  if (request.method === "OPTIONS") return new Response(null, { status: 204, headers: corsHeaders });
  if (request.method !== "GET") {
    return new Response(JSON.stringify({ detail: "Method not allowed." }), {
      status: 405,
      headers: { ...corsHeaders, "content-type": "application/json" },
    });
  }

  const supabaseUrl = Deno.env.get("SUPABASE_URL")?.replace(/\/+$/, "") ?? "";
  const supabaseKey = Deno.env.get("SUPABASE_ANON_KEY") ?? Deno.env.get("SUPABASE_PUBLISHABLE_KEY") ?? "";
  if (!supabaseUrl || !supabaseKey) {
    return new Response(JSON.stringify({ detail: "Settings are unavailable." }), {
      status: 503,
      headers: { ...corsHeaders, "content-type": "application/json", "cache-control": "no-store" },
    });
  }

  try {
    const response = await fetch(`${supabaseUrl}/rest/v1/rpc/site_settings_public`, {
      method: "POST",
      headers: {
        apikey: supabaseKey,
        authorization: `Bearer ${supabaseKey}`,
        "content-type": "application/json",
      },
      body: "{}",
      signal: AbortSignal.timeout(4000),
    });
    if (!response.ok) {
      return new Response(JSON.stringify({ detail: "Settings are unavailable." }), {
        status: 502,
        headers: { ...corsHeaders, "content-type": "application/json", "cache-control": "no-store" },
      });
    }
    const data: unknown = await response.json();
    if (!data || typeof data !== "object" || Array.isArray(data)) {
      return new Response(JSON.stringify({ detail: "Settings are unavailable." }), {
        status: 502,
        headers: { ...corsHeaders, "content-type": "application/json", "cache-control": "no-store" },
      });
    }
    return new Response(JSON.stringify(data), {
      status: 200,
      headers: { ...corsHeaders, "content-type": "application/json; charset=utf-8", "cache-control": "public, max-age=60" },
    });
  } catch {
    return new Response(JSON.stringify({ detail: "Settings are unavailable." }), {
      status: 502,
      headers: { ...corsHeaders, "content-type": "application/json", "cache-control": "no-store" },
    });
  }
});
