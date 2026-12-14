import { test } from "node:test";
import * as assert from "node:assert/strict";
import {
  addDays, buildFacts, countdownText, currencyLine, daysBetween, factOfTheDay, isHomeMarket, latestPricing,
  localDay, marketForTimezone, move, rollVisit, nextElection, pctText, pickTile, shortDay, sinceLine, sinceWindow, usdText,
  validDay, weekdayDay, type Tile,
} from "../lib/home-strip";

const tile = (over: Partial<Tile>): Tile => ({
  exchange: "xx", name: "Exchange", country: "NG", currency: "NGN", index: null, market_chg_1d: null,
  market_chg_basis: null, mcap_usd: null, as_of: "2026-12-11", stale: false, ...over,
});

test("days: validation, arithmetic and the visitor's local day", () => {
  assert.equal(validDay("2026-12-14"), true);
  assert.equal(validDay("2026-02-30"), false);
  assert.equal(validDay("14/12/2026"), false);
  assert.equal(validDay(null), false);
  assert.equal(addDays("2026-12-31", 1), "2027-01-01");
  assert.equal(addDays("2026-03-01", -1), "2026-02-28");
  assert.equal(daysBetween("2026-12-11", "2026-12-14"), 3);
  assert.equal(localDay(new Date(2026, 0, 5, 23, 59)), "2026-01-05");
  assert.equal(weekdayDay("2026-12-11"), "Fri 11 Dec");
  assert.equal(shortDay("2026-12-11"), "11 Dec");
  assert.equal(shortDay("nonsense"), "");
});

test("time zones suggest a market only when the zone points to one", () => {
  assert.equal(marketForTimezone("Africa/Lagos"), "NG");
  assert.equal(marketForTimezone("Africa/Nairobi"), "KE");
  assert.equal(marketForTimezone("Europe/London"), null);
  assert.equal(marketForTimezone(undefined), null);
  assert.equal(isHomeMarket("ZA"), true);
  assert.equal(isHomeMarket("FR"), false);
  assert.equal(isHomeMarket(null), false);
});

test("since window: returning visitors count after their last visit day, others get a fixed window", () => {
  assert.deepEqual(sinceWindow("2026-12-11", "2026-12-14"), { kind: "visit", since: "2026-12-12", lastVisit: "2026-12-11" });
  assert.deepEqual(sinceWindow(null, "2026-12-14"), { kind: "period", since: "2026-12-07", days: 7 });
  assert.deepEqual(sinceWindow("2026-12-14", "2026-12-14"), { kind: "period", since: "2026-12-07", days: 7 });
  assert.deepEqual(sinceWindow("2026-12-15", "2026-12-14"), { kind: "period", since: "2026-12-07", days: 7 });
  assert.deepEqual(sinceWindow("garbage", "2026-12-14"), { kind: "period", since: "2026-12-07", days: 7 });
  // Last visit over 30 days ago: capped, never an open-ended count.
  assert.deepEqual(sinceWindow("2026-09-01", "2026-12-14"), { kind: "period", since: "2026-11-14", days: 30 });
  assert.deepEqual(sinceWindow("2026-11-14", "2026-12-14"), { kind: "visit", since: "2026-11-15", lastVisit: "2026-11-14" });
});

test("since line says only what was counted", () => {
  const visit = sinceWindow("2026-12-11", "2026-12-14");
  assert.equal(sinceLine(visit, 12, 4), "12 deals and 4 corporate events announced since your last visit on Fri 11 Dec.");
  assert.equal(sinceLine(visit, 1, 0), "1 deal announced since your last visit on Fri 11 Dec.");
  assert.equal(sinceLine(visit, 0, 3), "3 corporate events announced since your last visit on Fri 11 Dec.");
  assert.equal(sinceLine(visit, 0, 0), null);
  assert.equal(sinceLine(visit, null, null), null);
  assert.equal(sinceLine(sinceWindow(null, "2026-12-14"), 1234, 5), "1,234 deals and 5 corporate events in the last 7 days.");
});

