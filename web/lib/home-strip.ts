/* Logic for the strip under the home page greeting. Pure functions, no React and no network, so the rules are tested
 * on their own (tests/home-strip.test.ts). Every figure shown comes from data the site already publishes; nothing
 * here estimates or fills a gap. The page is edge cached, so the strip is assembled in the visitor's browser. */

/** A market the visitor can follow, as the markets overview names it (ISO 3166 alpha-2 code). */
export type HomeMarket = { iso2: string; name: string };

/** Markets with a priced exchange in the daily snapshot. Ethiopia, Gabon, Angola and others are left out until their
 * exchanges publish prices we can show. */
export const HOME_MARKETS: HomeMarket[] = [
  { iso2: "NG", name: "Nigeria" }, { iso2: "ZA", name: "South Africa" }, { iso2: "KE", name: "Kenya" },
  { iso2: "EG", name: "Egypt" }, { iso2: "GH", name: "Ghana" }, { iso2: "MA", name: "Morocco" },
  { iso2: "CI", name: "Côte d'Ivoire" }, { iso2: "TZ", name: "Tanzania" }, { iso2: "UG", name: "Uganda" },
  { iso2: "ZM", name: "Zambia" }, { iso2: "ZW", name: "Zimbabwe" }, { iso2: "MW", name: "Malawi" },
  { iso2: "RW", name: "Rwanda" }, { iso2: "NA", name: "Namibia" }, { iso2: "BW", name: "Botswana" },
  { iso2: "TN", name: "Tunisia" }, { iso2: "DZ", name: "Algeria" }, { iso2: "MU", name: "Mauritius" },
];

/** Browser time zones that point to one market. Only zones used by a single covered market are listed: Africa/Lagos
 * also serves several neighbours, so it is a suggestion the visitor can change, never a fact about them. */
const TIMEZONE_MARKET: Record<string, string> = {
  "Africa/Lagos": "NG", "Africa/Johannesburg": "ZA", "Africa/Nairobi": "KE", "Africa/Cairo": "EG",
  "Africa/Accra": "GH", "Africa/Casablanca": "MA", "Africa/Abidjan": "CI", "Africa/Dar_es_Salaam": "TZ",
  "Africa/Kampala": "UG", "Africa/Lusaka": "ZM", "Africa/Harare": "ZW", "Africa/Blantyre": "MW",
  "Africa/Kigali": "RW", "Africa/Windhoek": "NA", "Africa/Gaborone": "BW", "Africa/Tunis": "TN",
  "Africa/Algiers": "DZ", "Indian/Mauritius": "MU",
};

export function marketForTimezone(zone: string | null | undefined): string | null {
  return (zone && TIMEZONE_MARKET[zone]) || null;
}

export function isHomeMarket(code: string | null | undefined): code is string {
  return !!code && HOME_MARKETS.some((m) => m.iso2 === code);
}

/* ---------- Days. All "day" values are YYYY-MM-DD strings. ---------- */

const DAY = /^\d{4}-\d{2}-\d{2}$/;
const MS_DAY = 86_400_000;

export function validDay(value: unknown): value is string {
  if (typeof value !== "string" || !DAY.test(value)) return false;
  const t = Date.parse(`${value}T00:00:00Z`);
  return Number.isFinite(t) && new Date(t).toISOString().slice(0, 10) === value;
}

/** The visitor's own calendar day, so "since your last visit" follows their clock, not the server's. */
export function localDay(d: Date): string {
  const p = (n: number) => String(n).padStart(2, "0");
  return `${d.getFullYear()}-${p(d.getMonth() + 1)}-${p(d.getDate())}`;
}

export function addDays(day: string, n: number): string {
  return new Date(Date.parse(`${day}T00:00:00Z`) + n * MS_DAY).toISOString().slice(0, 10);
}

export function daysBetween(from: string, to: string): number {
  return Math.round((Date.parse(`${to}T00:00:00Z`) - Date.parse(`${from}T00:00:00Z`)) / MS_DAY);
}

/** "Fri 11 Dec" for a day. */
export function weekdayDay(day: string): string {
  if (!validDay(day)) return "";
  return new Date(`${day}T00:00:00Z`).toLocaleDateString("en-GB", { weekday: "short", day: "numeric", month: "short", timeZone: "UTC" });
}

