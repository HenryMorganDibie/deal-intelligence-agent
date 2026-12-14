"use client";

import { useEffect, useState } from "react";
import { UPCOMING_AFRICA } from "../lib/elections";
import { apiUrl } from "../lib/api-base";
import {
  HOME_MARKETS, buildFacts, countdownText, currencyExtremes, currencyExtremesText, currencyLine, factOfTheDay, indexMoves,
  indexMovesText, isHomeMarket, latestPricing, localDay, marketForTimezone, move, nextElection, pctText, pickTile,
  followedItems, followedMoves, followedMovesText, policyText, readHoldings, readWatchlistIds, rollVisit, sectorMoves, sectorMovesText, shareMovers, shareMoversText, shortDay, sinceLine, sinceWindow,
  type Currency, type Fact, type PricedQuote, type Mover, type PolicyRate, type Sector, type Tile,
} from "../lib/home-strip";

/* The strip under the home greeting. The page is edge cached for everyone, so everything personal (last visit, home
 * market) is read and fetched here in the browser, from the same public data endpoints the rest of the site uses.
 * Nothing is sent about the visitor: the last visit and the chosen market stay in this browser's local storage. A row
 * that cannot be built from real data is left out, never filled in. */

const VISIT_KEY = "di:visit";
const MARKET_KEY = "di:home-market";
const PORTFOLIO_KEY = "deal-intelligence-markets-portfolio-v1";   // the saved portfolio (read here for names only)
const WATCHLISTS_KEY = "deal-intel:watchlists";                     // the watchlists saved in this browser

function remembered(key: string): string | null {
  try { return window.localStorage.getItem(key); } catch { return null; }
}
function remember(key: string, value: string): void {
  try { window.localStorage.setItem(key, value); } catch { /* private mode or blocked storage: the strip still works */ }
}

async function getJson<T>(path: string, signal: AbortSignal): Promise<T | null> {
  try {
    const r = await fetch(apiUrl(path), { signal });
    return r.ok ? ((await r.json()) as T) : null;
  } catch {
    return null;
  }
}

type Pulse = { deals?: { since?: string; window_days?: number; active_investors?: { name: string; deals: number }[]; top_countries?: { name: string; deals: number }[] } };
type Deals = { total_matching?: number; deals?: { headline?: string | null; amount_usd?: number | null; country?: string | null; announced?: string | null }[] };
type Events = { count?: number };
type Overview = { exchanges?: Tile[]; currencies?: Currency[]; gainers?: Mover[]; losers?: Mover[]; sectors?: Sector[] };
type Instruments = { policy_rates?: PolicyRate[] };

type Row = { key: string; label: string; body: React.ReactNode; more?: React.ReactNode };
type Watchlist = { watchlist?: { companies?: unknown } };

async function postJson<T>(path: string, body: unknown, signal: AbortSignal): Promise<T | null> {
  try {
    const r = await fetch(apiUrl(path), { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body), signal });
    return r.ok ? ((await r.json()) as T) : null;
  } catch {
    return null;
  }
}

