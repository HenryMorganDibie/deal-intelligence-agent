import { assertEquals } from "jsr:@std/assert";
import { createHandler } from "./index.ts";
import { visiblePageSignature } from "../_shared/visible_cdn.ts";

const secret = "ci-only-api-secret";
const version = "123-2026-12-04";
const since = "2026-12-03T23:50:00Z";
const limit = 100;
const after = "42";
const maxId = "99";

function makeUrl(kind = "deals", signature = "invalid", pageLimit = limit): URL {
  const url = new URL("https://edge.test/visible-page");
  url.searchParams.set("kind", kind);
  url.searchParams.set("v", version);
  url.searchParams.set("since", since);
  url.searchParams.set("limit", String(pageLimit));
  url.searchParams.set("after", after);
  url.searchParams.set("max_id", maxId);
  url.searchParams.set("k", signature);
  return url;
}

function env(overrides: Record<string, string> = {}) {
  const values: Record<string, string> = {
    DEAL_INTEL_API_SECRET: secret,
    SUPABASE_URL: "https://project.supabase.co/",
    SUPABASE_PUBLISHABLE_KEY: "sb_publishable_test",
    ...overrides,
  };
  return (name: string) => values[name];
}

Deno.test("visible-page signature matches the Python implementation", async () => {
  assertEquals(
    await visiblePageSignature(secret, "deals", version, since, limit, after, maxId),
    "9a1c5e67eed3ec0c254e96a7cbb22351f7909614",
  );
});

Deno.test("rejects an invalid signature without calling Supabase", async () => {
  let called = false;
  const handler = createHandler(env(), async () => {
    called = true;
    return new Response("{}", { status: 200 });
  });
  const response = await handler(new Request(makeUrl()));
  assertEquals(response.status, 404);
  assertEquals(called, false);
});

Deno.test("forwards a valid signed page to the existing RPC", async () => {
  const signature = await visiblePageSignature(secret, "deals", version, since, limit, after, maxId);
  let rpcUrl = "";
  let rpcBody: Record<string, unknown> = {};
  const handler = createHandler(env(), async (input, init) => {
    rpcUrl = String(input);
    rpcBody = JSON.parse(String(init?.body));
    return new Response(JSON.stringify({ max_id: maxId, rows: [{ id: after }] }), {
      status: 200,
      headers: { "content-type": "application/json" },
    });
  });

  const response = await handler(new Request(makeUrl("deals", signature)));
  assertEquals(response.status, 200);
  assertEquals(response.headers.get("cache-control"), "public, max-age=0, s-maxage=86400");
  assertEquals(rpcUrl, "https://project.supabase.co/rest/v1/rpc/list_visible_page");
  assertEquals(rpcBody.secret, secret);
  assertEquals(rpcBody.p_kind, "deals");
  assertEquals(rpcBody.p_since, since);
  assertEquals(rpcBody.p_limit, limit);
  assertEquals(rpcBody.p_after_id, after);
  assertEquals(rpcBody.p_max_id, maxId);
  assertEquals(await response.json(), { max_id: maxId, rows: [{ id: after }] });
});

Deno.test("rejects unsupported kinds and out-of-range limits after signature validation", async () => {
  const badKindSignature = await visiblePageSignature(secret, "private", version, since, limit, after, maxId);
  const handler = createHandler(env());
  assertEquals((await handler(new Request(makeUrl("private", badKindSignature)))).status, 400);

  const badLimitSignature = await visiblePageSignature(secret, "deals", version, since, 1001, after, maxId);
  assertEquals((await handler(new Request(makeUrl("deals", badLimitSignature, 1001)))).status, 400);
});

Deno.test("returns 503 when Supabase configuration is missing", async () => {
  const signature = await visiblePageSignature(secret, "deals", version, since, limit, after, maxId);
  const handler = createHandler(env({ SUPABASE_URL: "" }));
  assertEquals((await handler(new Request(makeUrl("deals", signature)))).status, 503);
});

Deno.test("maps Supabase RPC failures to a generic 502", async () => {
  const signature = await visiblePageSignature(secret, "deals", version, since, limit, after, maxId);
  const handler = createHandler(env(), async () => new Response("sensitive database detail", { status: 500 }));
  const response = await handler(new Request(makeUrl("deals", signature)));
  assertEquals(response.status, 502);
  assertEquals(await response.json(), { detail: "Data store unavailable." });
});
