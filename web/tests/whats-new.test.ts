import { test } from "node:test";
import * as assert from "node:assert/strict";
import { currentLaunch, NEW_DAYS, type Launch } from "../lib/whats-new";

const week: Launch = { since: "2026-12-15", text: "Week in review", href: "/markets/week" };
const report: Launch = { since: "2027-02-01", text: "New report", href: "/reports" };
const at = (iso: string) => new Date(`${iso}T12:00:00Z`);

test("a launch is shown from its own day and through its 30th day, then leaves", () => {
  assert.equal(NEW_DAYS, 30);
  assert.equal(currentLaunch([week], new Date("2026-12-14T23:59:59Z")), null);      // not yet
  assert.equal(currentLaunch([week], new Date("2026-12-15T00:00:00Z")), week);      // first moment
  assert.equal(currentLaunch([week], new Date("2027-01-14T00:00:00Z")), week);      // exactly 30 days
  assert.equal(currentLaunch([week], new Date("2027-01-14T00:00:01Z")), null);      // gone a second later
});

test("the pill returns by itself when a newer launch is added", () => {
  assert.equal(currentLaunch([week, report], at("2027-01-10")), week);
  assert.equal(currentLaunch([week, report], at("2027-01-31")), null);              // between launches: nothing
  assert.equal(currentLaunch([week, report], at("2027-02-02")), report);            // back for the new one
});

test("when two launches are inside their window the newest is shown", () => {
  const both = [report, week];                                                       // order in the list does not matter
  assert.equal(currentLaunch(both, at("2027-02-05")), report);                       // week is 52 days old by then
  const a: Launch = { since: "2027-01-05", text: "A", href: "/a" };
  const b: Launch = { since: "2027-01-10", text: "B", href: "/b" };
  assert.equal(currentLaunch([a, b], at("2027-01-12")), b);
  assert.equal(currentLaunch([b, a], at("2027-01-12")), b);
});

test("two launches on the same day: the first listed wins", () => {
  const a: Launch = { since: "2027-01-05", text: "A", href: "/a" };
  const b: Launch = { since: "2027-01-05", text: "B", href: "/b" };
  assert.equal(currentLaunch([a, b], at("2027-01-06")), a);
});

test("an empty list, a future launch and an unreadable date all give no pill", () => {
  assert.equal(currentLaunch([], at("2027-01-06")), null);
  assert.equal(currentLaunch([report], at("2027-01-06")), null);
  assert.equal(currentLaunch([{ since: "soon", text: "x", href: "/x" }], at("2027-01-06")), null);
  assert.equal(currentLaunch([{ since: "soon", text: "x", href: "/x" }, week], at("2026-12-20")), week);
});
