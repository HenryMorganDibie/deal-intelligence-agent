import { assertEquals } from "jsr:@std/assert";
import { createHandler } from "./index.ts";
import { marketSnapshotSignature } from "../_shared/visible_cdn.ts";

const secret = "ci-only-api-secret";
const kind = "quotes";
const bucket = "2026-12-04T13";

function makeUrl(signature: string, snapshotKind = kind): URL {
  const url = new URL("https://edge.test/market-snapshot-page");
  url.searchParams.set("kind", snapshotKind);
  url.searchParams.set("b", bucket);
  url.searchParams.set("k", signature);
  return url;
}

function env(overrides: Record<string, string> = {}) {
  const values: Record<string, string> = {
    DEAL_INTEL_API_SECRET: secret,
    SUPABASE_URL: "https://project.supabase.co",
    SUPABASE_PUBLISHABLE_KEY: "sb_publishable_test",
    ...overrides,
  };
  return (name: string) => values[name];
}

Deno.test("market snapshot signature matches the Python implementation", async () => {
  assertEquals(
    await marketSnapshotSignature(secret, kind, bucket),
    "b974cb58fe328e8af92d6637c40024fa88b195a2",
  );
});

Deno.test("rejects an invalid snapshot signature without calling Supabase", async () => {
  let called = false;
  const handler = createHandler(env(), async () => {
    called = true;
    return new Response("[]", { status: 200 });
  });
  const response = await handler(new Request(makeUrl("invalid")));
  assertEquals(response.status, 404);
  assertEquals(called, false);
});

Deno.test("forwards a valid signed snapshot to the existing RPC", async () => {
  const signature = await marketSnapshotSignature(secret, kind, bucket);
  let rpcUrl = "";
  let rpcBody: Record<string, unknown> = {};
  const handler = createHandler(env(), async (input, init) => {
    rpcUrl = String(input);
    rpcBody = JSON.parse(String(init?.body));
    return new Response(JSON.stringify([{ symbol: "NGX", close: 100 }]), {
      status: 200,
      headers: { "content-type": "application/json" },
    });
  });

  const response = await handler(new Request(makeUrl(signature)));
  assertEquals(response.status, 200);
  assertEquals(response.headers.get("cache-control"), "public, max-age=0, s-maxage=3600");
  assertEquals(rpcUrl, "https://project.supabase.co/rest/v1/rpc/list_market_snapshots");
  assertEquals(rpcBody, { secret, p_kind: kind });
  assertEquals(await response.json(), [{ symbol: "NGX", close: 100 }]);
});

Deno.test("rejects unsupported snapshot kinds after signature validation", async () => {
  const signature = await marketSnapshotSignature(secret, "private", bucket);
  const handler = createHandler(env());
  assertEquals((await handler(new Request(makeUrl(signature, "private")))).status, 400);
});

Deno.test("returns 503 when Supabase configuration is missing", async () => {
  const signature = await marketSnapshotSignature(secret, kind, bucket);
  const handler = createHandler(env({ SUPABASE_PUBLISHABLE_KEY: "" }));
  assertEquals((await handler(new Request(makeUrl(signature)))).status, 503);
});

Deno.test("maps Supabase RPC failures to a generic 502", async () => {
  const signature = await marketSnapshotSignature(secret, kind, bucket);
  const handler = createHandler(env(), async () => new Response("sensitive database detail", { status: 500 }));
  const response = await handler(new Request(makeUrl(signature)));
  assertEquals(response.status, 502);
  assertEquals(await response.json(), { detail: "Data store unavailable." });
});
