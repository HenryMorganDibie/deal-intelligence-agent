"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { MarketsTitle } from "./MarketsNav";
import { NgxOfficialIndices } from "./NgxOfficialIndices";
import { Container } from "../primitives";
import { ErrorNote, Loading } from "./ui";
import { ApiError } from "../../lib/api";
import { get } from "../../lib/market";
import { WEEK_MARKET_LIST, type WeekMarket } from "../../lib/weekMarkets";
import { asOf, compact, heat, pct, tone } from "../../lib/markets-data";

type Mover = { symbol: string; name: string; sector: string | null; weekly: number; close: number; mcap_usd: number | null; contribution?: number };
type Source = { url: string | null; publisher: string | null; title: string | null; date: string | null };
type LinkedDeal = {
  id: string; announced: string; deal_type: string | null; headline: string; amount_usd: string | null; sources: Source[];
  listed: { role: string; symbol: string; name: string; weekly: number | null }[];
};
type Week = {
  available: boolean; market?: string; reason?: string; from?: string; to?: string; days?: number; text?: string; note: string; generated_at?: string;
  asi?: { source?: string | null; estimated?: boolean; level: number | null; weekly: number | null; previous_week: number | null; best_day: [string, number] | null; worst_day: [string, number] | null } | null;
  breadth?: { up: number; down: number; flat: number };
  coverage?: { measured: number; listed: number };
  gainers?: Mover[]; losers?: Mover[]; pushed_index_up?: Mover[]; pulled_index_down?: Mover[];
  sectors?: { sector: string; shares: number; weekly: number; share_of_cap: number | null }[];
  flagged?: { symbol: string; name: string; weekly: number; close: number }[];
  deals?: { listed: LinkedDeal[]; this_week: number; linked_count: number; linked_elsewhere?: number };
};

export type { WeekMarket };
export const WEEK_MARKETS = WEEK_MARKET_LIST;
const CONFIG: Record<WeekMarket, { label: string; exchangeName: string; adjective: string; index: string; official: boolean; calendar: boolean }> = {
  ngx: { label: "NGX", exchangeName: "the Nigerian Exchange", adjective: "Nigerian", index: "All-Share Index", official: true, calendar: false },
  nse: { label: "NSE", exchangeName: "the Nairobi Securities Exchange", adjective: "Kenyan", index: "NSE All Share Index", official: false, calendar: true },
  jse: { label: "JSE", exchangeName: "the Johannesburg Stock Exchange", adjective: "South African", index: "JSE All Share Index", official: false, calendar: true },
  egx: { label: "EGX", exchangeName: "the Egyptian Exchange", adjective: "Egyptian", index: "EGX 30", official: false, calendar: true },
  bvc: { label: "BVC", exchangeName: "the Casablanca Stock Exchange", adjective: "Moroccan", index: "MASI", official: false, calendar: true },
  brvm: { label: "BRVM", exchangeName: "the BRVM regional exchange", adjective: "Ivorian", index: "BRVM Composite", official: false, calendar: true },
  bvmt: { label: "BVMT", exchangeName: "the Bourse de Tunis", adjective: "Tunisian", index: "TUNINDEX", official: false, calendar: true },
  sem: { label: "SEM", exchangeName: "the Stock Exchange of Mauritius", adjective: "Mauritian", index: "SEM ASI", official: false, calendar: true },
  gse: { label: "GSE", exchangeName: "the Ghana Stock Exchange", adjective: "Ghanaian", index: "GSE Composite Index", official: false, calendar: true },
};

const dealType = (t: string | null) => (t ? t.replace(/_/g, " ") : "deal");

