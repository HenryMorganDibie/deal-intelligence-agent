import { createIpRateLimiter, clientIp, type EnvGetter } from "../_shared/request_limits.ts";

const corsHeaders = {
  "access-control-allow-origin": "*",
  "access-control-allow-methods": "POST, OPTIONS",
  "access-control-allow-headers": "authorization, apikey, content-type, x-client-info",
  "access-control-max-age": "86400",
};

const resultTypes = new Set(["brief", "research", "country_report", "sector_report"]);
const categories = new Set([
  "incorrect_signal", "wrong_company", "missed_event",
  "unsupported_claim", "outdated_data", "other",
]);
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

function json(body: unknown, status: number, extraHeaders: Record<string, string> = {}): Response {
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

async function clientHash(secret: string, ip: string): Promise<string> {
  const digest = await crypto.subtle.digest("SHA-256", new TextEncoder().encode(`${secret}:${ip}`));
  return [...new Uint8Array(digest)].map((byte) => byte.toString(16).padStart(2, "0")).join("").slice(0, 32);
}

/** Port of POST /api/feedback; daily abuse limits remain enforced by the existing database RPC. */
export function createHandler(getEnv: EnvGetter, fetcher: Fetcher = fetch, clock: () => number = Date.now) {
  const isRateLimited = createIpRateLimiter(getEnv, fetcher, clock);

  return async (request: Request): Promise<Response> => {
    if (request.method === "OPTIONS") return new Response(null, { status: 204, headers: corsHeaders });
    if (request.method !== "POST") return json({ detail: "Method not allowed." }, 405);

    const webSecret = getEnv("DEAL_INTEL_WEB_SECRET")?.trim() ?? "";
    const presentedSecret = request.headers.get("x-deal-intel-client")?.trim() ?? "";
    if (!webSecret) return json({ detail: "Feedback is not configured." }, 503);
    if (!constantTimeEqual(presentedSecret, webSecret)) return json({ detail: "Not authorized." }, 401);

    try {
      if (await isRateLimited(request)) {
        return json(
          { detail: "Too many requests. Try again in a minute." },
          429,
          { "retry-after": "60" },
        );
      }
    } catch {
      return json({ detail: "Feedback is unavailable." }, 503);
    }

    const supabaseUrl = getEnv("SUPABASE_URL")?.replace(/\/+$/, "") ?? "";
    const supabaseKey = getEnv("SUPABASE_ANON_KEY") ?? getEnv("SUPABASE_PUBLISHABLE_KEY") ?? "";
    const apiSecret = getEnv("DEAL_INTEL_API_SECRET")?.trim() ?? "";
    if (!supabaseUrl || !supabaseKey || !apiSecret) {
      return json({ detail: "Feedback is not configured." }, 503);
    }

    let body: Record<string, unknown>;
    try {
      const raw = await request.text();
      if (new TextEncoder().encode(raw).byteLength > 5000) return json({ detail: "Invalid request body." }, 422);
      const parsed: unknown = JSON.parse(raw || "{}");
      if (!parsed || typeof parsed !== "object" || Array.isArray(parsed)) {
        return json({ detail: "Invalid request body." }, 422);
      }
      body = parsed as Record<string, unknown>;
    } catch {
      return json({ detail: "Invalid request body." }, 422);
    }

    const resultType = String(body.result_type ?? "");
    const resultId = String(body.result_id ?? "");
    const category = String(body.category ?? "");
    const noteValue = body.note ?? "";
    if (
      !resultTypes.has(resultType) ||
      !uuidPattern.test(resultId) ||
      !categories.has(category) ||
      typeof noteValue !== "string" ||
      noteValue.length > 1000
    ) {
      return json({ detail: "Invalid feedback details." }, 422);
    }

    try {
      const hash = await clientHash(apiSecret, clientIp(request));
      const result = await fetcher(`${supabaseUrl}/rest/v1/rpc/submit_result_feedback`, {
        method: "POST",
        headers: {
          apikey: supabaseKey,
          authorization: `Bearer ${supabaseKey}`,
          "content-type": "application/json",
        },
        body: JSON.stringify({
          secret: apiSecret,
          p_client_hash: hash,
          p_result_type: resultType,
          p_result_id: resultId.toLowerCase(),
          p_category: category,
          p_note: noteValue.trim(),
        }),
        signal: AbortSignal.timeout(15000),
      });

      if (!result.ok) {
        const errorText = await result.text();
        if (errorText.includes("feedback_limit")) {
          return json({ detail: "Feedback limit reached. Please try again tomorrow." }, 429);
        }
        return json({ detail: "Feedback could not be saved." }, 502);
      }

      return json({ id: await result.json(), status: "received" }, 201);
    } catch {
      return json({ detail: "Feedback could not be saved." }, 502);
    }
  };
}

if (import.meta.main) Deno.serve(createHandler((name) => Deno.env.get(name)));
