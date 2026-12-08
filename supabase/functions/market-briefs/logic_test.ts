import { assertEquals } from "jsr:@std/assert";
import { createHandler } from "./index.ts";

const id = "d7d4f6b2-89f1-4ad2-a0a7-2c8d6c6c1234";
const env = (name: string) => ({
  SUPABASE_URL: "https://project.supabase.co",
  SUPABASE_PUBLISHABLE_KEY: "sb_publishable_test",
} as Record<string, string>)[name];

Deno.test("market-briefs list wraps the public RPC result", async () => {
  let url = "";
  let body: Record<string, unknown> = {};
  const handler = createHandler(env, async (input, init) => {
    url = String(input);
    body = JSON.parse(String(init?.body));
    return new Response(JSON.stringify([{ id, title: "Africa market brief" }]), {
      status: 200,
      headers: { "content-type": "application/json" },
    });
  });
  const response = await handler(new Request("https://edge.test/functions/v1/market-briefs"));
  assertEquals(response.status, 200);
  assertEquals(response.headers.get("cache-control"), "public, max-age=0, s-maxage=300");
  assertEquals(url, "https://project.supabase.co/rest/v1/rpc/list_market_briefs");
  assertEquals(body, { p_limit: 20 });
  assertEquals(await response.json(), { briefs: [{ id, title: "Africa market brief" }] });
});

Deno.test("market-briefs detail maps the RPC row to the existing API contract", async () => {
  let body: Record<string, unknown> = {};
  const handler = createHandler(env, async (_input, init) => {
    body = JSON.parse(String(init?.body));
    return new Response(JSON.stringify([{ id, title: "Brief", report: { scope: "Africa" }, markdown: "# Brief", created_at: "2026-12-04T00:00:00Z" }]), {
      status: 200,
      headers: { "content-type": "application/json" },
    });
  });
  const response = await handler(new Request("https://edge.test/functions/v1/market-briefs/" + id));
  assertEquals(response.status, 200);
  assertEquals(body, { p_id: id });
  assertEquals(await response.json(), {
    id,
    title: "Brief",
    report: { scope: "Africa" },
    markdown: "# Brief",
    created_at: "2026-12-04T00:00:00Z",
  });
});

Deno.test("market-briefs rejects malformed IDs without querying Supabase", async () => {
  let called = false;
  const handler = createHandler(env, async () => {
    called = true;
    return new Response("[]", { status: 200 });
  });
  assertEquals((await handler(new Request("https://edge.test/functions/v1/market-briefs/not-a-uuid"))).status, 404);
  assertEquals(called, false);
});

Deno.test("market-briefs returns 404 when a valid ID has no row", async () => {
  const handler = createHandler(env, async () => new Response("[]", { status: 200 }));
  assertEquals((await handler(new Request("https://edge.test/functions/v1/market-briefs/" + id))).status, 404);
});

Deno.test("market-briefs returns 503 when Supabase is not configured", async () => {
  const handler = createHandler(() => undefined);
  assertEquals((await handler(new Request("https://edge.test/functions/v1/market-briefs"))).status, 503);
});

Deno.test("market-briefs maps upstream errors to 502", async () => {
  const handler = createHandler(env, async () => new Response("private error", { status: 500 }));
  assertEquals((await handler(new Request("https://edge.test/functions/v1/market-briefs"))).status, 502);
});

Deno.test("market-briefs supports CORS preflight and rejects writes", async () => {
  const handler = createHandler(env);
  assertEquals((await handler(new Request("https://edge.test/functions/v1/market-briefs", { method: "OPTIONS" }))).status, 204);
  assertEquals((await handler(new Request("https://edge.test/functions/v1/market-briefs", { method: "POST" }))).status, 405);
});
