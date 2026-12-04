import { assertEquals } from "jsr:@std/assert";
import { createHandler } from "./index.ts";

const id = "d7d4f6b2-89f1-4ad2-a0a7-2c8d6c6c1234";
const env = (name: string) => ({
  SUPABASE_URL: "https://project.supabase.co",
  SUPABASE_PUBLISHABLE_KEY: "sb_publishable_test",
} as Record<string, string>)[name];

Deno.test("brief detail returns the existing share-link row contract", async () => {
  let url = "";
  let body: Record<string, unknown> = {};
  const row = { id, company: "Example Plc", ticker: "EXM", brief: { signals: [] }, markdown: "# Brief", created_at: "2026-12-04T00:00:00Z" };
  const handler = createHandler(env, async (input, init) => {
    url = String(input);
    body = JSON.parse(String(init?.body));
    return new Response(JSON.stringify([row]), { status: 200, headers: { "content-type": "application/json" } });
  });
  const response = await handler(new Request("https://edge.test/functions/v1/briefs/" + id));
  assertEquals(response.status, 200);
  assertEquals(url, "https://project.supabase.co/rest/v1/rpc/get_brief");
  assertEquals(body, { p_id: id });
  assertEquals(response.headers.get("cache-control"), "no-store");
  assertEquals(await response.json(), row);
});

Deno.test("brief detail rejects malformed IDs without querying Supabase", async () => {
  let called = false;
  const handler = createHandler(env, async () => {
    called = true;
    return new Response("[]", { status: 200 });
  });
  assertEquals((await handler(new Request("https://edge.test/functions/v1/briefs/not-a-uuid"))).status, 404);
  assertEquals(called, false);
});

Deno.test("brief detail returns 404 when the share ID has no row", async () => {
  const handler = createHandler(env, async () => new Response("[]", { status: 200 }));
  assertEquals((await handler(new Request("https://edge.test/functions/v1/briefs/" + id))).status, 404);
});

Deno.test("brief detail returns 503 when Supabase is not configured", async () => {
  const handler = createHandler(() => undefined);
  assertEquals((await handler(new Request("https://edge.test/functions/v1/briefs/" + id))).status, 503);
});

Deno.test("brief detail maps upstream errors to 502", async () => {
  const handler = createHandler(env, async () => new Response("private error", { status: 500 }));
  assertEquals((await handler(new Request("https://edge.test/functions/v1/briefs/" + id))).status, 502);
});

Deno.test("brief detail supports CORS preflight and rejects writes", async () => {
  const handler = createHandler(env);
  assertEquals((await handler(new Request("https://edge.test/functions/v1/briefs/" + id, { method: "OPTIONS" }))).status, 204);
  assertEquals((await handler(new Request("https://edge.test/functions/v1/briefs/" + id, { method: "POST" }))).status, 405);
});