test("tiles: the index when it has a move, else the share move named for its basis", () => {
  const ngx = tile({ exchange: "ngx", name: "Nigerian Exchange", index: { name: "NGX ASI", chg_1d: null, date: null }, market_chg_1d: -0.004473, market_chg_basis: "cap-weighted" });
  assert.deepEqual(move(ngx), { label: "Nigerian Exchange", change: -0.004473, basis: "listed shares, cap-weighted" });
  const nse = tile({ exchange: "nse", country: "KE", index: { name: "NSE ASI", chg_1d: 0.0032, date: "2026-12-11" } });
  assert.deepEqual(move(nse), { label: "NSE ASI", change: 0.0032, basis: "index" });
  assert.equal(move(tile({ index: { name: "X", chg_1d: null, date: null } })), null);
  assert.equal(move(tile({ market_chg_1d: Number.NaN })), null);
  assert.equal(move(tile({ market_chg_1d: 0.01, market_chg_basis: "median share" }))?.basis, "median listed share");
});

test("pickTile prefers a fresh tile with a move, then the larger exchange, and never another country's", () => {
  const vfex = tile({ exchange: "vfex", country: "ZW", index: { name: "VFEX ASI", chg_1d: 0.005, date: null }, mcap_usd: 1 });
  const zse = tile({ exchange: "zse", country: "ZW", index: { name: "ZSE ASI", chg_1d: 0.008, date: null }, mcap_usd: 9 });
  assert.equal(pickTile([vfex, zse], "ZW")?.exchange, "zse");
  const stale = tile({ exchange: "esx", country: "ET", stale: true, as_of: null });
  assert.equal(pickTile([stale], "ET")?.exchange, "esx");
  assert.equal(pickTile([vfex, zse], "NG"), null);
  const noMove = tile({ exchange: "a", country: "NG", mcap_usd: 99 });
  const withMove = tile({ exchange: "b", country: "NG", market_chg_1d: 0.01, mcap_usd: 1 });
  assert.equal(pickTile([noMove, withMove], "NG")?.exchange, "b");
});

test("percentages and currency lines", () => {
  assert.equal(pctText(0.0032), "+0.3%");
  assert.equal(pctText(-0.015234), "-1.5%");
  assert.equal(pctText(0), "0.0%");
  assert.equal(pctText(0.00001), "0.0%");
  assert.equal(pctText(null), "n/a");
  assert.equal(currencyLine({ currency: "NGN", per_usd: 1508.4, ytd_vs_usd: -0.0521 }), "1,508 NGN per US$, down 5.2% against the dollar this year");
  assert.equal(currencyLine({ currency: "GHS", per_usd: 12.04, ytd_vs_usd: -0.127669 }), "12.04 GHS per US$, down 12.8% against the dollar this year");
  assert.equal(currencyLine({ currency: "ZAR", per_usd: 17.3, ytd_vs_usd: 0.031 }), "17.30 ZAR per US$, up 3.1% against the dollar this year");
  assert.equal(currencyLine({ currency: "BWP", per_usd: 14.8, ytd_vs_usd: null }), "14.80 BWP per US$");
  assert.equal(currencyLine({ currency: "XXX", per_usd: 0, ytd_vs_usd: null }), null);
  assert.equal(currencyLine(undefined), null);
});

test("latest pricing counts only fresh exchanges on the newest day", () => {
  const tiles = [
    tile({ exchange: "a", as_of: "2026-12-11" }), tile({ exchange: "b", as_of: "2026-12-11" }),
    tile({ exchange: "c", as_of: "2026-12-10" }), tile({ exchange: "d", as_of: null, stale: true }),
    tile({ exchange: "e", as_of: "2026-12-12", stale: true }),
  ];
  assert.deepEqual(latestPricing(tiles), { day: "2026-12-11", priced: 2, total: 5 });
  assert.equal(latestPricing([tile({ stale: true, as_of: null })]), null);
  assert.equal(latestPricing([]), null);
});

test("facts: only what the data supports, and a deal without a country is never called African", () => {
  assert.equal(usdText(14.5e9), "$14.5bn");
  assert.equal(usdText(61e9), "$61bn");
  assert.equal(usdText(40e6), "$40m");
  assert.equal(usdText(1.5e6), "$1.5m");
  assert.equal(usdText(750_000), "$750k");
  assert.equal(usdText(0), null);
  assert.equal(usdText(null), null);
  const pulse = { deals: { window_days: 30, active_investors: [{ name: "EBRD", deals: 6 }], top_countries: [{ name: "Nigeria", deals: 41 }] } };
  const big = [
    { headline: "Samsung to Acquire Modexus for $14.5 Billion", amount_usd: 14.5e9, country: null },
    { headline: "Vantage Metals raises $1.5m for Botswana", amount_usd: 1.5e6, country: "BW" },
  ];
  const facts = buildFacts(pulse, big);
  assert.deepEqual(facts.map((f) => f.label), ["Most active investor, last 30 days", "Busiest market, last 30 days", "Largest disclosed deal, last 30 days"]);
  assert.equal(facts[0].text, "EBRD, 6 deals.");
  assert.equal(facts[2].text, "Vantage Metals raises $1.5m for Botswana ($1.5m).");
  assert.deepEqual(buildFacts(null, null), []);
  assert.deepEqual(buildFacts({ deals: { active_investors: [{ name: "X", deals: 0 }] } }, [{ headline: "h", amount_usd: 5e6, country: null }]), []);
});