function MoverList({ title, rows, value, exchange }: { title: string; rows: Mover[]; value: (m: Mover) => string; exchange: string }) {
  return (
    <section className="panel p-4">
      <h2 className="text-sm font-medium">{title}</h2>
      {rows.length === 0 ? <p className="mt-2 text-sm text-[color:var(--dim)]">None this week.</p> : (
        <ul className="mt-2 space-y-1.5">
          {rows.map((m) => (
            <li key={m.symbol} className="flex items-baseline justify-between gap-3 text-[0.8125rem]">
              <Link className="truncate hover:underline" href={`/companies?name=${encodeURIComponent(m.name)}&exchange=${exchange}&symbol=${encodeURIComponent(m.symbol)}`}>{m.name}</Link>
              <span className={`shrink-0 tabular-nums ${tone(m.contribution ?? m.weekly)}`}>{value(m)}</span>
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}

export function MarketWeek({ market }: { market: WeekMarket }) {
  const cfg = CONFIG[market];
  const [w, setW] = useState<Week | null>(null);
  const [error, setError] = useState("");
  const [copied, setCopied] = useState(false);

  useEffect(() => {
    get<Week>(`/api/markets/${market}/week`).then(setW).catch((e) => setError(e instanceof ApiError ? e.message : "The weekly review could not be loaded."));
  }, [market]);

  async function copy() {
    if (!w?.text) return;
    try {
      await navigator.clipboard.writeText(w.text);
      setCopied(true);
      setTimeout(() => setCopied(false), 2500);
    } catch {
      setError("Copying was blocked by the browser. Select the recap below and copy it.");
    }
  }

  // The heading is always on the page, so it is there while the numbers load or when they cannot.
  if (error && !w) return <Container className="py-10"><MarketsTitle title={`${cfg.label} week in review`} /><ErrorNote message={error} /></Container>;
  if (!w) return <Container className="py-10"><MarketsTitle title={`${cfg.label} week in review`} /><Loading /></Container>;
  if (!w.available) return <Container className="py-10"><MarketsTitle title={`${cfg.label} week in review`}>{w.reason}</MarketsTitle></Container>;

  const a = w.asi;
  const deals = w.deals?.listed ?? [];
  return (
    <Container className="max-w-5xl py-10 lg:py-14">
      <MarketsTitle title={`${cfg.label} week in review`}
        actions={w.text ? <button type="button" onClick={copy} className="btn btn-ghost text-sm">{copied ? "Copied" : "Copy the recap"}</button> : undefined}>
        {cfg.calendar ? `${market === "nse" ? "Closing" : "Last traded"} prices we hold for ${cfg.exchangeName}, ${asOf(w.from)} to ${asOf(w.to)} (${w.days} closing days). ` : `The last ${w.days} trading days on ${cfg.exchangeName}, ${asOf(w.from)} to ${asOf(w.to)}. `}The routine numbers are done, so you can spend the time on what the deals mean.
      </MarketsTitle>
      {error && <ErrorNote message={error} />}

      <div className="grid gap-3 sm:grid-cols-4">
        <div className="panel p-4"><p className="text-[0.75rem] text-[color:var(--muted)]">{cfg.index}</p>
          <p className="text-xl font-semibold">{a?.level != null ? a.level.toLocaleString("en-US", { maximumFractionDigits: 2 }) : "n/a"}</p>
          <p className={`text-sm ${tone(a?.weekly)}`}>{pct(a?.weekly, 2)} this week</p>
          {a?.estimated && <p className="mt-1 text-[0.6875rem] text-[color:var(--dim)]">Estimated from constituent prices, not the exchange&apos;s own figure.</p>}</div>
        <div className="panel p-4"><p className="text-[0.75rem] text-[color:var(--muted)]">Previous week</p>
          <p className={`text-xl font-semibold ${tone(a?.previous_week)}`}>{pct(a?.previous_week, 2)}</p></div>
        <div className="panel p-4"><p className="text-[0.75rem] text-[color:var(--muted)]">Best and worst day</p>
          <p className="text-sm">{a?.best_day ? <span className={tone(a.best_day[1])}>{asOf(a.best_day[0])} {pct(a.best_day[1], 2)}</span> : market === "nse" ? "Not named yet: needs the index's official close for every day of the week" : cfg.calendar ? "Not named: needs an index level for every trading day of the week" : "n/a"}</p>
          <p className="text-sm">{a?.worst_day ? <span className={tone(a.worst_day[1])}>{asOf(a.worst_day[0])} {pct(a.worst_day[1], 2)}</span> : ""}</p></div>
        <div className="panel p-4"><p className="text-[0.75rem] text-[color:var(--muted)]">Breadth</p>
          <p className="text-sm"><span className="text-verified">{w.breadth?.up} up</span> · <span className="text-risk">{w.breadth?.down} down</span> · {w.breadth?.flat} flat</p>
          {w.coverage && w.coverage.measured < w.coverage.listed && <p className="mt-1 text-[0.6875rem] text-[color:var(--dim)]">{w.coverage.measured} of {w.coverage.listed} listed companies measured; the rest had no price on both dates.</p>}</div>
      </div>

      <h2 className="eyebrow mt-10">Deals that touched listed companies</h2>
      <p className="mt-1 text-sm text-[color:var(--muted)]">
        {w.deals?.linked_count ?? 0} of {w.deals?.this_week ?? 0} {cfg.adjective} deals recorded this week name a {cfg.label} listed company.{(w.deals?.linked_elsewhere ?? 0) > 0 ? ` ${w.deals?.linked_elsewhere} more, recorded in another country or with no country, also name one.` : ""} A deal is linked only when the company&apos;s name matches exactly, or is a known abbreviation or former name.
      </p>
      {deals.length === 0 ? <p className="mt-3 text-sm text-[color:var(--dim)]">No deal this week matched a listed company.</p> : (
        <div className="mt-3 space-y-3">
          {deals.map((d) => (
            <article key={d.id} className="panel p-4">
              <p className="text-[0.75rem] text-[color:var(--muted)]">{asOf(d.announced)} · {dealType(d.deal_type)}{d.amount_usd ? ` · about $${compact(Number(d.amount_usd))}` : ""}</p>
              <h3 className="mt-1 font-medium">{d.headline}</h3>
              <p className="mt-2 text-[0.8125rem]">
                {d.listed.map((h) => (
                  <span key={h.symbol} className="mr-4">{h.name} ({h.role}) <span className={tone(h.weekly)}>{pct(h.weekly, 1)} on the week</span></span>
                ))}
              </p>
              <p className="mt-2 text-[0.75rem] text-[color:var(--dim)]">
                {d.sources.length === 0 ? "Source link not stored." : d.sources.map((s, i) => (
                  <span key={i}>{i > 0 ? " · " : "Source: "}{s.url ? <a className="underline underline-offset-2" href={s.url} target="_blank" rel="noreferrer noopener">{s.publisher ?? "link"}</a> : s.publisher}</span>
                ))}
              </p>
            </article>
          ))}
        </div>
      )}

      <div className="mt-10 grid gap-4 md:grid-cols-2">
        <MoverList exchange={market} title="Top gainers" rows={w.gainers ?? []} value={(m) => pct(m.weekly, 1)} />
        <MoverList exchange={market} title="Top losers" rows={w.losers ?? []} value={(m) => pct(m.weekly, 1)} />
        <MoverList exchange={market} title="Added most to the market's move" rows={w.pushed_index_up ?? []} value={(m) => pct(m.contribution, 2)} />
        <MoverList exchange={market} title="Took most from it" rows={w.pulled_index_down ?? []} value={(m) => pct(m.contribution, 2)} />
      </div>

      {cfg.official && <NgxOfficialIndices />}

      {(w.sectors?.length ?? 0) > 0 && (
        <section className="mt-10">
          <h2 className="eyebrow">Sectors this week, calculated from our {cfg.label} prices</h2>
          <div className="mt-2 grid gap-1.5">
            {w.sectors!.map((s) => (
              <Link key={s.sector} href={`/markets/screener?exchange=${market}&sector=${encodeURIComponent(s.sector)}`}
                className="flex items-center justify-between gap-3 rounded-md px-2.5 py-1.5 text-[0.8125rem] hover:underline" style={{ background: heat(s.weekly, 0.1) }}>
                <span>{s.sector} <span className="text-[color:var(--muted)]">· {s.shares} {s.shares === 1 ? "share" : "shares"}{s.share_of_cap != null ? ` · ${Math.round(s.share_of_cap * 100)}% of value` : ""}</span></span>
                <span className="tabular-nums">{pct(s.weekly, 2)}</span>
              </Link>
            ))}
          </div>
        </section>
      )}

      {(w.flagged?.length ?? 0) > 0 && (
        <section className="panel mt-10 p-4">
          <h2 className="text-sm font-medium">Check before quoting</h2>
          <p className="mt-1 text-[0.8125rem] text-[color:var(--muted)]">
            These moved more than the daily price limit allows over the week, which usually means a share reconstruction, a bonus issue or a bad print, not trading. They are left out of the lists above.
          </p>
          <ul className="mt-2 text-[0.8125rem]">{w.flagged!.map((f) => <li key={f.symbol}>{f.name}: {pct(f.weekly, 0)}</li>)}</ul>
        </section>
      )}

      {w.text && (
        <section className="mt-10">
          <h2 className="eyebrow">Recap you can paste</h2>
          <textarea readOnly value={w.text} rows={Math.min(18, w.text.split("\n").length + 1)} className="field mt-2 w-full font-mono text-[0.75rem]" onFocus={(e) => e.currentTarget.select()} />
        </section>
      )}
      <p className="mt-8 text-[0.75rem] leading-relaxed text-[color:var(--dim)]">{w.note}</p>
    </Container>
  );
}
