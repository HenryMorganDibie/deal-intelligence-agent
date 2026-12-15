"use client";

import { useEffect, useRef, useState } from "react";
import { UPCOMING_AFRICA } from "../lib/elections";
import { apiUrl } from "../lib/api-base";
import {
  HOME_MARKETS, addDays, buildFacts, countdownText, currencyExtremes, currencyExtremesText, currencyLine, factOfTheDay, indexMoves,
  HOME_MARKET_EVENT, HOME_MARKET_KEY, countryFacts, indexMovesText, storyText, topStory, type NewsEvent, isHomeMarket, latestPricing, localDay, marketForTimezone, move, nextElection, pctText, pickTile, tileIsRecent,
  clip, followedItems, followedMoves, followedMovesText, policyText, readHoldings, readWatchlistIds, rollVisit, sectorMoves, sectorMovesText, shareMovers, shareMoversText, shortDay, sinceLine, sinceWindow,
  type Currency, type Fact, type InvestorLike, type RiskLike, type SincePlace, type SinceWindow, type PricedQuote, type Mover, type PolicyRate, type Sector, type Tile,
} from "../lib/home-strip";

/* The strip under the home greeting. The page is edge cached for everyone, so everything personal (last visit, home
 * market) is read and fetched here in the browser, from the same public data endpoints the rest of the site uses.
 * Nothing is sent about the visitor: the last visit and the chosen market stay in this browser's local storage. A row
 * that cannot be built from real data is left out, never filled in. */

