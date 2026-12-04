import { assertEquals, assertRejects } from "jsr:@std/assert";
import { clientIp, createIpRateLimiter } from "./request_limits.ts";

const baseEnv = (overrides: Record<string, string> = {}) => {
  const values: Record<string, string> = {
    SUPABASE_URL: "https://example.supabase.co/",
    SUPABASE_PUBLISHABLE_KEY: "public-test-key",
    DEAL_INTEL_API_SECRET: "server-only-test-secret",
    DEAL_INTEL_IP_PER_MINUTE: "120",
    ...overrides,
  };
  return (name: string) => values[name];
};

Deno.test("client IP prefers the authenticated proxy-supplied address", () => {
  const request = new Request("https://edge.test/track", {
    headers: {
      "x-deal-intel-client-ip": "203.0.113.10",
      "x-forwarded-for": "198.51.100.99",
      "x-real-ip": "192.0.2.20",
    },
  });
  assertEquals(clientIp(request), "203.0.113.10");
});

Deno.test("client IP falls back to forwarded and real IP headers", () => {
  assertEquals(
    clientIp(new Request("https://edge.test", { headers: { "x-forwarded-for": "198.51.100.10, 10.0.0.1" } })),
    "198.51.100.10",
  );
  assertEquals(
    clientIp(new Request("https://edge.test", { headers: { "x-real-ip": "192.0.2.10" } })),
    "192.0.2.10",
  );
});

Deno.test("client IP rejects malformed proxy-supplied values", () => {
  const request = new Request("https://edge.test", {
    headers: {
      "x-deal-intel-client-ip": "not an address",
      "x-forwarded-for": "198.51.100.10",
    },
  });
  assertEquals(clientIp(request), "198.51.100.10");
});

Deno.test("shared limiter sends only a keyed IP hash to the atomic RPC", async () => {
  let sentUrl = "";
  let sentBody: Record<string, unknown> = {};
  const limiter = createIpRateLimiter(baseEnv({ DEAL_INTEL_SHARED_RATE_LIMIT_ENABLED: "1" }), async (input, init) => {
    sentUrl = String(input);
    sentBody = JSON.parse(String(init?.body));
    return Response.json(true);
  });
  const request = new Request("https://edge.test/track", {
    headers: { "x-deal-intel-client-ip": "203.0.113.10" },
  });

  assertEquals(await limiter(request), false);
  assertEquals(sentUrl, "https://example.supabase.co/rest/v1/rpc/check_edge_request_limit");
  assertEquals(sentBody.secret, "server-only-test-secret");
  assertEquals(sentBody.p_limit, 120);
  assertEquals(sentBody.p_window_seconds, 60);
  assertEquals(typeof sentBody.p_key_hash, "string");
  assertEquals((sentBody.p_key_hash as string).length, 64);
  assertEquals(JSON.stringify(sentBody).includes("203.0.113.10"), false);
});

Deno.test("shared limiter returns limited when the database says the bucket is full", async () => {
  const limiter = createIpRateLimiter(baseEnv({ DEAL_INTEL_IP_PER_MINUTE: "2", DEAL_INTEL_SHARED_RATE_LIMIT_ENABLED: "1" }), async () =>
    Response.json(false));
  const request = new Request("https://edge.test", {
    headers: { "x-deal-intel-client-ip": "203.0.113.10" },
  });
  assertEquals(await limiter(request), true);
});

Deno.test("shared limiter uses a distinct hash for each IP", async () => {
  const hashes: string[] = [];
  const limiter = createIpRateLimiter(baseEnv({ DEAL_INTEL_SHARED_RATE_LIMIT_ENABLED: "1" }), async (_input, init) => {
    hashes.push(String(JSON.parse(String(init?.body)).p_key_hash));
    return Response.json(true);
  });
  for (const ip of ["203.0.113.10", "203.0.113.11"]) {
    await limiter(new Request("https://edge.test", {
      headers: { "x-deal-intel-client-ip": ip },
    }));
  }
  assertEquals(hashes.length, 2);
  assertEquals(hashes[0] === hashes[1], false);
});

Deno.test("shared limiter fails closed if the database RPC is unavailable", async () => {
  const limiter = createIpRateLimiter(baseEnv({ DEAL_INTEL_SHARED_RATE_LIMIT_ENABLED: "1" }), async () => new Response("unavailable", { status: 503 }));
  await assertRejects(
    () => limiter(new Request("https://edge.test", { headers: { "x-deal-intel-client-ip": "203.0.113.10" } })),
    Error,
    "RPC failed",
  );
});

Deno.test("zero disables the shared limiter without requiring database credentials", async () => {
  const limiter = createIpRateLimiter((name) => name === "DEAL_INTEL_IP_PER_MINUTE" ? "0" : undefined);
  assertEquals(await limiter(new Request("https://edge.test")), false);
});

Deno.test("local compatibility limiter remains available until the SQL migration is deployed", async () => {
  let now = 60_000;
  const limiter = createIpRateLimiter(
    (name) => name === "DEAL_INTEL_IP_PER_MINUTE" ? "2" : undefined,
    fetch,
    () => now,
  );
  const request = new Request("https://edge.test", {
    headers: { "x-deal-intel-client-ip": "203.0.113.10" },
  });
  assertEquals(await limiter(request), false);
  assertEquals(await limiter(request), false);
  assertEquals(await limiter(request), true);
  now += 60_000;
  assertEquals(await limiter(request), false);
});
