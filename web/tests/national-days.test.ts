import { test } from "node:test";
import * as assert from "node:assert/strict";
import { HOME_MARKETS } from "../lib/home-strip";
import { NATIONAL_DAYS, holidayGreeting, nationalDayFor } from "../lib/national-days";

test("a market's national day is greeted by name, in that market only", () => {
  assert.equal(holidayGreeting("NG", "Nigeria", "2026-10-01"), "Happy Independence Day, Nigeria");
  assert.equal(holidayGreeting("KE", "Kenya", "2026-10-01"), null);
  assert.equal(holidayGreeting("UG", "Uganda", "2027-10-09"), "Happy Independence Day, Uganda");
});

test("solemn days are named, not wished", () => {
  assert.equal(holidayGreeting("UG", "Uganda", "2026-06-09"), "Today is Heroes' Day in Uganda");
  assert.equal(holidayGreeting("KE", "Kenya", "2026-10-20"), "Today is Mashujaa Day in Kenya");
});

test("ordinary days, no market and bad input give nothing", () => {
  assert.equal(holidayGreeting("NG", "Nigeria", "2026-12-15"), null);
  assert.equal(holidayGreeting(null, "", "2026-10-01"), null);
  assert.equal(holidayGreeting("XX", "Nowhere", "2026-10-01"), null);
  assert.equal(nationalDayFor("NG", "not-a-day"), null);
});

test("the list is well formed: valid month-days, no duplicates, no moveable holidays", () => {
  for (const [iso, days] of Object.entries(NATIONAL_DAYS)) {
    const seen = new Set<string>();
    for (const d of days) {
      assert.match(d.md, /^\d{2}-\d{2}$/, `${iso} ${d.name}`);
      const t = Date.parse(`2024-${d.md}T00:00:00Z`);
      assert.ok(Number.isFinite(t) && new Date(t).toISOString().slice(5, 10) === d.md, `${iso} ${d.name} is a real date`);
      assert.ok(!seen.has(d.md), `${iso} has two days on ${d.md}`);
      seen.add(d.md);
      assert.ok(!/eid|easter|good friday|ramadan|christmas/i.test(d.name), `${iso} ${d.name} is moveable or religious`);
    }
  }
});

test("every home market has national days, and Tunisia's revolution day is the current 17 December", () => {
  for (const m of HOME_MARKETS) assert.ok((NATIONAL_DAYS[m.iso2] ?? []).length > 0, `${m.name} has no national days`);
  assert.equal(nationalDayFor("TN", "2026-12-17")?.name, "Revolution and Youth Day");
  assert.equal(nationalDayFor("TN", "2026-01-14"), null);
  assert.equal(holidayGreeting("DZ", "Algeria", "2027-07-05"), "Happy Independence Day, Algeria");
  assert.equal(holidayGreeting("TN", "Tunisia", "2026-12-17"), "Today is Revolution and Youth Day in Tunisia");
});
