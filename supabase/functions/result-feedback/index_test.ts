import { assertEquals } from "jsr:@std/assert";
import { createHandler } from "./index.ts";

const secret = "feedback-test-secret";
const configured = {
  SUPABASE_URL: "https://example.supabase.co/",
  SUPABASE_PUBLISHABLE_KEY: "public-test-key",
  DEAL_INTEL_API_SECRET: secret,
  DEAL_INTEL_WEB_SECRET: "feedback-web-secret",
};
const trustedHeaders = (ip = "203.0.113.7") => ({
  "x-deal-intel-client": "feedback-web-secret",
  "x-deal-intel-client-ip": ip,
});
const env = (values: Record<string, string>) => (name: string) => values[name];
const validBody = {
  result_type: "research",
  result_id: "123e4567-e89b-12d3-a456-426614174000",
  category: "unsupported_claim",
  note: "  Please verify the source.  ",
};

async function expectedClientHash(ip: string): Promise<string> {
  const digest = await crypto.subtle.digest("SHA-256", new TextEncoder().encode(`${secret}:${ip}`));
  return [...new Uint8Array(digest)].map((byte) => byte.toString(16).padStart(2, "0")).join("").slice(0, 32);
}


Deno.test("feedback rejects direct callers without the trusted proxy secret", async () => {
  let calls = 0;
  const handler = createHandler(env(configured), async () => {
    calls++;
    return Response.json("id");
  });
  const response = await handler(new Request("https://edge.test/result-feedback", {
    method: "POST",
    headers: { "x-deal-intel-client-ip": "203.0.113.7" },
    body: JSON.stringify(validBody),
  }));
  assertEquals(response.status, 401);
  assertEquals(await response.json(), { detail: "Not authorized." });
  assertEquals(calls, 0);
});

Deno.test("feedback preflight and validation do not call the database", async () => {
  let calls = 0;
  const handler = createHandler(env(configured), async () => {
    calls++;
    return Response.json("id");
  });
  const preflight = await handler(new Request("https://edge.test/result-feedback", { method: "OPTIONS" }));
  const invalid = await handler(new Request("https://edge.test/result-feedback", {
    method: "POST",
    headers: trustedHeaders(),
    body: JSON.stringify({ ...validBody, category: "arbitrary" }),
  }));
  assertEquals(preflight.status, 204);
  assertEquals(invalid.status, 422);
  assertEquals(calls, 0);
});

Deno.test("feedback submits the same validated fields and salted IP hash as FastAPI", async () => {
  let sent: Record<string, unknown> | null = null;
  const handler = createHandler(env(configured), async (_input, init) => {
    sent = JSON.parse(String(init?.body));
    return Response.json("f7f2cba1-5e20-4a68-94d4-2c3a7fdd8b62");
  });
  const response = await handler(new Request("https://edge.test/result-feedback", {
    method: "POST",
    headers: { ...trustedHeaders(), "x-forwarded-for": "198.51.100.200" },
    body: JSON.stringify(validBody),
  }));
  assertEquals(response.status, 201);
  assertEquals(await response.json(), { id: "f7f2cba1-5e20-4a68-94d4-2c3a7fdd8b62", status: "received" });
  assertEquals(sent, {
    secret,
    p_client_hash: await expectedClientHash("203.0.113.7"),
    p_result_type: "research",
    p_result_id: validBody.result_id,
    p_category: "unsupported_claim",
    p_note: "Please verify the source.",
  });
});

Deno.test("feedback preserves the database daily cap response", async () => {
  const handler = createHandler(env(configured), async () =>
    new Response("feedback_limit", { status: 400 }));
  const response = await handler(new Request("https://edge.test/result-feedback", {
    method: "POST", headers: trustedHeaders(), body: JSON.stringify(validBody),
  }));
  assertEquals(response.status, 429);
  assertEquals(await response.json(), { detail: "Feedback limit reached. Please try again tomorrow." });
});

Deno.test("feedback rejects malformed and oversized requests", async () => {
  let calls = 0;
  const handler = createHandler(env(configured), async () => {
    calls++;
    return Response.json("id");
  });
  for (const body of ["{", "x".repeat(5001), JSON.stringify({ ...validBody, result_id: "not-a-uuid" }),
    JSON.stringify({ ...validBody, note: "x".repeat(1001) })]) {
    const response = await handler(new Request("https://edge.test/result-feedback", { method: "POST", headers: trustedHeaders(), body }));
    assertEquals(response.status, 422);
  }
  assertEquals(calls, 0);
});