/** "11 Dec" for a day. */
export function shortDay(day: string | null | undefined): string {
  if (!validDay(day)) return "";
  return new Date(`${day}T00:00:00Z`).toLocaleDateString("en-GB", { day: "numeric", month: "short", timeZone: "UTC" });
}

/* ---------- Since your last visit ---------- */

export type SinceWindow =
  | { kind: "visit"; since: string; lastVisit: string }   // announced after the last visit day
  | { kind: "period"; since: string; days: number };       // no usable last visit: a fixed recent window

/** What the browser remembers: the most recent day seen, and the visit before that. A reload on the same day keeps the
 * earlier visit, so "since your last visit" does not vanish when the page is refreshed. */
export type VisitMemory = { prev: string | null; seen: string };

export function rollVisit(raw: string | null | undefined, today: string): VisitMemory {
  let stored: Partial<VisitMemory> = {};
  try { stored = raw ? (JSON.parse(raw) as Partial<VisitMemory>) : {}; } catch { stored = {}; }
  const seen = validDay(stored.seen) ? stored.seen : null;
  const prev = validDay(stored.prev) ? stored.prev : null;
  if (seen === today) return { prev, seen: today };
  return { prev: seen, seen: today };
}

export const FIRST_VISIT_DAYS = 7;
export const MAX_LOOKBACK_DAYS = 30;

/** What to count for this visit. A returning visitor sees what was announced after their last visit day; a first-time
 * visitor, or one who last came more than 30 days ago, sees a fixed recent window instead. Same-day visits show
 * nothing new, so they get the fixed window too. */
export function sinceWindow(lastVisit: string | null | undefined, today: string): SinceWindow {
  if (validDay(lastVisit) && validDay(today)) {
    const gap = daysBetween(lastVisit, today);
    if (gap >= 1 && gap <= MAX_LOOKBACK_DAYS) return { kind: "visit", since: addDays(lastVisit, 1), lastVisit };
    if (gap > MAX_LOOKBACK_DAYS) return { kind: "period", since: addDays(today, -MAX_LOOKBACK_DAYS), days: MAX_LOOKBACK_DAYS };
  }
  return { kind: "period", since: addDays(today, -FIRST_VISIT_DAYS), days: FIRST_VISIT_DAYS };
}

function plural(n: number, one: string, many = `${one}s`): string {
  return `${n.toLocaleString("en-GB")} ${n === 1 ? one : many}`;
}

/** What the counts cover: a place's own counts and the continent's, both named, so a line is never read as local when it
 * is continental. */
export type SincePlace = { name: string; deals: number | null; events: number | null };

/** The line shown for the counts, or null when there is nothing to report. */
export function sinceLine(w: SinceWindow, deals: number | null, events: number | null, place?: SincePlace | null): string | null {
  const text = (d: number | null, e: number | null): string | null => {
    const parts: string[] = [];
    if (d != null && d > 0) parts.push(plural(d, "deal"));
    if (e != null && e > 0) parts.push(plural(e, "corporate event"));
    return parts.length ? parts.join(" and ") : null;
  };
  const tail = w.kind === "visit" ? `announced since your last visit on ${weekdayDay(w.lastVisit)}` : `in the last ${w.days} days`;
  const africa = text(deals, events);
  const own = place && place.deals != null && place.events != null
    ? `${text(place.deals, place.events) ?? "None"} ${tail}.`
    : null;
  if (own) return own;                         // a chosen market sees its own counts only
  return africa ? `Across Africa: ${africa} ${tail}.` : null;
}

/* ---------- The market's own news ---------- */

export type NewsEvent = { headline?: string | null; publisher?: string | null; day?: string | null; rule_score?: number | null; credibility?: number | null };

/** The most prominent recent report for a market: within the last week, ranked by how strongly the rules flagged it plus
 * half its source's credibility, the newest first on a tie. Null when nothing qualifies. */
