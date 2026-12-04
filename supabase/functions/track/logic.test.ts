import {
  eventIdPattern,
  parseTrackPayload,
  productActions,
  validSource,
  referrerPattern,
  utmPattern,
} from "./logic.ts";
import { assert, assertEquals } from "jsr:@std/assert@1";

Deno.test("accepts a page-view beacon and strips query strings at the handler boundary", () => {
  const parsed = parseTrackPayload(JSON.stringify({ v: "a".repeat(32), p: "/markets?tab=overview" }));
  assert(parsed.ok);
  assertEquals(parsed.value.path, "/markets?tab=overview");
});

Deno.test("accepts known product and behavioral actions", () => {
  for (const action of ["deals_loaded", "deal_opened", "deal_impression"]) {
    assert(productActions.has(action));
    assert(parseTrackPayload(JSON.stringify({ v: "a".repeat(32), a: action })).ok);
  }
});

Deno.test("rejects malformed JSON, arrays, invalid visitors and unknown actions", () => {
  assertEquals(parseTrackPayload("{").ok, false);
  assertEquals(parseTrackPayload("[]").ok, false);
  assertEquals(parseTrackPayload(JSON.stringify({ v: "short", p: "/x" })).ok, false);
  assertEquals(parseTrackPayload(JSON.stringify({ v: "a".repeat(32), a: "arbitrary_rpc" })).ok, false);
});

Deno.test("enforces payload, path and context limits", () => {
  const oversized = parseTrackPayload("x".repeat(1001));
  assertEquals(oversized.ok ? null : oversized.status, 413);
  assertEquals(parseTrackPayload(JSON.stringify({ v: "a".repeat(32), p: "x" })).ok, false);
  assertEquals(parseTrackPayload(JSON.stringify({ v: "a".repeat(32), p: "/" + "x".repeat(200) })).ok, false);
  assertEquals(parseTrackPayload(JSON.stringify({ v: "a".repeat(32), p: "/", c: "{" })).ok, false);
  assertEquals(parseTrackPayload(JSON.stringify({ v: "a".repeat(32), p: "/", c: { payload: "x".repeat(1300) } })).ok, false);
});

Deno.test("validates source attribution and event IDs", () => {
  assertEquals(validSource("google.com", referrerPattern), "google.com");
  assertEquals(validSource("https://bad host", referrerPattern), null);
  assertEquals(validSource("campaign_1", utmPattern), "campaign_1");
  assertEquals(validSource("campaign with spaces", utmPattern), null);
  assert(eventIdPattern.test("123e4567-e89b-12d3-a456-426614174000"));
  assert(!eventIdPattern.test("not-a-uuid"));
});
