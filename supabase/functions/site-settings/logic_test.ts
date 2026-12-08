import { assertEquals } from "jsr:@std/assert";
import { defaultSiteSettings, normalizeSiteSettings } from "./logic.ts";

Deno.test("returns safe defaults for missing or invalid settings", () => {
  assertEquals(normalizeSiteSettings(null), defaultSiteSettings);
  assertEquals(normalizeSiteSettings([]), defaultSiteSettings);
});

Deno.test("preserves defaults while applying public settings overrides", () => {
  assertEquals(normalizeSiteSettings({ announcement: { on: true, text: "Notice" } }), {
    announcement: { on: true, text: "Notice" },
    signups: { open: true },
    ai: { on: true },
  });
});