export function topStory(events: NewsEvent[] | null | undefined, today: string): NewsEvent | null {
  if (!validDay(today)) return null;
  const score = (e: NewsEvent) => (finite(e.rule_score) ? e.rule_score : 0) + 0.5 * (finite(e.credibility) ? e.credibility : 0);
  const recent = (events ?? []).filter((e) => typeof e.headline === "string" && e.headline.trim() && validDay(e.day)
    && daysBetween(e.day as string, today) >= 0 && daysBetween(e.day as string, today) <= 7);
  recent.sort((a, b) => score(b) - score(a) || (b.day as string).localeCompare(a.day as string));
  return recent[0] ?? null;
}

export function storyText(e: NewsEvent): string {
  const tail = [e.publisher?.trim(), validDay(e.day) ? shortDay(e.day as string) : null].filter(Boolean).join(", ");
  return `${clip((e.headline ?? "").trim(), 110)}${tail ? ` (${tail})` : ""}.`;
}

/* ---------- Home market ---------- */

export type Tile = {
  exchange: string; name: string; country: string; currency: string;
  index: { name: string; chg_1d: number | null; date: string | null; stale?: boolean; estimated?: boolean } | null;
  market_chg_1d?: number | null; market_chg_basis?: "cap-weighted" | "median share" | null;
  mcap_usd: number | null; as_of: string | null; stale: boolean;
};
export type Currency = { currency: string; per_usd: number; ytd_vs_usd: number | null };

/** The exchange tile that speaks for a market. Zimbabwe has two exchanges: prefer a fresh tile with a move to show,
 * then the larger one. */
export function pickTile(tiles: Tile[], iso2: string): Tile | null {
  const own = tiles.filter((t) => t.country === iso2);
  if (!own.length) return null;
  const rank = (t: Tile) => (t.stale ? 0 : 4) + (move(t) ? 2 : 0) + (t.as_of ? 1 : 0);
  return [...own].sort((a, b) => rank(b) - rank(a) || (b.mcap_usd ?? 0) - (a.mcap_usd ?? 0))[0];
}

/** Where a visitor's chosen market is kept in the browser, and the event the strip raises when it changes. */
export const HOME_MARKET_KEY = "di:home-market";
export const HOME_MARKET_EVENT = "di:home-market-changed";

/** The first `limit` tiles with the visitor's market first. A market with no current tile, or none chosen, leaves
 * the order as given. Returns the tile list and the pinned tile (null when nothing was moved). */
export function pinTile<T extends Tile>(tiles: T[], iso2: string | null | undefined, limit: number): { tiles: T[]; pinned: T | null } {
  const pinned = iso2 ? (pickTile(tiles, iso2) as T | null) : null;
  if (!pinned || pinned.stale) return { tiles: tiles.slice(0, limit), pinned: null };
  return { tiles: [pinned, ...tiles.filter((t) => t !== pinned)].slice(0, limit), pinned };
}

export type Move = { label: string; change: number; basis: string };

/** The day's move: the index when it has one, otherwise the exchange's share-price move, named for what it is. */
export function move(t: Tile): Move | null {
  if (t.index && t.index.chg_1d != null && Number.isFinite(t.index.chg_1d)) {
    return { label: t.index.name, change: t.index.chg_1d, basis: "index" };
  }
  if (t.market_chg_1d != null && Number.isFinite(t.market_chg_1d)) {
    const basis = t.market_chg_basis === "cap-weighted" ? "listed shares, cap-weighted" : t.market_chg_basis === "median share" ? "median listed share" : "listed shares";
    return { label: t.name, change: t.market_chg_1d, basis };
  }
  return null;
}

/** Days a tile's price may be behind today and still be shown as the market's move. A weekend and a public holiday fit
 * inside it; beyond it the price is too old to describe how the market is doing, so the move is left out. */
export const MAX_TILE_AGE_DAYS = 4;

export function tileIsRecent(t: Tile, today: string): boolean {
  if (t.stale || !validDay(t.as_of) || !validDay(today)) return false;
  return daysBetween(t.as_of, today) <= MAX_TILE_AGE_DAYS;
}

/** A headline cut at a word boundary with three dots when it runs long, so one row stays one or two lines. */
export function clip(text: string, max = 90): string {
  const t = text.replace(/\s+/g, " ").trim();
  if (t.length <= max) return t;
  const cut = t.slice(0, max);
  const at = cut.lastIndexOf(" ");
  return `${(at > max * 0.6 ? cut.slice(0, at) : cut).replace(/[ ,;:]+$/, "")}...`;
}

