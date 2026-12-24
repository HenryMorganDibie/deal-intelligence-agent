import { test } from "node:test";
import * as assert from "node:assert/strict";
import { seasonalGreeting } from "../lib/seasonal-greeting";

test("the four festive days are greeted, on any year", () => {
  assert.equal(seasonalGreeting("NG", "2026-12-25"), "Merry Christmas");
  assert.equal(seasonalGreeting("NG", "2026-12-26"), "Merry Christmas");
  assert.equal(seasonalGreeting("NG", "2026-12-31"), "Happy New Year's Eve");
  assert.equal(seasonalGreeting("NG", "2027-01-01"), "Happy New Year");
  assert.equal(seasonalGreeting("KE", "2027-12-25"), "Merry Christmas");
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
  assert.equal(seasonalGreeting("NG", "2026-12-27"), null);
  assert.equal(seasonalGreeting("NG", "2027-01-02"), null);
  assert.equal(seasonalGreeting("NG", "not-a-day"), null);
});
