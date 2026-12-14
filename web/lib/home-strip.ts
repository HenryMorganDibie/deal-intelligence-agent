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

/** The line shown for the counts, or null when there is nothing to report. */
export function sinceLine(w: SinceWindow, deals: number | null, events: number | null): string | null {
  const parts: string[] = [];
  if (deals != null && deals > 0) parts.push(plural(deals, "deal"));
  if (events != null && events > 0) parts.push(plural(events, "corporate event"));
  if (!parts.length) return null;
  const what = parts.join(" and ");
  return w.kind === "visit"
    ? `${what} announced since your last visit on ${weekdayDay(w.lastVisit)}.`
    : `${what} in the last ${w.days} days.`;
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
type DealLike = { headline?: string | null; amount_usd?: number | null; country?: string | null; announced?: string | null };

/** The facts we can state from the data. A deal counts as the largest African deal only when it carries a country,
 * so a record without one is never presented as African. */
export function buildFacts(pulse: PulseLike, largestDeals: DealLike[] | null | undefined): Fact[] {
  const facts: Fact[] = [];
  const window = pulse?.deals?.window_days ?? 30;
  const top = pulse?.deals?.active_investors?.[0];
  if (top?.name && top.deals > 0) facts.push({ label: `Most active investor, last ${window} days`, text: `${top.name}, ${plural(top.deals, "deal")}.` });
  const country = pulse?.deals?.top_countries?.[0];
  if (country?.name && country.deals > 0) facts.push({ label: `Busiest market, last ${window} days`, text: `${country.name}, ${plural(country.deals, "deal")}.` });
  const big = (largestDeals ?? []).find((d) => d.headline && d.country && usdText(d.amount_usd));
  if (big) facts.push({ label: `Largest disclosed deal, last ${window} days`, text: `${big.headline} (${usdText(big.amount_usd)}).` });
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

export function countdownText(e: ElectionDate & { days: number }): string {
  const when = e.days === 0 ? "today" : e.days === 1 ? "tomorrow" : `in ${e.days} days`;
  return `${e.country}, ${e.kind.toLowerCase()}: ${e.label}, ${when}.`;
}