/** A fraction as a signed percentage: 0.0032 becomes "+0.3%". */
export function pctText(v: number | null | undefined, digits = 1): string {
  if (v == null || !Number.isFinite(v)) return "n/a";
  const s = (v * 100).toFixed(digits);
  return `${v > 0 && Number(s) !== 0 ? "+" : ""}${s}%`;
}

/** "1,508 NGN per US$" with sensible digits, and the year's move against the dollar when known. */
export function currencyLine(c: Currency | undefined | null): string | null {
  if (!c || !Number.isFinite(c.per_usd) || c.per_usd <= 0) return null;
  const digits = c.per_usd >= 100 ? 0 : 2;
  const rate = `${c.per_usd.toLocaleString("en-GB", { maximumFractionDigits: digits, minimumFractionDigits: digits })} ${c.currency} per US$`;
  if (c.ytd_vs_usd == null || !Number.isFinite(c.ytd_vs_usd)) return rate;
  const y = c.ytd_vs_usd;
  const rounded = Math.abs(y * 100).toFixed(1);
  if (Number(rounded) === 0) return `${rate}, unchanged against the dollar this year`;
  return `${rate}, ${y < 0 ? "down" : "up"} ${rounded}% against the dollar this year`;
}

/** The trading day most exchanges have prices for, and how many do. Stale tiles are not counted. */
export function latestPricing(tiles: Tile[]): { day: string; priced: number; total: number } | null {
  const live = tiles.filter((t) => !t.stale && validDay(t.as_of));
  if (!live.length) return null;
  // The date most exchanges share (ties go to the newer), so one tile dated a day ahead of the rest cannot stand for all.
  const counts = new Map<string, number>();
  for (const t of live) counts.set(t.as_of as string, (counts.get(t.as_of as string) ?? 0) + 1);
  const day = [...counts.entries()].sort((a, b) => b[1] - a[1] || b[0].localeCompare(a[0]))[0][0];
  return { day, priced: counts.get(day) as number, total: tiles.length };
}

/* ---------- Market wide movers ---------- */

const finite = (v: unknown): v is number => typeof v === "number" && Number.isFinite(v);
const signed = (v: number) => pctText(v);

export type IndexMoves = { day: string; best: { name: string; change: number } | null; worst: { name: string; change: number } | null };

/** The strongest and weakest index of the latest trading day. Estimated and stale indices are left out, and only
 * indices dated that day compete, so the comparison is like for like. Needs three indices to be worth ranking. */
export function indexMoves(tiles: Tile[]): IndexMoves | null {
  const rows = tiles
    .filter((t) => !t.stale && t.index && !t.index.stale && !t.index.estimated && finite(t.index.chg_1d) && validDay(t.index.date))
    .map((t) => ({ name: t.index!.name, change: t.index!.chg_1d as number, day: t.index!.date as string }));
  if (!rows.length) return null;
  const day = rows.map((r) => r.day).sort().at(-1) as string;
  const same = rows.filter((r) => r.day === day).sort((a, b) => b.change - a.change);
  if (same.length < 3) return null;
  const best = same[0].change > 0 ? { name: same[0].name, change: same[0].change } : null;
  const worstRow = same[same.length - 1];
  const worst = worstRow.change < 0 ? { name: worstRow.name, change: worstRow.change } : null;
  return best || worst ? { day, best, worst } : null;
}

export function indexMovesText(m: IndexMoves): string {
  const parts: string[] = [];
  if (m.best) parts.push(`strongest ${m.best.name} ${signed(m.best.change)}`);
  if (m.worst) parts.push(`weakest ${m.worst.name} ${signed(m.worst.change)}`);
  return `${shortDay(m.day)}: ${parts.join(", ")}.`;
}

export type Mover = { exchange: string; symbol: string; name: string; chg_1d: number | null; mcap_usd: number | null; date: string | null };

export const MOVER_MIN_MCAP_USD = 250e6;
export const MOVER_MIN_MOVE = 0.03;

/** The largest rise and fall among shares worth at least US$250m, so a thin micro cap does not stand for the day.
 * A move under 3% is not reported as a mover. Quotes more than three days older than the newest are ignored. */