export function HomeStrip() {
  const [rows, setRows] = useState<Row[]>([]);
  const [settled, setSettled] = useState(false);
  const [market, setMarket] = useState<string | null>(null);
  const [built, setBuilt] = useState<{ market: string; row: Row | null } | null>(null);
  const [overview, setOverview] = useState<Overview | null>(null);
  const [policy, setPolicy] = useState<PolicyRate[] | null>(null);
  const [expanded, setExpanded] = useState(false);
  const [mine, setMine] = useState<Row | null>(null);

  // Day-level rows, built once per visit: since last visit, prices on file, fact of the day, next election.
  useEffect(() => {
    const ctl = new AbortController();
    const timer = window.setTimeout(() => ctl.abort(), 9000);
    const today = localDay(new Date());

    const memory = rollVisit(remembered(VISIT_KEY), today);
    remember(VISIT_KEY, JSON.stringify(memory));
    const saved = remembered(MARKET_KEY);
    let zone: string | null = null;
    try { zone = Intl.DateTimeFormat().resolvedOptions().timeZone; } catch { zone = null; }

    const window_ = sinceWindow(memory.prev, today);
    const election = nextElection(today, UPCOMING_AFRICA);

    (async () => {
      setMarket(isHomeMarket(saved) ? saved : marketForTimezone(zone));
      const [pulse, ov, deals, events, instruments] = await Promise.all([
        getJson<Pulse>("/api/pulse", ctl.signal),
        getJson<Overview>("/api/markets/overview", ctl.signal),
        getJson<Deals>(`/api/deals?since=${window_.since}&limit=1`, ctl.signal),
        getJson<Events>(`/api/events?since=${window_.since}&limit=1`, ctl.signal),
        getJson<Instruments>("/api/markets/instruments", ctl.signal),
      ]);
      const largest = pulse?.deals?.since
        ? await getJson<Deals>(`/api/deals?since=${pulse.deals.since}&sort_by=largest&limit=10`, ctl.signal)
        : null;

      const next: Row[] = [];
      const line = sinceLine(window_, deals?.total_matching ?? null, events?.count ?? null);
      if (line) next.push({ key: "since", label: window_.kind === "visit" ? "Since you were last here" : "Lately", body: line });

      const ix = ov?.exchanges ? indexMoves(ov.exchanges) : null;
      if (ix) next.push({ key: "indices", label: "Indices", body: indexMovesText(ix) });
      const sh = shareMovers(ov?.gainers, ov?.losers);
      if (sh) next.push({ key: "shares", label: "Shares", body: shareMoversText(sh) });
      const fxs = currencyExtremes(ov?.currencies);
      if (fxs) next.push({ key: "fx", label: "Currencies", body: currencyExtremesText(fxs) });
      const sec = sectorMoves(ov?.sectors);
      if (sec) next.push({ key: "sectors", label: "Sectors", body: sectorMovesText(sec) });

      const pricing = ov?.exchanges ? latestPricing(ov.exchanges) : null;
      if (pricing) {
        next.push({ key: "prices", label: "Prices on file", body: `${shortDay(pricing.day)}: ${pricing.priced} of ${pricing.total} African exchanges.` });
      }

      const fact: Fact | null = factOfTheDay(today, buildFacts(pulse, largest?.deals));
      if (fact) next.push({ key: "fact", label: fact.label, body: fact.text });

      if (election) next.push({ key: "election", label: "Next election", body: countdownText(election) });

      setPolicy(instruments?.policy_rates ?? null);
      setOverview(ov);
      setRows(next);
      setSettled(true);
    })();

    return () => { window.clearTimeout(timer); ctl.abort(); };
  }, []);

  // The companies this visitor follows (saved portfolio and watchlists in this browser), priced from the daily snapshot.
  // Only names, tickers, country and currency are sent, to this site's own price service; quantities and costs are
  // never read. Nothing is shown when nothing is saved or nothing matches.
  useEffect(() => {
    const holdings = readHoldings(remembered(PORTFOLIO_KEY));
    const ids = readWatchlistIds(remembered(WATCHLISTS_KEY));
    if (!holdings.length && !ids.length) return;
    const ctl = new AbortController();
    const timer = window.setTimeout(() => ctl.abort(), 9000);
    (async () => {
      const since = localDay(new Date());
      const lists = await Promise.all(ids.map((id) => getJson<Watchlist>(`/api/watchlists/${id}?since=${since}`, ctl.signal)));
      const names = lists.flatMap((l) => (Array.isArray(l?.watchlist?.companies) ? (l!.watchlist!.companies as unknown[]) : []))
        .filter((n): n is string => typeof n === "string");
      const items = followedItems(holdings, names);
      if (!items.length) return;
      const priced = await postJson<{ results?: PricedQuote[] }>("/api/markets/prices", { items }, ctl.signal);
      const moves = followedMoves(items, priced?.results);
      if (moves) setMine({ key: "mine", label: "Your companies", body: followedMovesText(moves) });
    })();
    return () => { window.clearTimeout(timer); ctl.abort(); };
  }, []);

  // Home market row: rebuilt when the visitor picks another market.
  useEffect(() => {
    if (!market || !overview?.exchanges) return;
    const name = HOME_MARKETS.find((m) => m.iso2 === market)?.name ?? market;
    const ctl = new AbortController();
    const tile = pickTile(overview.exchanges, market);
    const m = tile ? move(tile) : null;
    const fx = tile ? currencyLine(overview.currencies?.find((c) => c.currency === tile.currency)) : null;
    (async () => {
      const latest = await getJson<Deals>(`/api/deals?country=${market}&sort_by=newest&limit=1`, ctl.signal);
      const deal = latest?.deals?.[0];
      const lead: React.ReactNode[] = [];
      const rest: React.ReactNode[] = [];
      if (tile && m) {
        const tone = m.change > 0 ? "text-verified" : m.change < 0 ? "text-risk" : "text-[color:var(--muted)]";
        lead.push(
          <span key="move">
            {m.label} <span className={tone}>{pctText(m.change)}</span>
            {m.basis !== "index" ? <> ({m.basis})</> : null}
            {tile.as_of ? <> on {shortDay(tile.as_of)}</> : null}.
          </span>,
        );
      }
      if (fx) lead.push(<span key="fx">{fx}.</span>);
      const pol = policyText(policy, market);
      if (pol) rest.push(<span key="pol">{pol}</span>);
      if (deal?.headline) {
        rest.push(<span key="deal">Latest deal: {deal.headline}{deal.announced ? ` (${shortDay(deal.announced)})` : ""}.</span>);
      }
      const join = (xs: React.ReactNode[]) => xs.reduce<React.ReactNode[]>((a, p, i) => (i ? [...a, " ", p] : [p]), []);
      // With no move or rate to lead with, the details lead instead.
      const body = lead.length ? join(lead) : join(rest);
      const more = lead.length && rest.length ? join(rest) : undefined;
      setBuilt({ market, row: body.length ? { key: "market", label: name, body, more } : null });
    })();
    return () => ctl.abort();
  }, [market, overview, policy]);

  function choose(code: string) {
    if (!isHomeMarket(code)) return;
    remember(MARKET_KEY, code);
    setMarket(code);
  }

  const marketRow = built && built.market === market ? built.row : null;
  const all = [...(mine ? [mine] : []), ...(marketRow ? [marketRow] : []), ...rows];
  // Two rows by default; everything else, and the longer details of a row, sit behind one quiet link.
  const LIMIT = 2;
  const shown = expanded ? all : all.slice(0, LIMIT);
  const hidden = all.length - LIMIT + (all.slice(0, LIMIT).some((r) => r.more) ? 1 : 0);
  if (settled && !all.length && !overview) return null;

  return (
    <section aria-label="Today on Deal Intelligence" className={`mb-6 max-w-xl border-l hairline pl-4 ${settled ? "" : "min-h-[4.5rem]"}`}>
      <ul className="grid gap-1.5">
        {shown.map((r) => (
          <li key={r.key} className="text-[0.8125rem] leading-snug">
            <span className="mr-2 text-[0.6875rem] uppercase tracking-[0.08em] text-[color:var(--dim)]">{r.label}</span>
            <span className="text-[color:var(--muted)]">{r.body}{expanded && r.more ? <> {r.more}</> : null}</span>
          </li>
        ))}
      </ul>
      <div className="mt-2 flex flex-wrap items-center gap-x-4 gap-y-1 text-[0.75rem] text-[color:var(--dim)]">
        {hidden > 0 && (
          <button type="button" onClick={() => setExpanded((v) => !v)} aria-expanded={expanded} className="underline-offset-2 hover:text-[color:var(--text)] hover:underline">
            {expanded ? "Less" : "More today"}
          </button>
        )}
        <label className="flex items-center gap-1.5">
          <span>Market</span>
          <select
            aria-label="Choose your market"
            className="cursor-pointer appearance-none border-0 bg-transparent p-0 text-[0.75rem] text-[color:var(--muted)] underline decoration-dotted underline-offset-2 focus:outline-none focus-visible:ring-1"
            value={market ?? ""}
            onChange={(e) => choose(e.target.value)}
          >
            {!market && <option value="" disabled>Choose</option>}
            {HOME_MARKETS.map((m) => <option key={m.iso2} value={m.iso2}>{m.name}</option>)}
          </select>
        </label>
      </div>
    </section>
  );
}