"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { get } from "../../lib/market";
import { asOf, compact, heat, pct, tone } from "../../lib/markets-data";
import { NgxOfficialIndices } from "./NgxOfficialIndices";

type Sector = { sector: string; shares: number; mcap_usd: number | null; chg_1d: number | null; ytd_usd: number | null; share_of_cap: number | null };
type Mover = { symbol: string; name: string; chg_1d: number | null };
type ExchangeView = {
  exchange: string;
  name: string;
  listing_only?: boolean;
  tile: { index: { name: string; level: number; chg_1d: number | null; date: string | null; stale?: boolean } | null } | null;
  freshness: { listed: number; fresh: number; stale: number; latest_quote: string | null; stale_after_days: number };
  sectors: Sector[];
  sector_note: string;
  gainers: Mover[];
  losers: Mover[];
};

/** What sits under the country's stock market summary: the index, how fresh the prices are, a sector view calculated
 * from the exchange's own prices (labelled as ours, not an official index) and the day's movers. Hides itself when
 * the country has no exchange we cover or the request fails. */
export function CountryExchangeDetail({ code }: { code: string }) {
  const [views, setViews] = useState<ExchangeView[] | null>(null);

  useEffect(() => {
    get<{ exchanges: ExchangeView[] }>(`/api/markets/country/${encodeURIComponent(code)}`)
      .then((r) => setViews(r.exchanges))
      .catch(() => setViews([]));
  }, [code]);

  if (!views || views.length === 0) return null;
  return (
    <div className="mt-5 space-y-6 border-t hairline pt-4">
      {views.map((v) => {
        const f = v.freshness;
        const idx = v.tile?.index;
        return (
          <div key={v.exchange}>
            <p className="text-sm font-medium">{v.name}{(v.exchange === "ngx" || v.exchange === "nse") && <Link href={`/markets/week?market=${v.exchange}`} className="ml-3 text-[0.8125rem] font-normal underline underline-offset-2">{v.exchange.toUpperCase()} week in review</Link>}</p>
            {idx && (
              <p className="mt-1 text-sm">
                {idx.name} <b>{idx.level.toLocaleString("en-US", { maximumFractionDigits: 2 })}</b>{" "}
                <span className={tone(idx.chg_1d)}>{idx.chg_1d == null ? "" : pct(idx.chg_1d, 2)}</span>
                <span className="ml-2 text-[0.75rem] text-[color:var(--dim)]">{idx.stale ? "older than today's prices, " : ""}as of {asOf(idx.date)}</span>
              </p>
            )}
            {v.listing_only ? (
              <p className="mt-1 text-[0.75rem] text-[color:var(--muted)]">
                {v.name} publishes its list of {f.listed} listed companies but no daily share prices, so none are shown.
              </p>
            ) : (
            <p className="mt-1 text-[0.75rem] text-[color:var(--muted)]">
              {f.fresh} of {f.listed} listed shares priced in the last {f.stale_after_days} days
              {f.stale > 0 ? `; ${f.stale} not traded since, left out of the figures below` : ""}. Latest quote {asOf(f.latest_quote)}.
            </p>
            )}
            {v.exchange === "ngx" && <NgxOfficialIndices compact />}
            {v.sectors.length > 0 && (
              <div className="mt-3">
                <p className="text-[0.75rem] text-[color:var(--muted)]">{v.exchange === "ngx" ? "Calculated from our prices: sectors" : "Sectors"}, today and this year in dollars</p>
                <div className="mt-1 grid gap-1.5">
                  {v.sectors.map((s) => (
                    <Link key={s.sector} href={`/markets/screener?exchange=${v.exchange}&sector=${encodeURIComponent(s.sector)}`}
                      className="flex items-center justify-between gap-3 rounded-md px-2.5 py-1.5 text-[0.8125rem] hover:underline"
                      style={{ background: heat(s.chg_1d, 0.05) }}>
                      <span className="truncate">{s.sector} <span className="text-[color:var(--muted)]">· {s.shares} share{s.shares === 1 ? "" : "s"}{s.share_of_cap != null ? ` · ${Math.round(s.share_of_cap * 100)}% of value` : ""}</span></span>
                      <span className="shrink-0 tabular-nums">{pct(s.chg_1d, 2)} <span className="text-[color:var(--muted)]">/ {pct(s.ytd_usd, 0)} · {s.mcap_usd ? `$${compact(s.mcap_usd)}` : "no cap"}</span></span>
                    </Link>
                  ))}
                </div>
                <p className="mt-2 text-[0.75rem] leading-relaxed text-[color:var(--dim)]">{v.sector_note}</p>
              </div>
            )}
            {(v.gainers.length > 0 || v.losers.length > 0) && (
              <div className="mt-3 grid grid-cols-2 gap-3 text-[0.8125rem]">
                {([["Up today", v.gainers], ["Down today", v.losers]] as const).map(([label, list]) => (
                  <div key={label}>
                    <p className="text-[0.75rem] text-[color:var(--muted)]">{label}</p>
                    {list.length === 0 ? <p className="text-[color:var(--dim)]">None</p> : list.map((m) => (
                      <p key={m.symbol} className="flex justify-between gap-2"><span className="truncate">{m.name}</span><span className={tone(m.chg_1d)}>{pct(m.chg_1d, 1)}</span></p>
                    ))}
                  </div>
                ))}
              </div>
            )}
          </div>
        );
      })}
    </div>
  );
}
