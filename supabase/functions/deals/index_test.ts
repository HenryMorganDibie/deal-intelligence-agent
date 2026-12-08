import { assertEquals } from "jsr:@std/assert";
import { createHandler } from "./index.ts";

const secret = "ci-only-api-secret";
const env = (overrides: Record<string, string> = {}) => {
  const values: Record<string, string> = {
    DEAL_INTEL_API_SECRET: secret,
    DEAL_INTEL_WEB_SECRET: "ci-only-web-secret",
    SUPABASE_URL: "https://project.supabase.co",
    SUPABASE_PUBLISHABLE_KEY: "sb_publishable_test",
    DEAL_INTEL_IP_PER_MINUTE: "120",
    ...overrides,
  };
  return (name: string) => values[name];
};

const deals = [
  {
    id: "1",
    record_type: "transaction",
    headline: "Acme raises $10m",
    target: "Acme Plc",
    buyer: "Investor A",
    investors: ["Investor B"],
    countries: ["NG"],
    deal_type: "equity_funding",
    sector: "Fintech",
    announced: "2026-11-01",
    amount_usd: 10_000_000,
    sources: [{ title: "Acme raises $10 million in Nigeria", publisher: "Reuters" }],
  },
  {
    id: "2",
    record_type: "transaction",
    headline: "Kenyan bank acquired",
    target: "Beta Bank",
    countries: ["KE"],
    deal_type: "acquisition",
    sector: "Banking",
    announced: "2026-10-01",
    amount_usd: 20_000_000,
    sources: [],
  },
  {
    id: "3",
    record_type: "investment_opportunity",
    headline: "Project seeking investors",
    target: "Gamma",
    countries: ["NG"],
    deal_type: "equity_funding",
    sector: "Fintech",
    announced: "2026-12-01",
    amount_usd: 8_000_000,
  },
];

function makeRequest(url: string, init: RequestInit = {}) {
  const headers = new Headers(init.headers);
  if (!headers.has("x-deal-intel-client")) headers.set("x-deal-intel-client", "ci-only-web-secret");
  return new Request(url, { ...init, headers });
}

function fetcherFor(rows = deals, fail = false) {
  return async (input: RequestInfo | URL, init?: RequestInit): Promise<Response> => {
    const url = String(input);
    if (url.endsWith("/list_visible_page")) {
      if (fail) return new Response("private error", { status: 500 });
      return new Response(JSON.stringify({ max_id: "3", rows }), {
        status: 200,
        headers: { "content-type": "application/json" },
      });
    }
    if (url.endsWith("/behavioral_signal_stats")) {
      return new Response(JSON.stringify({ top_deals: [] }), {
        status: 200,
        headers: { "content-type": "application/json" },
      });
    }
    throw new Error("Unexpected RPC: " + url);
  };
}

Deno.test("deals returns the existing API response shape and uses the visible-page RPC", async () => {
  let rpcBody: Record<string, unknown> = {};
  const fetcher = async (input: RequestInfo | URL, init?: RequestInit) => {
    if (String(input).endsWith("/list_visible_page")) {
      rpcBody = JSON.parse(String(init?.body));
      return new Response(JSON.stringify({ max_id: "3", rows: deals }), {
        status: 200,
        headers: { "content-type": "application/json" },
      });
    }
    return new Response(JSON.stringify({ top_deals: [] }), { status: 200 });
  };
  const handler = createHandler(env(), fetcher, async () => false);
  const response = await handler(makeRequest(
    "https://edge.test/functions/v1/deals?country=NG&type=equity_funding&sector=Fintech&q=acme&investor=Investor%20B&min_usd=5000000&chronological=true",
  ));
  assertEquals(response.status, 200);
  assertEquals(response.headers.get("cache-control"), "public, max-age=0, s-maxage=60");
  assertEquals(rpcBody.p_kind, "deals");
  assertEquals(rpcBody.p_since, "2010-01-01");
  assertEquals(rpcBody.p_limit, 1000);
  const payload = await response.json();
  assertEquals(payload.total_in_database, 2);
  assertEquals(payload.total_matching, 1);
  assertEquals(payload.count, 1);
  assertEquals(payload.deals[0].id, "1");
});

Deno.test("deals fails closed when the API secret is missing", async () => {
  const handler = createHandler(env({ DEAL_INTEL_API_SECRET: "" }), fetcherFor(), async () => false);
  assertEquals((await handler(makeRequest("https://edge.test/functions/v1/deals"))).status, 503);
});

Deno.test("deals rejects invalid country codes before reading data", async () => {
  let called = false;
  const handler = createHandler(env(), async () => {
    called = true;
    return new Response("{}", { status: 200 });
  }, async () => false);
  assertEquals((await handler(makeRequest("https://edge.test/functions/v1/deals?country=ZZZ"))).status, 404);
  assertEquals(called, false);
});

Deno.test("deals rejects invalid pagination before reading data", async () => {
  let called = false;
  const handler = createHandler(env(), async () => {
    called = true;
    return new Response("{}", { status: 200 });
  }, async () => false);
  assertEquals((await handler(makeRequest("https://edge.test/functions/v1/deals?limit=101"))).status, 400);
  assertEquals(called, false);
});

Deno.test("deals rejects direct calls without the trusted web-proxy secret", async () => {
  let called = false;
  const handler = createHandler(env(), async () => {
    called = true;
    return new Response("{}", { status: 200 });
  }, async () => false);
  const response = await handler(new Request("https://edge.test/functions/v1/deals"));
  assertEquals(response.status, 401);
  assertEquals(called, false);
});

Deno.test("deals applies IP rate limiting", async () => {
  const handler = createHandler(env(), fetcherFor(), async () => true);
  assertEquals((await handler(makeRequest("https://edge.test/functions/v1/deals"))).status, 429);
});

Deno.test("deals maps RPC failures to a generic 502", async () => {
  const handler = createHandler(env(), fetcherFor(deals, true), async () => false);
  const response = await handler(makeRequest("https://edge.test/functions/v1/deals?chronological=true"));
  assertEquals(response.status, 502);
  assertEquals(await response.json(), { detail: "Data store unavailable." });
});

Deno.test("deals supports CORS preflight and rejects writes", async () => {
  const handler = createHandler(env(), fetcherFor(), async () => false);
  assertEquals((await handler(makeRequest("https://edge.test/functions/v1/deals", { method: "OPTIONS" }))).status, 204);
  assertEquals((await handler(makeRequest("https://edge.test/functions/v1/deals", { method: "POST" }))).status, 405);
});
