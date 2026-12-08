import { assertEquals } from "jsr:@std/assert";
import { createHandler } from "./index.ts";

const env = (values: Record<string, string>) => (name: string) => values[name];

Deno.test("site settings returns safe defaults when configuration is absent", async () => {
  const handler = createHandler(env({}), async () => {
    throw new Error("fetch should not be called");
  });
  const response = await handler(new Request("https://edge.test/site-settings"));
  assertEquals(response.status, 200);
  assertEquals(await response.json(), {
    announcement: { on: false }, signups: { open: true }, ai: { on: true },
  });
});

Deno.test("site settings merges public RPC data with safe defaults", async () => {
  let requestUrl = "";
  const handler = createHandler(env({
    SUPABASE_URL: "https://example.supabase.co/",
    SUPABASE_PUBLISHABLE_KEY: "public-test-key",
  }), async (input, init) => {
    requestUrl = String(input);
    assertEquals(init?.method, "POST");
    assertEquals(new Headers(init?.headers).get("authorization"), "Bearer public-test-key");
    return Response.json({ signups: { open: false, message: "Paused" } });
  });
  const response = await handler(new Request("https://edge.test/site-settings"));
  assertEquals(requestUrl, "https://example.supabase.co/rest/v1/rpc/site_settings_public");
  assertEquals(await response.json(), {
    announcement: { on: false },
    signups: { open: false, message: "Paused" },
    ai: { on: true },
  });
});

Deno.test("site settings falls back to defaults when the RPC fails", async () => {
  const handler = createHandler(env({
    SUPABASE_URL: "https://example.supabase.co",
    SUPABASE_PUBLISHABLE_KEY: "public-test-key",
  }), async () => new Response("denied", { status: 403 }));
  const response = await handler(new Request("https://edge.test/site-settings"));
  assertEquals(response.status, 200);
  assertEquals(await response.json(), {
    announcement: { on: false }, signups: { open: true }, ai: { on: true },
  });
});

Deno.test("site settings handles preflight and rejects other methods", async () => {
  const handler = createHandler(env({}), async () => new Response("{}"));
  const preflight = await handler(new Request("https://edge.test/site-settings", { method: "OPTIONS" }));
  const post = await handler(new Request("https://edge.test/site-settings", { method: "POST" }));
  assertEquals(preflight.status, 204);
  assertEquals(post.status, 405);
});