const VISIT_KEY = "di:visit";
const MARKET_KEY = HOME_MARKET_KEY;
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
  const [local, setLocal] = useState<{ market: string; rows: Row[] } | null>(null);
  const [mine, setMine] = useState<Row | null>(null);
  // The counts behind the "Lately" line: the continent's, and the chosen market's own.
  const [since, setSince] = useState<{ window: SinceWindow; deals: number | null; events: number | null } | null>(null);
  const [own, setOwn] = useState<{ market: string; deals: number | null; events: number | null } | null>(null);
  const [picking, setPicking] = useState(false);
  const [place, setPlace] = useState<{ up: boolean; shift: number }>({ up: false, shift: 0 });
  const buttonRef = useRef<HTMLButtonElement>(null);
  const pickerRef = useRef<HTMLDivElement>(null);

  // The market picker closes on Escape and on a click or tap outside it.
  useEffect(() => {
    if (!picking) return;
    const onKey = (e: KeyboardEvent) => { if (e.key === "Escape") setPicking(false); };
    const onDown = (e: PointerEvent) => { if (pickerRef.current && !pickerRef.current.contains(e.target as Node)) setPicking(false); };
    document.addEventListener("keydown", onKey);
    document.addEventListener("pointerdown", onDown);
    return () => { document.removeEventListener("keydown", onKey); document.removeEventListener("pointerdown", onDown); };
  }, [picking]);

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
      setSince({ window: window_, deals: deals?.total_matching ?? null, events: events?.count ?? null });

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

  // The chosen market's own deal and event counts for the same window, so the "Lately" line changes with the market.
  useEffect(() => {
    if (!market || !since) return;
    const ctl = new AbortController();
    (async () => {
      const [d, e] = await Promise.all([
        getJson<Deals>(`/api/deals?country=${market}&since=${since.window.since}&limit=1`, ctl.signal),
        getJson<Events>(`/api/events?country=${market}&since=${since.window.since}&limit=1`, ctl.signal),
      ]);
      if (!ctl.signal.aborted) setOwn({ market, deals: d?.total_matching ?? null, events: e?.count ?? null });
    })();
    return () => ctl.abort();
  }, [market, since]);

  // The chosen market's own news and next election. Once a market is chosen, nothing on the strip is about another
  // country: the continental rows give way to these.
  useEffect(() => {
    if (!market) return;
    const ctl = new AbortController();
    const name = HOME_MARKETS.find((m) => m.iso2 === market)?.name ?? market;
    const today = localDay(new Date());
    (async () => {
      const FACT_DAYS = 30;
      const from = addDays(today, -FACT_DAYS);
      const [feed, big, board, country] = await Promise.all([
        getJson<{ events?: NewsEvent[] }>(`/api/events?country=${market}&since=${addDays(today, -7)}&limit=60`, ctl.signal),
        getJson<Deals>(`/api/deals?country=${market}&since=${from}&sort_by=largest&limit=1`, ctl.signal),
        getJson<{ investors?: InvestorLike[] }>(`/api/investors?country=${market}&since=${from}&limit=10`, ctl.signal),
        getJson<{ risk?: RiskLike }>(`/api/countries/${market}`, ctl.signal),
      ]);
      if (ctl.signal.aborted) return;
      const rows: Row[] = [];
      const story = topStory(feed?.events, today);
      if (story) rows.push({ key: "news", label: "In the news", body: storyText(story) });
      const vote = nextElection(today, UPCOMING_AFRICA.filter((e) => e.country === name));
      if (vote) rows.push({ key: "election", label: "Next election", body: countdownText(vote) });
      const fact = factOfTheDay(today, countryFacts({ largest: big?.deals?.[0], investors: board?.investors, risk: country?.risk, windowDays: FACT_DAYS }));
      if (fact) rows.push({ key: "fact", label: fact.label, body: fact.text });
      setLocal({ market, rows });
    })();
    return () => ctl.abort();
  }, [market]);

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
      // A price more than a few days behind is not shown as the market's move (the strip then leads with the rate).
      if (tile && m && tileIsRecent(tile, localDay(new Date()))) {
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
        rest.push(<span key="deal">Latest deal: {clip(deal.headline)}{deal.announced ? ` (${shortDay(deal.announced)})` : ""}.</span>);
      }
      const join = (xs: React.ReactNode[]) => xs.reduce<React.ReactNode[]>((a, p, i) => (i ? [...a, " ", p] : [p]), []);
      // With no move or rate to lead with, the details lead instead.
      const body = lead.length ? join(lead) : join(rest);
      const more = lead.length && rest.length ? join(rest) : undefined;
      setBuilt({ market, row: body.length ? { key: "market", label: name, body, more } : null });
    })();
    return () => ctl.abort();
  }, [market, overview, policy]);

  // Opens the list where it fits: upward when there is more room above than below, and shifted left when it would run
  // past the right edge of the screen (the button sits right of centre on a phone).
  function togglePicker() {
    if (picking) { setPicking(false); return; }
    const r = buttonRef.current?.getBoundingClientRect();
    if (r) {
      const panelW = Math.min(272, window.innerWidth - 32);
      const panelH = 22 * 16;
      const below = window.innerHeight - r.bottom;
      setPlace({ up: below < panelH && r.top > below, shift: Math.min(0, window.innerWidth - 16 - (r.left + panelW)) });
    }
    setPicking(true);
  }

  function choose(code: string) {
    if (!isHomeMarket(code)) return;
    remember(MARKET_KEY, code);
    try { window.dispatchEvent(new CustomEvent(HOME_MARKET_EVENT, { detail: code })); } catch { /* nothing else listens */ }
    setMarket(code);
    setPicking(false);
  }

  const marketRow = built && built.market === market ? built.row : null;
  const sincePlace: SincePlace | null = market && own && own.market === market
    ? { name: HOME_MARKETS.find((m) => m.iso2 === market)?.name ?? market, deals: own.deals, events: own.events } : null;
  const sinceText = since ? sinceLine(since.window, since.deals, since.events, sincePlace) : null;
  const sinceRow: Row | null = since && sinceText
    ? { key: "since", label: since.window.kind === "visit" ? "Since you were last here" : "Lately", body: sinceText } : null;
  // A chosen market sees only its own rows; the continental ones stay for a visitor with no market.
  const own_rows = market && local && local.market === market ? local.rows : [];
  const all = market
    ? [...(mine ? [mine] : []), ...(marketRow ? [marketRow] : []), ...(sinceRow ? [sinceRow] : []), ...own_rows]
    : [...(mine ? [mine] : []), ...(sinceRow ? [sinceRow] : []), ...rows];
  // Two rows by default; everything else, and the longer details of a row, sit behind one quiet link.
  const LIMIT = 2;
  const shown = expanded ? all : all.slice(0, LIMIT);
  const hidden = all.length - LIMIT + (all.slice(0, LIMIT).some((r) => r.more) ? 1 : 0);
  if (settled && !all.length && !overview) return null;

  return (
    <section aria-label="Today on Deal Intelligence" className={`mb-5 border-l hairline pl-4 ${settled ? "" : "min-h-[4.5rem]"}`}>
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
        <div ref={pickerRef} className="relative">
          <button
            ref={buttonRef}
            type="button"
            onClick={togglePicker}
            aria-haspopup="listbox"
            aria-expanded={picking}
            className="inline-flex items-center gap-1.5 hover:text-[color:var(--text)]"
          >
            <span>Market</span>
            <span className="text-[color:var(--muted)]">{HOME_MARKETS.find((m) => m.iso2 === market)?.name ?? "Choose"}</span>
            <svg aria-hidden width="10" height="10" viewBox="0 0 10 10" className={`transition-transform ${picking ? "rotate-180" : ""}`}><path d="M2 3.5 5 6.5 8 3.5" fill="none" stroke="currentColor" strokeWidth="1.4" strokeLinecap="round" strokeLinejoin="round" /></svg>
          </button>
          {picking && (
            <ul
              role="listbox"
              aria-label="Choose your market"
              style={{ left: place.shift }}
              className={`absolute z-30 grid ${place.up ? "bottom-full mb-2" : "top-full mt-2"} max-h-[22rem] w-[min(17rem,calc(100vw-2rem))] grid-cols-2 gap-0.5 overflow-auto rounded-xl border border-[color:var(--line-strong)] bg-[color:var(--panel)] p-1.5 shadow-[0_18px_40px_-12px_var(--shadow)]`}
            >
              {HOME_MARKETS.map((m) => (
                <li key={m.iso2} role="option" aria-selected={m.iso2 === market}>
                  <button
                    type="button"
                    onClick={() => choose(m.iso2)}
                    className={`w-full rounded-lg px-2.5 py-1.5 text-left text-[0.8125rem] transition-colors hover:bg-white/[0.06] ${m.iso2 === market ? "bg-white/[0.06] text-[color:var(--text)]" : "text-[color:var(--muted)]"}`}
                  >
                    {m.name}
                  </button>
                </li>
              ))}
            </ul>
          )}
        </div>
      </div>
    </section>
  );
}