export function shareMovers(gainers: Mover[] | null | undefined, losers: Mover[] | null | undefined): { up: Mover | null; down: Mover | null } | null {
  const all = [...(gainers ?? []), ...(losers ?? [])].filter((m) => validDay(m.date));
  if (!all.length) return null;
  const newest = all.map((m) => m.date as string).sort().at(-1) as string;
  const ok = (m: Mover) => finite(m.chg_1d) && finite(m.mcap_usd) && m.mcap_usd >= MOVER_MIN_MCAP_USD && validDay(m.date) && daysBetween(m.date, newest) <= 3;
  const up = (gainers ?? []).filter((m) => ok(m) && (m.chg_1d as number) >= MOVER_MIN_MOVE).sort((a, b) => (b.chg_1d as number) - (a.chg_1d as number))[0] ?? null;
  const down = (losers ?? []).filter((m) => ok(m) && (m.chg_1d as number) <= -MOVER_MIN_MOVE).sort((a, b) => (a.chg_1d as number) - (b.chg_1d as number))[0] ?? null;
  return up || down ? { up, down } : null;
}

export function shareMoversText(m: { up: Mover | null; down: Mover | null }): string {
  const one = (x: Mover) => `${x.name} (${x.exchange.toUpperCase()}) ${signed(x.chg_1d as number)}`;
  const parts: string[] = [];
  if (m.up) parts.push(`up, ${one(m.up)}`);
  if (m.down) parts.push(`down, ${one(m.down)}`);
  return `Largest moves among shares worth US$250m or more: ${parts.join("; ")}.`;
}

/** Weakest and strongest currency against the dollar since 1 January. The dollar itself and unchanged rates are left out. */
export function currencyExtremes(list: Currency[] | null | undefined): { weakest: Currency | null; strongest: Currency | null } | null {
  const rows = (list ?? []).filter((c) => c.currency !== "USD" && finite(c.ytd_vs_usd) && (c.ytd_vs_usd as number) !== 0);
  if (rows.length < 3) return null;
  const sorted = [...rows].sort((a, b) => (a.ytd_vs_usd as number) - (b.ytd_vs_usd as number));
  const weakest = (sorted[0].ytd_vs_usd as number) < 0 ? sorted[0] : null;
  const top = sorted[sorted.length - 1];
  const strongest = (top.ytd_vs_usd as number) > 0 ? top : null;
  return weakest || strongest ? { weakest, strongest } : null;
}

export function currencyExtremesText(e: { weakest: Currency | null; strongest: Currency | null }): string {
  const parts: string[] = [];
  if (e.weakest) parts.push(`weakest ${e.weakest.currency} ${signed(e.weakest.ytd_vs_usd as number)}`);
  if (e.strongest) parts.push(`strongest ${e.strongest.currency} ${signed(e.strongest.ytd_vs_usd as number)}`);
  return `Against the US dollar since 1 January: ${parts.join(", ")}.`;
}

export type Sector = { sector: string; shares: number; chg_1d: number | null };

/** Best and weakest sector of the day, counting only sectors with at least ten priced shares. */
export function sectorMoves(sectors: Sector[] | null | undefined): { best: Sector | null; worst: Sector | null } | null {
  const rows = (sectors ?? []).filter((s) => s.shares >= 10 && finite(s.chg_1d)).sort((a, b) => (b.chg_1d as number) - (a.chg_1d as number));
  if (rows.length < 3) return null;
  const best = (rows[0].chg_1d as number) > 0 ? rows[0] : null;
  const last = rows[rows.length - 1];
  const worst = (last.chg_1d as number) < 0 ? last : null;
  return best || worst ? { best, worst } : null;
}

export function sectorMovesText(m: { best: Sector | null; worst: Sector | null }): string {
  const parts: string[] = [];
  if (m.best) parts.push(`best ${m.best.sector} ${signed(m.best.chg_1d as number)}`);
  if (m.worst) parts.push(`weakest ${m.worst.sector} ${signed(m.worst.chg_1d as number)}`);
  return `Sectors across all exchanges: ${parts.join(", ")}.`;
}

export type PolicyRate = { country: string; rate: number; date: string | null; date_kind?: string | null; source?: string | null; country_name?: string | null };

const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];

