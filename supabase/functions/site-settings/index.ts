import { defaultSiteSettings, normalizeSiteSettings } from "./logic.ts";

const corsHeaders = {
  "access-control-allow-origin": "*",
  "access-control-allow-methods": "GET, OPTIONS",
  "access-control-allow-headers": "authorization, apikey, content-type, x-client-info",
  "access-control-max-age": "86400",
};

function response(body: unknown, status: number, cacheControl: string): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: {
      ...corsHeaders,
      "content-type": "application/json; charset=utf-8",
      "cache-control": cacheControl,
    },
  });
}

type EnvGetter = (name: string) => string | undefined;
type Fetcher = typeof fetch;

/** Factory makes the HTTP contract testable without a hosted Supabase project. */
export function createHandler(getEnv: EnvGetter, fetcher: Fetcher = fetch) {
  return async (request: Request): Promise<Response> => {
    if (request.method === "OPTIONS") return new Response(null, { status: 204, headers: corsHeaders });
    if (request.method !== "GET") {
      return response({ detail: "Method not allowed." }, 405, "no-store");
    }

    const supabaseUrl = getEnv("SUPABASE_URL")?.replace(/\/+$/, "") ?? "";
    const supabaseKey = getEnv("SUPABASE_ANON_KEY") ?? getEnv("SUPABASE_PUBLISHABLE_KEY") ?? "";
    if (!supabaseUrl || !supabaseKey) return response(defaultSiteSettings, 200, "public, max-age=60");

    try {
      const result = await fetcher(`${supabaseUrl}/rest/v1/rpc/site_settings_public`, {
        method: "POST",
        headers: {
          apikey: supabaseKey,
          authorization: `Bearer ${supabaseKey}`,
          "content-type": "application/json",
        },
        body: "{}",
        signal: AbortSignal.timeout(4000),
      });
      if (!result.ok) return response(defaultSiteSettings, 200, "public, max-age=60");

      const data: unknown = await result.json();
      return response(normalizeSiteSettings(data), 200, "public, max-age=60");
    } catch {
      return response(defaultSiteSettings, 200, "public, max-age=60");
    }
  };
}

if (import.meta.main) if (import.meta.main) if (import.meta.main) Deno.serve(createHandler((name) => Deno.env.get(name)));
