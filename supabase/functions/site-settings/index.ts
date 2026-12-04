const corsHeaders = {
  "access-control-allow-origin": "*",
  "access-control-allow-methods": "GET, OPTIONS",
  "access-control-allow-headers": "authorization, apikey, content-type, x-client-info",
  "access-control-max-age": "86400",
};

type EnvReader = (name: string) => string | undefined;
type Fetcher = typeof fetch;

const defaults = {
  announcement: { on: false },
  signups: { open: true },
  ai: { on: true },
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

export function createHandler(
  env: EnvReader = (name) => Deno.env.get(name),
  fetcher: Fetcher = fetch,
): (request: Request) => Promise<Response> {
  return async (request: Request): Promise<Response> => {
    if (request.method === "OPTIONS") return new Response(null, { status: 204, headers: corsHeaders });
    if (request.method !== "GET") return response({ detail: "Method not allowed." }, 405, "no-store");

    const supabaseUrl = env("SUPABASE_URL")?.replace(/\/+$/, "") ?? "";
    const supabaseKey = env("SUPABASE_ANON_KEY") ?? env("SUPABASE_PUBLISHABLE_KEY") ?? "";
    if (!supabaseUrl || !supabaseKey) return response(defaults, 200, "public, max-age=60");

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
      if (!result.ok) return response(defaults, 200, "public, max-age=60");

      const data: unknown = await result.json();
      if (!data || typeof data !== "object" || Array.isArray(data)) {
        return response(defaults, 200, "public, max-age=60");
      }
      return response({ ...defaults, ...data }, 200, "public, max-age=60");
    } catch {
      // Match the current Python endpoint: return safe defaults if the database is unavailable.
      return response(defaults, 200, "public, max-age=60");
    }
  };
}

if (import.meta.main) Deno.serve(createHandler());
