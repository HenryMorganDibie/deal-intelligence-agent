import { assertEquals } from "jsr:@std/assert";
import { createHandler } from "./index.ts";

const env = (values: Record<string, string>) => (name: string) => values[name];
const configured = {
  SUPABASE_URL: "https://example.supabase.co/",
  SUPABASE_PUBLISHABLE_KEY: "public-test-key",
  DEAL_INTEL_API_SECRET: "server-only-test-secret",
  DEAL_INTEL_WEB_SECRET: "web-only-test-secret",
};

const trustedHeaders = (ip = "203.0.113.10") => ({
  "x-deal-intel-client": "web-only-test-secret",
  "x-deal-intel-client-ip": ip,
});


Deno.test("track rejects direct callers without the web proxy secret", async () => {
  let calls = 0;
  const handler = createHandler(env(configured), async () => {
    calls++;
    return new Response("null", { status: 200 });
  });
  const response = await handler(new Request("https://edge.test/track", {
    method: "POST",
    headers: { "x-deal-intel-client-ip": "203.0.113.10" },
    body: JSON.stringify({ v: "a".repeat(32), a: "deals_loaded" }),
  }));
  assertEquals(response.status, 401);
  assertEquals(await response.json(), { ok: false });
  assertEquals(calls, 0);
});

Deno.test("track refuses to start if the proxy secret is not configured", async () => {
  const handler = createHandler(env({ ...configured, DEAL_INTEL_WEB_SECRET: "" }), async () =>
    new Response("null", { status: 200 }));
  const response = await handler(new Request("https://edge.test/track", {
    method: "POST",
    headers: trustedHeaders(),
    body: JSON.stringify({ v: "a".repeat(32), a: "deals_loaded" }),
  }));
  assertEquals(response.status, 503);
});

Deno.test("track answers preflight without calling Supabase", async () => {
  let calls = 0;
  const handler = createHandler(env(configured), async () => {
    calls++;
    return new Response("{}");
  });
  const response = await handler(new Request("https://edge.test/track", { method: "OPTIONS" }));
  assertEquals(response.status, 204);
  assertEquals(calls, 0);
});

Deno.test("track rejects malformed and oversized payloads before RPC", async () => {
  let calls = 0;
  const handler = createHandler(env(configured), async () => {
    calls++;
    return new Response("{}");
  });
  const malformed = await handler(new Request("https://edge.test/track", {
    method: "POST", headers: trustedHeaders(), body: "{",
  }));
  const oversized = await handler(new Request("https://edge.test/track", {
    method: "POST", headers: trustedHeaders(), body: JSON.stringify({ v: "a".repeat(32), p: "/" + "x".repeat(1100) }),
  }));
  assertEquals(malformed.status, 200);
  assertEquals(await malformed.json(), { ok: false });
  assertEquals(oversized.status, 200);
  assertEquals(await oversized.json(), { ok: false });
  assertEquals(calls, 0);
});

Deno.test("track records visit and behavioral action using protected RPC calls", async () => {
  const calls: Array<{ url: string; body: Record<string, unknown>; headers: Headers }> = [];
  const handler = createHandler(env(configured), async (input, init) => {
    calls.push({
      url: String(input),
      body: JSON.parse(String(init?.body)),
      headers: new Headers(init?.headers),
    });
    return new Response("null", { status: 200 });
  });
  const response = await handler(new Request("https://edge.test/track", {
    method: "POST",
    headers: { "content-type": "text/plain", ...trustedHeaders() },
    body: JSON.stringify({
      v: "a".repeat(32), p: "/deals?source=home", a: "deal_opened",
      t: "deal-123", e: "123e4567-e89b-12d3-a456-426614174000", c: { source: "home" },
    }),
  }));
  assertEquals(response.status, 200);
  assertEquals(await response.json(), { ok: true });
  assertEquals(calls.length, 3);
  assertEquals(calls[0].url, "https://example.supabase.co/rest/v1/rpc/log_visit_with_source");
  assertEquals(calls[0].body.p_path, "/deals");
  assertEquals(calls[0].body.secret, "server-only-test-secret");
  assertEquals(calls[1].body.p_action, "deal_opened");
  assertEquals(calls[2].body.p_event_id, "123e4567-e89b-12d3-a456-426614174000");
  assertEquals(calls[0].headers.get("authorization"), "Bearer public-test-key");
});