/** The policy rate for a country, worded by what the date means: a decision, a rate in force from a month, a figure
 * confirmed or published on a day, or a reading from a third party feed. A date we cannot read is left out. */
export function policyText(rates: PolicyRate[] | null | undefined, iso2: string): string | null {
  const r = (rates ?? []).find((x) => x.country === iso2);
  if (!r || !finite(r.rate)) return null;
  const rate = `${Number(r.rate.toFixed(2))}%`;
  const src = r.source ? `${r.source}, ` : "";
  const d = r.date ?? "";
  let when: string | null = null;
  const month = /^\d{4}-(0[1-9]|1[0-2])$/.test(d) ? d : null;
  if (month) {
    when = `in force from ${MONTHS[Number(month.slice(5)) - 1]} ${month.slice(0, 4)}`;
  } else if (validDay(d)) {
    when = r.date_kind === "decision" ? `decided ${shortDay(d)}`
      : r.date_kind === "observation" ? `last reading ${shortDay(d)}`
      : `checked ${shortDay(d)}`;
  }
  return `Policy rate ${rate} (${src}${when ?? "date not published"}).`;
}

/* ---------- Companies the visitor follows ---------- */

/** What the price service needs to find a listing: names, tickers, country and currency. Quantities and costs from the
 * saved portfolio are never read here, so they cannot be sent anywhere. */
export type FollowedItem = { name: string; ticker: string; country: string; currency: string };

export const MAX_FOLLOWED = 60;

const text = (v: unknown, max: number): string => (typeof v === "string" ? v.trim().slice(0, max) : "");

/** Holdings from the browser's saved portfolio (name, ticker, country and currency only). Bad storage gives none. */
export function readHoldings(raw: string | null | undefined): FollowedItem[] {
  let parsed: unknown;
  try { parsed = raw ? JSON.parse(raw) : null; } catch { return []; }
  const list = (parsed as { holdings?: unknown } | null)?.holdings;
  if (!Array.isArray(list)) return [];
  const out: FollowedItem[] = [];
  for (const h of list) {
    const o = (h ?? {}) as Record<string, unknown>;
    const item = { name: text(o.name, 120), ticker: text(o.ticker, 24).toUpperCase(), country: text(o.country, 60), currency: text(o.currency, 3).toUpperCase() };
    if (item.name || item.ticker) out.push(item);
  }
  return out;
}

/** The ids of the watchlists saved in this browser, newest kept first, capped so the page never fans out. */
export function readWatchlistIds(raw: string | null | undefined, max = 5): string[] {
  let parsed: unknown;
  try { parsed = raw ? JSON.parse(raw) : null; } catch { return []; }
  if (!Array.isArray(parsed)) return [];
  const ids = parsed.map((r) => (r as { id?: unknown })?.id).filter((id): id is string => typeof id === "string" && /^[0-9a-f-]{36}$/i.test(id));
  return [...new Set(ids)].slice(0, max);
}

/** Holdings first (they carry a ticker), then followed company names, each once and capped. */
export function followedItems(holdings: FollowedItem[], watchNames: string[]): FollowedItem[] {
  const seen = new Set<string>();
  const out: FollowedItem[] = [];
  const add = (item: FollowedItem) => {
    const keys = [item.name.toLowerCase(), item.ticker].filter(Boolean);
    if (!keys.length || keys.some((k) => seen.has(k))) return;
    keys.forEach((k) => seen.add(k));
    out.push(item);
  };
  holdings.forEach(add);
  watchNames.map((n) => text(n, 120)).filter(Boolean).forEach((name) => add({ name, ticker: "", country: "", currency: "" }));
  return out.slice(0, MAX_FOLLOWED);
}

export type PricedQuote = { exchange?: string | null; exchange_name?: string | null; symbol?: string | null; name?: string | null; price?: number | null; currency?: string | null; chg_1d?: number | null; date?: string | null; stale?: boolean | null } | null;

export type FollowedMoves = { total: number; priced: number; day: string; movers: { name: string; venue: string; change: number }[] };

/** The day's biggest moves among the companies the visitor follows. Only fresh quotes count (not stale, dated in the
 * last three days of the newest), and a move beyond 60% is treated as a data fault. A company the snapshot cannot
 * match is counted in the total but never shown. */
