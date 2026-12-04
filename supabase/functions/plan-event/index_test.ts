import { assertEquals } from "jsr:@std/assert";
import { createHandler } from "./index.ts";

const configured = {
  SUPABASE_URL: "https://example.supabase.co/",
  SUPABASE_PUBLISHABLE_KEY: "public-test-key",
  DEAL_INTEL_API_SECRET: "plan-api-secret",
  DEAL_INTEL_WEB_SECRET: "plan-web-secret",
};
const env = (values: Record<string, string>) => (name: string) => values[name];
const headers = {
  "x-deal-intel-client": "plan-web-secret",
  "x-deal-intel-client-ip": "203.0.113.20",
};
const account = "123e4567-e89b-12d3-a456-426614174000";

Deno.test("plan event rejects untrusted callers and missing proxy configuration", async () => {
  let calls = 0;
  const handler = createHandler(env(configured), async () => {
    calls++;
    return new Response("null");
  });
  const denied = await handler(new Request("https://edge.test/plan-event", {
    method: "POST", body: JSON.stringify({ event: "see_plans" }),
  }));
  const unconfigured = createHandler(env({ ...configured, DEAL_INTEL_WEB_SECRET: "" }));
  const unavailable = await unconfigured(new Request("https://edge.test/plan-event", {
    method: "POST", headers, body: JSON.stringify({ event: "see_plans" }),
  }));
  assertEquals(denied.status, 401);
  assertEquals(unavailable.status, 503);
  assertEquals(calls, 0);
});

Deno.test("plan event validates the one permitted event and source shape", async () => {
  let calls = 0;
  const handler = createHandler(env(configured), async () => {
    calls++;
    return new Response("null");
  });
  for (const body of [
    { event: "paid" },
    { event: "see_plans", source: "source with spaces" },
    { event: "see_plans", source: "x".repeat(41) },
    { event: "see_plans", source: 123 },
  ]) {
    const response = await handler(new Request("https://edge.test/plan-event", {
      method: "POST", headers, body: JSON.stringify(body),
    }));
    assertEquals(response.status, 422);
  }
  assertEquals(calls, 0);
});

Deno.test("plan event forwards verified account and source to the existing RPC", async () => {
  let target = "";
  let sent: Record<string, unknown> | null = null;
  const sentHeaders: Headers[] = [];
  const handler = createHandler(env(configured), async (input, init) => {
    target = String(input);
    sent = JSON.parse(String(init?.body));
    sentHeaders.push(new Headers(init?.headers));
    return new Response("null", { status: 200 });
  });
  const response = await handler(new Request("https://edge.test/plan-event", {
    method: "POST",
    headers: { ...headers, "x-deal-intel-user": account },
    body: JSON.stringify({ event: "see_plans", source: "screener" }),
  }));
  assertEquals(response.status, 200);
  assertEquals(await response.json(), { ok: true });
  assertEquals(target, "https://example.supabase.co/rest/v1/rpc/record_plan_event");
  assertEquals(sent, {
    secret: "plan-api-secret",
    p_user: account,
    p_event: "see_plans",
    p_detail: "screener",
  });
  assertEquals(sentHeaders[0]?.get("authorization"), "Bearer public-test-key");
});

Deno.test("plan event is a no-op without a verified account and fails open on RPC errors", async () => {
  let calls = 0;
  const handler = createHandler(env(configured), async () => {
    calls++;
    return new Response("database unavailable", { status: 500 });
  });
  const anonymous = await handler(new Request("https://edge.test/plan-event", {
    method: "POST", headers, body: JSON.stringify({ event: "see_plans" }),
  }));
  const signedIn = await handler(new Request("https://edge.test/plan-event", {
    method: "POST",
    headers: { ...headers, "x-deal-intel-user": account },
    body: JSON.stringify({ event: "see_plans" }),
  }));
  assertEquals(await anonymous.json(), { ok: true });
  assertEquals(await signedIn.json(), { ok: true });
  assertEquals(calls, 1);
});
