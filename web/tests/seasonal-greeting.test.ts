import { test } from "node:test";
import * as assert from "node:assert/strict";
import { seasonalEmoji, seasonalGreeting } from "../lib/seasonal-greeting";

test("the four festive days are greeted, on any year", () => {
  assert.equal(seasonalGreeting("NG", "2026-12-25"), "Merry Christmas");
  assert.equal(seasonalGreeting("NG", "2026-12-26"), "Merry Christmas");
  assert.equal(seasonalGreeting("NG", "2026-12-31"), "Happy New Year's Eve");
  assert.equal(seasonalGreeting("NG", "2027-01-01"), "Happy New Year");
  assert.equal(seasonalGreeting("KE", "2027-12-25"), "Merry Christmas");
});

test("the days between Boxing Day and New Year's Eve get Season's greetings, in every market", () => {
  for (const day of ["2026-12-27", "2026-12-28", "2026-12-29", "2026-12-30", "2027-12-28"]) {
    for (const iso of ["NG", "EG", "MA", null]) assert.equal(seasonalGreeting(iso, day), "Season's greetings", `${iso} ${day}`);
  }
  assert.equal(seasonalGreeting("NG", "2026-12-29", "Henry"), "Season's greetings, Henry");
  assert.equal(seasonalEmoji("EG", "2026-12-28"), "\u2728");
});

test("the visitor's first name is added when there is one", () => {
  assert.equal(seasonalGreeting("NG", "2026-12-25", "Henry"), "Merry Christmas, Henry");
  assert.equal(seasonalGreeting("GH", "2027-01-01", "Ama"), "Happy New Year, Ama");
});

test("Christmas is skipped where 25 December is not a public holiday, New Year is not", () => {
  for (const iso of ["EG", "MA", "TN", "DZ"]) {
    assert.equal(seasonalGreeting(iso, "2026-12-25"), null, iso);
    assert.equal(seasonalGreeting(iso, "2026-12-26"), null, iso);
    assert.equal(seasonalGreeting(iso, "2026-12-31"), "Happy New Year's Eve", iso);
    assert.equal(seasonalGreeting(iso, "2027-01-01"), "Happy New Year", iso);
  }
});

test("a visitor with no market is still greeted", () => {
  assert.equal(seasonalGreeting(null, "2026-12-25"), "Merry Christmas");
  assert.equal(seasonalGreeting(undefined, "2027-01-01"), "Happy New Year");
});

test("ordinary days and bad input give nothing", () => {
  assert.equal(seasonalGreeting("NG", "2026-12-24"), null);
  assert.equal(seasonalGreeting("NG", "2027-01-02"), null);
  assert.equal(seasonalGreeting("NG", "not-a-day"), null);
});

test("each festive day has one emoji, and the Christmas ones follow the same market rule", () => {
  assert.equal(seasonalEmoji("NG", "2026-12-25"), "\u{1F384}");
  assert.equal(seasonalEmoji("NG", "2026-12-26"), "\u{1F381}");
  assert.equal(seasonalEmoji("NG", "2026-12-31"), "\u{1F942}");
  assert.equal(seasonalEmoji("NG", "2027-01-01"), "\u{1F386}");
  assert.equal(seasonalEmoji("EG", "2026-12-25"), null);
  assert.equal(seasonalEmoji("EG", "2027-01-01"), "\u{1F386}");
  assert.equal(seasonalEmoji("NG", "2026-12-24"), null);
  assert.equal(seasonalEmoji("NG", "bad"), null);
});
