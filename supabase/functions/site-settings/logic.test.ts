import { assertEquals } from "jsr:@std/assert@1";
import { defaultSiteSettings, normalizeSiteSettings } from "./logic.ts";

Deno.test("returns safe defaults for null and malformed RPC responses", () => {
  assertEquals(normalizeSiteSettings(null), defaultSiteSettings);
  assertEquals(normalizeSiteSettings([]), defaultSiteSettings);
  assertEquals(normalizeSiteSettings("bad"), defaultSiteSettings);
});

Deno.test("preserves defaults when the RPC returns partial settings", () => {
  assertEquals(normalizeSiteSettings({ announcement: { on: true, text: "Notice" } }), {
    announcement: { on: true, text: "Notice" },
    signups: { open: true },
    ai: { on: true },
  });
});

Deno.test("uses current database values when supplied", () => {
  assertEquals(normalizeSiteSettings({
    announcement: { on: false },
    signups: { open: false, message: "Closed" },
    ai: { on: false },
  }), {
    announcement: { on: false },
    signups: { open: false, message: "Closed" },
    ai: { on: false },
  });
});