export function followedMoves(items: FollowedItem[], results: PricedQuote[] | null | undefined, maxMovers = 3): FollowedMoves | null {
  if (!items.length || !results) return null;
  const fresh = results
    .map((q, i) => ({ q, i }))
    .filter(({ q }) => q && !q.stale && finite(q.price) && finite(q.chg_1d) && Math.abs(q.chg_1d as number) <= 0.6 && validDay(q.date)) as { q: NonNullable<PricedQuote>; i: number }[];
  if (!fresh.length) return null;
  const newest = fresh.map(({ q }) => q.date as string).sort().at(-1) as string;
  const recent = fresh.filter(({ q }) => daysBetween(q.date as string, newest) <= 3);
  const seen = new Set<string>();
  const movers = recent
    .filter(({ q }) => { const k = `${q.exchange}:${q.symbol}`; if (seen.has(k)) return false; seen.add(k); return true; })
    .sort((a, b) => Math.abs(b.q.chg_1d as number) - Math.abs(a.q.chg_1d as number))
    .slice(0, maxMovers)
    .map(({ q, i }) => ({ name: q.name || items[i]?.name || q.symbol || "Company", venue: (q.exchange || q.exchange_name || "").toString().toUpperCase(), change: q.chg_1d as number }));
  return { total: items.length, priced: recent.length, day: newest, movers };
}

export function followedMovesText(m: FollowedMoves): string {
  const list = m.movers.map((x) => `${x.name}${x.venue ? ` (${x.venue})` : ""} ${signed(x.change)}`).join(", ");
  return `${plural(m.priced, "of your companies has", "of your companies have")} a price for ${shortDay(m.day)} (${m.total} followed). Biggest moves: ${list}.`;
}

/* ---------- Fact of the day ---------- */

export type Fact = { label: string; text: string };

export function usdText(n: number | null | undefined): string | null {
  if (n == null || !Number.isFinite(n) || n <= 0) return null;
  // One decimal, dropping only a trailing ".0", so $14.5bn never reads as $15bn.
  const one = (v: number) => v.toFixed(1).replace(/\.0$/, "");
  if (n >= 1e9) return `$${one(n / 1e9)}bn`;
  if (n >= 1e6) return `$${one(n / 1e6)}m`;
  return `$${Math.round(n / 1e3).toLocaleString("en-GB")}k`;
}

type PulseLike = {
  deals?: {
    window_days?: number;
    active_investors?: { name: string; deals: number }[];
    top_countries?: { name: string; deals: number }[];
  };
} | null | undefined;
type DealLike = {
  headline?: string | null; amount_usd?: number | null; country?: string | null; announced?: string | null;
  buyer?: string | null; seller?: string | null; investors?: (string | null)[] | null;
};

/** A deal is stated as "the largest" only when someone is named on the other side: a buyer, a seller or an investor. A
 * large figure with nobody named is too easily a misread headline to be put forward as a fact. */
export function hasNamedParty(d: DealLike): boolean {
  const named = (x: unknown) => typeof x === "string" && x.trim().length > 1;
  return named(d.buyer) || named(d.seller) || (d.investors ?? []).some(named);
}

/** Whether a headline already states this dollar amount ("$100 Million", "$4.3bn", "US$1.5m"), so it is not added again. */
export function headlineStatesAmount(headline: string, usd: number): boolean {
  const unit: Record<string, number> = { m: 1e6, mn: 1e6, million: 1e6, b: 1e9, bn: 1e9, billion: 1e9, k: 1e3, thousand: 1e3 };
  for (const m of headline.matchAll(/(?:US)?\$\s?(\d+(?:[.,]\d+)?)\s?(million|billion|thousand|mn|bn|m|b|k)\b/gi)) {
    const v = Number(m[1].replace(",", ".")) * unit[m[2].toLowerCase()];
    if (Number.isFinite(v) && Math.abs(v - usd) <= usd * 0.01) return true;
  }
  return false;
}

/** The facts we can state from the data. A deal counts as the largest African deal only when it carries a country,
 * so a record without one is never presented as African. */
