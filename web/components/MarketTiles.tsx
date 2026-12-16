"use client";

import { useEffect, useState } from "react";
import type { ExchangeTile } from "../lib/markets-data";
import { HOME_MARKET_EVENT, HOME_MARKET_KEY, isHomeMarket, marketForTimezone, pinTile } from "../lib/home-strip";
import { pct, tone } from "../lib/market-format";

const SHOWN = 8;

/** The exchange tiles of the homepage markets section. Rendered on the server in snapshot order; in the browser the
 * visitor's own market (the one chosen in the strip above, else the one for their time zone) moves to the front. */
export function MarketTiles({ tiles }: { tiles: ExchangeTile[] }) {
  const [market, setMarket] = useState<string | null>(null);

  useEffect(() => {
    let saved: string | null = null;
    try { saved = window.localStorage.getItem(HOME_MARKET_KEY); } catch { saved = null; }
    let zone: string | null = null;
    try { zone = Intl.DateTimeFormat().resolvedOptions().timeZone; } catch { zone = null; }
    // Browser-only storage can be read only after mount; the server render keeps the snapshot order.
    // eslint-disable-next-line react-hooks/set-state-in-effect
    setMarket(isHomeMarket(saved) ? saved : marketForTimezone(zone));
    const onChange = (e: Event) => {
      const code = (e as CustomEvent<string>).detail;
      if (isHomeMarket(code)) setMarket(code);
    };
    window.addEventListener(HOME_MARKET_EVENT, onChange);
    return () => window.removeEventListener(HOME_MARKET_EVENT, onChange);
  }, []);

  const { tiles: shown, pinned } = pinTile(tiles, market, SHOWN);
  const anyFromPrices = shown.some((t) => !(t.index && !t.index.stale && t.index.chg_1d != null) && t.market_chg_1d != null);
  const anyNoYtd = shown.some((t) => (t.ytd_usd ?? t.ytd_median_usd) == null);
  return (
    <>
    <div className="mt-3 grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
      {shown.map((t, i) => {
        const ytd = t.ytd_usd ?? t.ytd_median_usd;
        // The index's day move when it is current; otherwise the move in the exchange's own share prices
        // (marked *), as on the Markets page, rather than n/a.
        const indexMove = t.index && !t.index.stale && t.index.chg_1d != null ? t.index.chg_1d : null;
        const today = indexMove ?? t.market_chg_1d ?? null;
        const fromPrices = indexMove == null && today != null;
        const mine = pinned === t;
        return (
          <a key={t.exchange} href={`/markets/screener?exchange=${t.exchange}`}
            className={`panel p-4 transition hover:bg-white/[0.03] ${i >= 4 ? "hidden sm:block" : ""}`}>
            <p className="flex items-baseline justify-between gap-2 text-sm font-medium">
              <span className="truncate">{t.name}</span>
              {mine && <span className="shrink-0 text-[0.6875rem] font-normal text-verified">Your market</span>}
            </p>
            <div className="mt-2 flex items-baseline justify-between gap-2">
              <span className="text-xs text-[color:var(--dim)]">{t.index?.name ?? t.exchange.toUpperCase()}</span>
              <span className={`kbd text-sm ${tone(today)}`}
                title={fromPrices ? `From share prices (${t.market_chg_basis ?? "today's closes"}); the index has no current daily move` : undefined}>
                {pct(today, 2)}{fromPrices ? "*" : ""}
              </span>
            </div>
            <div className="mt-1 flex items-baseline justify-between gap-2 text-xs">
              <span className="text-[color:var(--dim)]">YTD in USD</span>
              <span className={`kbd ${tone(ytd)}`}>{pct(ytd)}</span>
            </div>
          </a>
        );
      })}
    </div>
    {(anyFromPrices || anyNoYtd) && (
      <p className="mt-2 text-[0.75rem] leading-snug text-[color:var(--dim)]">
        {anyFromPrices && "* The index has no current daily move, so the figure is the move in the exchange's own share prices. "}
        {anyNoYtd && "n/a: the year-to-date dollar return is not available yet for this exchange."}
      </p>
    )}
    </>
  );
}
