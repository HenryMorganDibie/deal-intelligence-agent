import { test } from "node:test";
import * as assert from "node:assert/strict";
import {
  addDays, buildFacts, countdownText, currencyLine, daysBetween, factOfTheDay, isHomeMarket, latestPricing,
  localDay, marketForTimezone, move, rollVisit, nextElection, pctText, pickTile, pinTile, shortDay, sinceLine, sinceWindow, usdText,
  validDay, weekdayDay, indexMoves, indexMovesText, shareMovers, shareMoversText, currencyExtremes, currencyExtremesText,
  sectorMoves, sectorMovesText, policyText, tileIsRecent, clip, countryFacts, hasNamedParty, headlineStatesAmount, topStory, storyText, readHoldings, readWatchlistIds, followedItems, followedMoves, followedMovesText, type Tile,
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

test("since line says only what was counted, and names where", () => {
  const visit = sinceWindow("2026-12-11", "2026-12-14");
  assert.equal(sinceLine(visit, 12, 4), "Across Africa: 12 deals and 4 corporate events announced since your last visit on Fri 11 Dec.");
  assert.equal(sinceLine(visit, 1, 0), "Across Africa: 1 deal announced since your last visit on Fri 11 Dec.");
  assert.equal(sinceLine(visit, 0, 3), "Across Africa: 3 corporate events announced since your last visit on Fri 11 Dec.");
  assert.equal(sinceLine(visit, 0, 0), null);
  assert.equal(sinceLine(visit, null, null), null);
  const period = sinceWindow(null, "2026-12-14");
  assert.equal(sinceLine(period, 1234, 5), "Across Africa: 1,234 deals and 5 corporate events in the last 7 days.");
  assert.equal(sinceLine(period, 90, 109, { name: "Kenya", deals: 12, events: 20 }), "12 deals and 20 corporate events in the last 7 days.");
  assert.equal(sinceLine(period, 90, 109, { name: "Malawi", deals: 0, events: 0 }), "None in the last 7 days.");
  assert.equal(sinceLine(period, 90, 109, { name: "Kenya", deals: null, events: 3 }),
    "Across Africa: 90 deals and 109 corporate events in the last 7 days.");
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
  const odd = [tile({ as_of: "2026-12-11" }), tile({ as_of: "2026-12-11" }), tile({ as_of: "2026-12-10" }), tile({ as_of: "2026-12-12" })];
  assert.deepEqual(latestPricing(odd), { day: "2026-12-11", priced: 2, total: 4 });   // one early dated outlier does not win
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
    { headline: "Samsung to Acquire Modexus for $14.5 Billion", amount_usd: 14.5e9, country: null, buyer: "Samsung" },
    { headline: "Vantage Metals raises $1.5m for Botswana", amount_usd: 1.5e6, country: "BW", investors: ["Acme Capital"] },
  ];
  const facts = buildFacts(pulse, big);
  assert.deepEqual(facts.map((f) => f.label), ["Top investor", "Busiest market", "Top deal"]);
  assert.equal(facts[0].text, "EBRD, 6 deals in the last 30 days.");
  assert.equal(facts[2].text, "Vantage Metals raises $1.5m for Botswana, the largest disclosed in the last 30 days.");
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

const ix = (name: string, chg: number | null, date = "2026-12-11", extra: Record<string, unknown> = {}) =>
  tile({ index: { name, chg_1d: chg, date, ...extra } as Tile["index"] });

test("index moves rank only fresh, real, same day indices", () => {
  const tiles = [
    ix("NSE 20", 0.0032), ix("JSE ASI", -0.0074), ix("ZSE ASI", 0.0079), ix("BVC MASI", -0.0152, "2026-12-11", { estimated: true }),
    ix("Old", 0.09, "2026-12-08"), tile({ index: null }), tile({ stale: true, index: { name: "Stale", chg_1d: -0.2, date: "2026-12-11" } }),
  ];
  const m = indexMoves(tiles)!;
  assert.equal(m.day, "2026-12-11");
  assert.equal(m.best?.name, "ZSE ASI");
  assert.equal(m.worst?.name, "JSE ASI");
  assert.equal(indexMovesText(m), "11 Dec: strongest ZSE ASI +0.8%, weakest JSE ASI -0.7%.");
  assert.equal(indexMoves([ix("A", 0.01), ix("B", -0.01)]), null);               // fewer than three
  const allUp = indexMoves([ix("A", 0.01), ix("B", 0.02), ix("C", 0.03)])!;
  assert.equal(allUp.worst, null);                                                 // no fall to report
});

const mv = (exchange: string, name: string, chg: number, mcap: number | null, date = "2026-12-11") =>
  ({ exchange, symbol: name.slice(0, 3), name, chg_1d: chg, mcap_usd: mcap, date });

test("share movers ignore micro caps, small moves and old quotes", () => {
  const up = [mv("jse", "Micro", 0.18, 146e6), mv("vfex", "Simbisa", 0.1778, 428e6), mv("egx", "NoCap", 0.1, null), mv("jse", "Sappi", 0.0791, 251e6)];
  const down = [mv("jse", "Sasol", -0.1092, 6.7e9), mv("ngx", "Old", -0.3, 9e9, "2026-12-01"), mv("jse", "Tiny", -0.01, 5e9)];
  const m = shareMovers(up, down)!;
  assert.equal(m.up?.name, "Simbisa");
  assert.equal(m.down?.name, "Sasol");
  assert.equal(shareMoversText(m), "Largest moves among shares worth US$250m or more: up, Simbisa (VFEX) +17.8%; down, Sasol (JSE) -10.9%.");
  assert.equal(shareMovers([mv("jse", "Micro", 0.18, 1e6)], []), null);
  assert.equal(shareMovers(null, undefined), null);
});

test("currency extremes and sector moves", () => {
  const cur = [
    { currency: "GHS", per_usd: 12, ytd_vs_usd: -0.128 }, { currency: "NGN", per_usd: 1500, ytd_vs_usd: 0.044 },
    { currency: "KES", per_usd: 129, ytd_vs_usd: -0.009 }, { currency: "USD", per_usd: 1, ytd_vs_usd: 0 },
  ];
  const e = currencyExtremes(cur)!;
  assert.equal(e.weakest?.currency, "GHS");
  assert.equal(e.strongest?.currency, "NGN");
  assert.equal(currencyExtremesText(e), "Against the US dollar since 1 January: weakest GHS -12.8%, strongest NGN +4.4%.");
  assert.equal(currencyExtremes(cur.slice(0, 2)), null);
  const sec = [
    { sector: "Telecom", shares: 17, chg_1d: -0.0146 }, { sector: "Basic Materials", shares: 42, chg_1d: 0.0034 },
    { sector: "Financials", shares: 252, chg_1d: -0.001 }, { sector: "Assurance", shares: 1, chg_1d: -0.5 },
  ];
  const sm = sectorMoves(sec)!;
  assert.equal(sectorMovesText(sm), "Sectors across all exchanges: best Basic Materials +0.3%, weakest Telecom -1.5%.");
  assert.equal(sectorMoves(sec.slice(0, 2)), null);
});

test("policy rate wording follows what the date means", () => {
  const rates = [
    { country: "NG", rate: 23.0, date: "2026-12-14", date_kind: "confirmed", source: "Central Bank of Nigeria" },
    { country: "KE", rate: 8.75, date: "2026-10-07", date_kind: "decision", source: "Central Bank of Kenya" },
    { country: "GH", rate: 11, date: "2026-03", date_kind: "effective", source: "BCEAO" },
    { country: "TZ", rate: 6.25, date: "2026-Q4", date_kind: "observation", source: "Africa API" },
    { country: "ZA", rate: 7.25, date: "2026-11-01", date_kind: "observation", source: "Africa API" },
  ];
  assert.equal(policyText(rates, "NG"), "Policy rate 23% (Central Bank of Nigeria, checked 14 Dec).");
  assert.equal(policyText(rates, "KE"), "Policy rate 8.75% (Central Bank of Kenya, decided 7 Oct).");
  assert.equal(policyText(rates, "GH"), "Policy rate 11% (BCEAO, in force from Mar 2026).");
  assert.equal(policyText(rates, "TZ"), "Policy rate 6.25% (Africa API, date not published).");
  assert.equal(policyText(rates, "ZA"), "Policy rate 7.25% (Africa API, last reading 1 Nov).");
  assert.equal(policyText(rates, "EG"), null);
  assert.equal(policyText(null, "NG"), null);
});

test("market texts carry no dash characters", () => {
  const t = [
    indexMovesText({ day: "2026-12-11", best: { name: "A", change: 0.01 }, worst: { name: "B", change: -0.02 } }),
    shareMoversText({ up: mv("jse", "X", 0.1, 1e9), down: mv("jse", "Y", -0.1, 1e9) }),
    currencyExtremesText({ weakest: { currency: "GHS", per_usd: 1, ytd_vs_usd: -0.1 }, strongest: { currency: "NGN", per_usd: 1, ytd_vs_usd: 0.1 } }),
    sectorMovesText({ best: { sector: "A", shares: 20, chg_1d: 0.01 }, worst: { sector: "B", shares: 20, chg_1d: -0.01 } }),
    policyText([{ country: "NG", rate: 23, date: "bad", source: "CBN" }], "NG") ?? "",
  ].join(" ");
  assert.equal(/[–—]/.test(t), false);
});

test("saved portfolio and watchlists are read for names only, and bad storage gives nothing", () => {
  const raw = JSON.stringify({ version: 1, baseCurrency: "USD", holdings: [
    { id: "a", name: " Dangote Cement ", ticker: "dangcem", country: "Nigeria", currency: "ngn", quantity: 1000, costPerUnit: 400 },
    { id: "b", name: "", ticker: "", quantity: 5 },
    { id: "c", name: "Safaricom", ticker: "SCOM", country: "Kenya", currency: "KES", quantity: 7 },
    null,
  ] });
  const h = readHoldings(raw);
  assert.deepEqual(h, [
    { name: "Dangote Cement", ticker: "DANGCEM", country: "Nigeria", currency: "NGN" },
    { name: "Safaricom", ticker: "SCOM", country: "Kenya", currency: "KES" },
  ]);
  assert.equal(JSON.stringify(h).includes("quantity"), false);       // nothing but identity fields survives
  assert.deepEqual(readHoldings("{bad"), []);
  assert.deepEqual(readHoldings(null), []);
  const id = "0b0e7a52-aaaa-4bbb-8ccc-123456789abc";
  assert.deepEqual(readWatchlistIds(JSON.stringify([{ id }, { id }, { id: "nope" }, { name: "x" }])), [id]);
  assert.deepEqual(readWatchlistIds("{bad"), []);
});

test("followed items keep each company once, holdings first", () => {
  const holdings = [{ name: "Dangote Cement", ticker: "DANGCEM", country: "Nigeria", currency: "NGN" }];
  const items = followedItems(holdings, ["dangote cement", "MTN Nigeria", "  ", "MTN Nigeria"]);
  assert.deepEqual(items.map((i) => i.name), ["Dangote Cement", "MTN Nigeria"]);
  assert.equal(followedItems([], []).length, 0);
});

test("followed moves show fresh, matched, plausible moves only", () => {
  const items = ["A", "B", "C", "D", "E", "F"].map((name) => ({ name, ticker: "", country: "", currency: "" }));
  const q = (name: string, chg: number | null, over: Record<string, unknown> = {}) =>
    ({ exchange: "ngx", symbol: name, name, price: 10, currency: "NGN", chg_1d: chg, date: "2026-12-11", stale: false, ...over });
  const results = [q("A", 0.032), q("B", -0.011), null, q("D", 0.9), q("E", 0.05, { stale: true }), q("F", 0.02, { date: "2026-12-01" })];
  const m = followedMoves(items, results)!;
  assert.equal(m.total, 6);
  assert.equal(m.priced, 2);                                         // D is a data fault, E stale, F old, C unmatched
  assert.deepEqual(m.movers.map((x) => x.name), ["A", "B"]);
  assert.equal(followedMovesText(m), "2 of your companies have a price for 11 Dec (6 followed). Biggest moves: A (NGX) +3.2%, B (NGX) -1.1%.");
  assert.equal(followedMoves(items, [null, null]), null);
  assert.equal(followedMoves([], []), null);
  assert.equal(followedMovesText({ total: 1, priced: 1, day: "2026-12-11", movers: [{ name: "X", venue: "", change: 0.01 }] }), "1 of your companies has a price for 11 Dec (1 followed). Biggest moves: X +1.0%.");
});

test("an old price is not shown as the market's move, and long headlines are clipped", () => {
  assert.equal(tileIsRecent(tile({ as_of: "2026-12-14" }), "2026-12-15"), true);
  assert.equal(tileIsRecent(tile({ as_of: "2026-12-11" }), "2026-12-14"), true);     // Friday close seen on Monday
  assert.equal(tileIsRecent(tile({ as_of: "2026-12-10" }), "2026-12-15"), false);    // five days behind
  assert.equal(tileIsRecent(tile({ as_of: "2026-12-14", stale: true }), "2026-12-14"), false);
  assert.equal(tileIsRecent(tile({ as_of: null }), "2026-12-14"), false);
  assert.equal(clip("Short headline"), "Short headline");
  const long = "Lagos Airport Gets N740bn Upgrade as FG Targets Better Passenger Experience and Faster Turnaround at Terminals";
  const c = clip(long);
  assert.equal(c.endsWith("..."), true);
  assert.equal(c.length <= 93, true);
  assert.equal(c.includes(" ..."), false);
  assert.equal(/[–—]/.test(c), false);
});

test("pinTile moves the visitor's market first and keeps the rest in order", () => {
  const mk = (exchange: string, country: string, stale = false) => ({ exchange, country, stale, index: null, market_chg_1d: 0.01, as_of: "2026-12-14", mcap_usd: 1 } as unknown as Tile & { exchange: string });
  const tiles = [mk("jse", "ZA"), mk("ngx", "NG"), mk("nse", "KE"), mk("gse", "GH")];
  const out = pinTile(tiles, "KE", 3);
  assert.deepEqual(out.tiles.map((t) => t.exchange), ["nse", "jse", "ngx"]);
  assert.equal(out.pinned?.exchange, "nse");
  assert.deepEqual(pinTile(tiles, null, 2).tiles.map((t) => t.exchange), ["jse", "ngx"]);
  assert.equal(pinTile(tiles, "EG", 2).pinned, null);
  assert.equal(pinTile([mk("nse", "KE", true), mk("jse", "ZA")], "KE", 2).pinned, null);
});

test("the market's top story: recent, strongest flag and credibility first, newest on a tie", () => {
  const today = "2026-12-15";
  const ev = [
    { headline: "Old but strong", publisher: "A", day: "2026-12-01", rule_score: 0.99, credibility: 0.9 },
    { headline: "Minor", publisher: "B", day: "2026-12-14", rule_score: 0.4, credibility: 0.4 },
    { headline: "CBK Places ABC Bank Under Receivership", publisher: "Nairobi Leo", day: "2026-12-14", rule_score: 0.95, credibility: 0.4 },
    { headline: "Same score, older", publisher: "C", day: "2026-12-12", rule_score: 0.95, credibility: 0.4 },
    { headline: "", publisher: "D", day: "2026-12-14", rule_score: 1, credibility: 1 },
  ];
  const top = topStory(ev, today);
  assert.equal(top?.headline, "CBK Places ABC Bank Under Receivership");
  assert.equal(storyText(top!), "CBK Places ABC Bank Under Receivership (Nairobi Leo, 14 Dec).");
  assert.equal(topStory([], today), null);
  assert.equal(topStory(null, today), null);
  assert.equal(topStory(ev.slice(0, 1), today), null);
});

test("country facts: only what the country's data supports", () => {
  const all = countryFacts({
    largest: [{ headline: "KCB Secures $100 Million From EBRD to Boost Kenya's Cross-Border Trade", amount_usd: 1e8, country: "KE", investors: ["EBRD"] }],
    investors: [{ name: "Ally Awadh", type_inferred: true, deal_count: 3 }, { name: "EBRD", type_inferred: false, deal_count: 1 }, { name: "Norfund", type_inferred: false, deal_count: 2 }],
    risk: { score: 34.5, tier: "moderate", partial: false, coverage: 1 }, windowDays: 30,
  });
  assert.deepEqual(all.map((f) => f.label), ["Top deal", "Top investor", "Country risk"]);
  assert.equal(all[1].text, "Norfund, 2 deals in the last 30 days.");
  assert.equal(all[2].text, "35 out of 100, moderate (higher is riskier).");
  assert.deepEqual(countryFacts({ largest: [], investors: [], risk: { score: 40, tier: "moderate", partial: true, coverage: 0.8 }, windowDays: 30 }), []);
  assert.equal(countryFacts({ largest: [{ headline: "No amount", amount_usd: null, investors: ["X"] }], investors: null, risk: null, windowDays: 30 }).length, 0);
});

test("a country's own election line leads with the kind, and a deal headline that states its amount is not repeated", () => {
  const e = { country: "Nigeria", kind: "General (presidential and National Assembly)", date: "2027-01-16", label: "16 January 2027", days: 32 };
  assert.equal(countdownText(e, true), "General (presidential and National Assembly): 16 January 2027, in 32 days.");
  assert.equal(countdownText(e), "Nigeria, general (presidential and national assembly): 16 January 2027, in 32 days.");
  const f = countryFacts({ largest: [{ headline: "Renaissance secures $4.3bn for contractors", amount_usd: 4.3e9, country: "NG", investors: ["Acme"] }], investors: null, risk: null, windowDays: 30 });
  assert.equal(f[0].text, "Renaissance secures $4.3bn for contractors, the largest disclosed in the last 30 days.");
});

test("the largest deal is stated only with a named party, and an amount the headline gives is not repeated", () => {
  const unnamed = { headline: "Renaissance Energy secures $4.3bn to empower local oil contractors", amount_usd: 4.3e9, country: "NG", investors: [] };
  const named = { headline: "KCB Secures $100 Million From EBRD", amount_usd: 1e8, country: "KE", investors: ["EBRD"] };
  assert.equal(hasNamedParty(unnamed), false);
  assert.equal(hasNamedParty(named), true);
  assert.equal(hasNamedParty({ headline: "x", buyer: " " }), false);
  const facts = countryFacts({ largest: [unnamed, named], investors: null, risk: null, windowDays: 30 });
  assert.equal(facts.length, 1);
  assert.equal(facts[0].text, "KCB Secures $100 Million From EBRD, the largest disclosed in the last 30 days.");
  assert.equal(countryFacts({ largest: [unnamed], investors: null, risk: null, windowDays: 30 }).length, 0);
  assert.equal(headlineStatesAmount("Firm raises US$1.5m", 1.5e6), true);
  assert.equal(headlineStatesAmount("Firm raises $4.3bn", 4.3e9), true);
  assert.equal(headlineStatesAmount("Firm raises $4.3bn", 1e8), false);
  assert.equal(headlineStatesAmount("Firm raises funds", 1e8), false);
});