Deno.test("track rejects unsupported actions without RPC calls", async () => {
  let calls = 0;
  const handler = createHandler(env(configured), async () => {
    calls++;
    return new Response("{}");
  });
  const response = await handler(new Request("https://edge.test/track", {
    method: "POST", headers: trustedHeaders(), body: JSON.stringify({ v: "a".repeat(32), a: "admin_delete_everything" }),
  }));
  assertEquals(response.status, 200);
  assertEquals(await response.json(), { ok: false });
  assertEquals(calls, 0);
});

Deno.test("track fails closed when RPC rejects the write", async () => {
  const handler = createHandler(env(configured), async () => new Response("{}", { status: 403 }));
  const response = await handler(new Request("https://edge.test/track", {
    method: "POST", headers: trustedHeaders(), body: JSON.stringify({ v: "a".repeat(32), a: "deals_loaded" }),
  }));
  assertEquals(response.status, 200);
  assertEquals(await response.json(), { ok: false });
});

Deno.test("track enforces the existing per-IP requests-per-minute limit", async () => {
  let rpcCalls = 0;
  let now = 60_000;
  const limitedEnv = env({ ...configured, DEAL_INTEL_IP_PER_MINUTE: "2" });
  const handler = createHandler(limitedEnv, async () => {
    rpcCalls++;
    return new Response("null", { status: 200 });
  }, () => now);
  const send = () => handler(new Request("https://edge.test/track", {
    method: "POST",
    headers: { ...trustedHeaders("203.0.113.10"), "x-forwarded-for": "198.51.100.99", "content-type": "text/plain" },
    body: JSON.stringify({ v: "a".repeat(32), a: "deals_loaded" }),
  }));

  assertEquals((await send()).status, 200);
  assertEquals((await send()).status, 200);
  const limited = await send();
  assertEquals(limited.status, 429);
  assertEquals(limited.headers.get("retry-after"), "60");
  assertEquals(await limited.json(), { detail: "Too many requests. Try again in a minute." });
  assertEquals(rpcCalls, 2);

  now += 60_000;
  assertEquals((await send()).status, 200);
  assertEquals(rpcCalls, 3);
});

Deno.test("track rate limit is isolated by client IP", async () => {
  const handler = createHandler(env({ ...configured, DEAL_INTEL_IP_PER_MINUTE: "1" }), async () =>
    new Response("null", { status: 200 }), () => 60_000);
  const send = (ip: string) => handler(new Request("https://edge.test/track", {
    method: "POST",
    headers: trustedHeaders(ip),
    body: JSON.stringify({ v: "a".repeat(32), a: "deals_loaded" }),
  }));
  assertEquals((await send("203.0.113.10")).status, 200);
  assertEquals((await send("203.0.113.10")).status, 429);
  assertEquals((await send("203.0.113.11")).status, 200);
});

Deno.test("track ignores spoofed X-Forwarded-For after proxy authentication", async () => {
  const handler = createHandler(env({ ...configured, DEAL_INTEL_IP_PER_MINUTE: "1" }), async () =>
    new Response("null", { status: 200 }), () => 60_000);
  const send = (spoofedIp: string) => handler(new Request("https://edge.test/track", {
    method: "POST",
    headers: {
      ...trustedHeaders("203.0.113.10"),
      "x-forwarded-for": spoofedIp,
    },
    body: JSON.stringify({ v: "a".repeat(32), a: "deals_loaded" }),
  }));
  assertEquals((await send("198.51.100.1")).status, 200);
  assertEquals((await send("198.51.100.2")).status, 429);
});
