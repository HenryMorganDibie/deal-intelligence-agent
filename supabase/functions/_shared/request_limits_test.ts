import { assertEquals } from "jsr:@std/assert";
import { clientIp, createIpRateLimiter } from "./request_limits.ts";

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

Deno.test("fixed-window limiter enforces the configured limit and resets next minute", () => {
  let now = 60_000;
  const limit = createIpRateLimiter((name) => name === "DEAL_INTEL_IP_PER_MINUTE" ? "2" : undefined, () => now);
  const request = new Request("https://edge.test", { headers: { "x-deal-intel-client-ip": "203.0.113.10" } });

  assertEquals(limit(request), false);
  assertEquals(limit(request), false);
  assertEquals(limit(request), true);
  now += 60_000;
  assertEquals(limit(request), false);
});

Deno.test("fixed-window limiter keeps separate counters per client IP", () => {
  const limit = createIpRateLimiter((name) => name === "DEAL_INTEL_IP_PER_MINUTE" ? "1" : undefined, () => 60_000);
  const first = new Request("https://edge.test", { headers: { "x-deal-intel-client-ip": "203.0.113.10" } });
  const second = new Request("https://edge.test", { headers: { "x-deal-intel-client-ip": "203.0.113.11" } });

  assertEquals(limit(first), false);
  assertEquals(limit(first), true);
  assertEquals(limit(second), false);
});

Deno.test("zero disables the fixed-window limiter and invalid settings use the safe default", () => {
  const disabled = createIpRateLimiter((name) => name === "DEAL_INTEL_IP_PER_MINUTE" ? "0" : undefined, () => 60_000);
  const fallback = createIpRateLimiter((name) => name === "DEAL_INTEL_IP_PER_MINUTE" ? "-5" : undefined, () => 60_000);
  const request = new Request("https://edge.test", { headers: { "x-deal-intel-client-ip": "203.0.113.10" } });

  for (let index = 0; index < 130; index++) assertEquals(disabled(request), false);
  for (let index = 0; index < 120; index++) assertEquals(fallback(request), false);
  assertEquals(fallback(request), true);
});
