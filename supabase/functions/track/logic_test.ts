import { assertEquals } from "jsr:@std/assert";
import { behavioralActions, eventIdPattern, parseTrackPayload, productActions, referrerPattern, utmPattern, validSource } from "./logic.ts";

Deno.test("accepts a valid page view payload", () => {
  const parsed = parseTrackPayload(JSON.stringify({ v: "a".repeat(32), p: "/markets?tab=ng", r: "example.com" }));
  assertEquals(parsed.ok, true);
  if (parsed.ok) {
    assertEquals(parsed.value.path, "/markets?tab=ng");
    assertEquals(parsed.value.context, {});
  }
});

Deno.test("accepts valid product and behavioral events", () => {
  const parsed = parseTrackPayload(JSON.stringify({
    v: "a".repeat(32), a: "deal_opened", t: "deal-123",
    e: "123e4567-e89b-12d3-a456-426614174000", c: { source: "search" },
  }));
  assertEquals(parsed.ok, true);
  assertEquals(productActions.has("deal_opened"), true);
  assertEquals(behavioralActions.has("deal_opened"), true);
  assertEquals(eventIdPattern.test("123e4567-e89b-12d3-a456-426614174000"), true);
});

Deno.test("rejects malformed, oversized and structurally invalid payloads", () => {
  assertEquals(parseTrackPayload("{").ok, false);
  assertEquals(parseTrackPayload("x".repeat(1001)), { ok: false, status: 413 });
  assertEquals(parseTrackPayload(JSON.stringify({ v: "bad", p: "/home" })).ok, false);
  assertEquals(parseTrackPayload(JSON.stringify({ v: "a".repeat(32), p: "not-a-path" })).ok, false);
  assertEquals(parseTrackPayload(JSON.stringify({ v: "a".repeat(32), a: "unknown_action" })).ok, false);
  assertEquals(parseTrackPayload(JSON.stringify({ v: "a".repeat(32), p: "/home", c: [] })).ok, false);
});

Deno.test("normalizes source attribution and ignores invalid values", () => {
  assertEquals(validSource("example.com", referrerPattern), "example.com");
  assertEquals(validSource("https://example.com/path", referrerPattern), null);
  assertEquals(validSource("newsletter_1", utmPattern), "newsletter_1");
  assertEquals(validSource("invalid value", utmPattern), null);
});