export function buildFacts(pulse: PulseLike, largestDeals: DealLike[] | null | undefined): Fact[] {
  const facts: Fact[] = [];
  const window = pulse?.deals?.window_days ?? 30;
  const top = pulse?.deals?.active_investors?.[0];
  if (top?.name && top.deals > 0) facts.push({ label: "Top investor", text: `${top.name}, ${plural(top.deals, "deal")} in the last ${window} days.` });
  const country = pulse?.deals?.top_countries?.[0];
  if (country?.name && country.deals > 0) facts.push({ label: "Busiest market", text: `${country.name}, ${plural(country.deals, "deal")} in the last ${window} days.` });
  const big = (largestDeals ?? []).find((d) => d.headline && d.country && usdText(d.amount_usd) && hasNamedParty(d));
  if (big) facts.push({ label: "Top deal", text: `${big.headline}${headlineStatesAmount(big.headline as string, big.amount_usd as number) ? "" : ` (${usdText(big.amount_usd)})`}, the largest disclosed in the last ${window} days.` });
  return facts;
}

export type InvestorLike = { name?: string | null; type_inferred?: boolean | null; deal_count?: number | null };
export type RiskLike = { score?: number | null; tier?: string | null; partial?: boolean | null; coverage?: number | null };

/** The facts we can state about one country: its largest disclosed deal in the window, its most active investor (a
 * named institution with at least two deals, not an inferred type) and its country risk score when all seven components
 * are present. Each is left out when the data does not support it. */
export function countryFacts(input: {
  largest: DealLike[] | null | undefined; investors: InvestorLike[] | null | undefined; risk: RiskLike | null | undefined; windowDays: number;
}): Fact[] {
  const facts: Fact[] = [];
  const { investors, risk, windowDays } = input;
  const largest = (input.largest ?? []).find((d) => d.headline && usdText(d.amount_usd) && hasNamedParty(d));
  if (largest?.headline && usdText(largest.amount_usd)) {
    // The amount is added only when the headline does not already state it.
    const amount = usdText(largest.amount_usd) as string;
    const shown = headlineStatesAmount(largest.headline, largest.amount_usd as number) ? "" : ` (${amount})`;
    facts.push({ label: "Top deal", text: `${clip(largest.headline, 110)}${shown}, the largest disclosed in the last ${windowDays} days.` });
  }
  const top = (investors ?? [])
    .filter((i) => i.name && !i.type_inferred && finite(i.deal_count) && i.deal_count >= 2)
    .sort((a, b) => (b.deal_count as number) - (a.deal_count as number))[0];
  if (top?.name) facts.push({ label: "Top investor", text: `${top.name}, ${plural(top.deal_count as number, "deal")} in the last ${windowDays} days.` });
  if (risk && finite(risk.score) && risk.tier && !risk.partial && risk.coverage === 1) {
    facts.push({ label: "Country risk", text: `${Math.round(risk.score)} out of 100, ${risk.tier} (higher is riskier).` });
  }
  return facts;
}

/** One fact for the day, the same all day for everyone so the page reads the same on a refresh. */
export function factOfTheDay(today: string, facts: Fact[]): Fact | null {
  if (!facts.length || !validDay(today)) return null;
  const n = Math.floor(Date.parse(`${today}T00:00:00Z`) / MS_DAY);
  return facts[n % facts.length];
}

/* ---------- Next election ---------- */

export type ElectionDate = { country: string; kind: string; date: string; label: string };

/** The next election on or after today from the dated list, with the days to go. Dates that carry only a month
 * ("expected") are skipped: they cannot be counted down honestly. */
export function nextElection(today: string, list: ElectionDate[]): (ElectionDate & { days: number }) | null {
  if (!validDay(today)) return null;
  const upcoming = list
    .filter((e) => validDay(e.date) && e.date >= today && !/expected/i.test(e.label))
    .sort((a, b) => a.date.localeCompare(b.date));
  const e = upcoming[0];
  return e ? { ...e, days: daysBetween(today, e.date) } : null;
}

export function countdownText(e: ElectionDate & { days: number }, scoped = false): string {
  const when = e.days === 0 ? "today" : e.days === 1 ? "tomorrow" : `in ${e.days} days`;
  // On a country's own strip the country is already named, so the line leads with the kind of election.
  return scoped ? `${e.kind}: ${e.label}, ${when}.` : `${e.country}, ${e.kind.toLowerCase()}: ${e.label}, ${when}.`;
}