test("fact of the day is stable within a day and rotates across days", () => {
  const facts = [{ label: "a", text: "1" }, { label: "b", text: "2" }, { label: "c", text: "3" }];
  assert.equal(factOfTheDay("2026-12-14", facts)?.label, factOfTheDay("2026-12-14", facts)?.label);
  const seen = new Set([0, 1, 2].map((i) => factOfTheDay(addDays("2026-12-14", i), facts)?.label));
  assert.equal(seen.size, 3);
  assert.equal(factOfTheDay("2026-12-14", []), null);
  assert.equal(factOfTheDay("bad", facts), null);
});

test("next election counts down only dated entries and drops the past", () => {
  const list = [
    { country: "Cabo Verde", kind: "Presidential", date: "2026-11-15", label: "15 November 2026" },
    { country: "South Sudan", kind: "General", date: "2026-12-22", label: "22 December 2026" },
    { country: "Angola", kind: "General", date: "2027-08-31", label: "August 2027 (expected)" },
    { country: "Nigeria", kind: "General (presidential and National Assembly)", date: "2027-01-16", label: "16 January 2027" },
  ];
  const next = nextElection("2026-12-14", list);
  assert.equal(next?.country, "South Sudan");
  assert.equal(next?.days, 8);
  assert.equal(countdownText(next!), "South Sudan, general: 22 December 2026, in 8 days.");
  assert.equal(nextElection("2026-12-22", list)?.days, 0);
  assert.equal(countdownText(nextElection("2026-12-22", list)!), "South Sudan, general: 22 December 2026, today.");
  assert.equal(countdownText(nextElection("2026-12-21", list)!), "South Sudan, general: 22 December 2026, tomorrow.");
  assert.equal(nextElection("2027-01-17", list), null);
  assert.equal(nextElection("bad", list), null);
});

test("no dash characters in any text the strip can produce", () => {
  const pulse = { deals: { window_days: 30, active_investors: [{ name: "EBRD", deals: 6 }], top_countries: [{ name: "Nigeria", deals: 41 }] } };
  const text = [
    sinceLine(sinceWindow("2026-12-11", "2026-12-14"), 12, 4), sinceLine(sinceWindow(null, "2026-12-14"), 3, 1),
    currencyLine({ currency: "NGN", per_usd: 1508, ytd_vs_usd: -0.05 }), pctText(-0.01),
    ...buildFacts(pulse, [{ headline: "A raises $5m", amount_usd: 5e6, country: "NG" }]).flatMap((f) => [f.label, f.text]),
    countdownText({ country: "Nigeria", kind: "General", date: "2027-01-16", label: "16 January 2027", days: 33 }),
  ].join(" ");
  assert.equal(/[–—]/.test(text), false);
});

test("visit memory keeps the earlier visit through same-day reloads and survives bad storage", () => {
  assert.deepEqual(rollVisit(null, "2026-12-14"), { prev: null, seen: "2026-12-14" });
  const first = rollVisit(JSON.stringify({ prev: null, seen: "2026-12-11" }), "2026-12-14");
  assert.deepEqual(first, { prev: "2026-12-11", seen: "2026-12-14" });
  // Reload later the same day: the earlier visit is still the Friday one.
  assert.deepEqual(rollVisit(JSON.stringify(first), "2026-12-14"), { prev: "2026-12-11", seen: "2026-12-14" });
  assert.deepEqual(rollVisit("{not json", "2026-12-14"), { prev: null, seen: "2026-12-14" });
  assert.deepEqual(rollVisit(JSON.stringify({ prev: "bad", seen: "also bad" }), "2026-12-14"), { prev: null, seen: "2026-12-14" });
});
