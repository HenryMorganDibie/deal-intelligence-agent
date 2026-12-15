"use client";

import { useEffect, useState } from "react";
import { get } from "../../lib/market";
import { asOf, heat, pct, tone } from "../../lib/markets-data";

type Ix = { symbol: string; name: string; level: number | null; day_pct: number | null; week_pct: number | null; market_cap_ngn?: number | null };
type Table = {
  available: boolean;
  note: string;
  as_of?: string;
  stale?: boolean;
  source?: string;
  asi?: Ix;
  sectors?: Ix[];
  others?: Ix[];
};

const frac = (v: number | null) => (v == null ? null : v / 100);
const level = (n: number | null) => (n == null ? "" : n.toLocaleString("en-US", { maximumFractionDigits: 2 }));

function Row({ r }: { r: Ix }) {
  return (
    <tr className="border-t hairline" style={{ background: heat(frac(r.day_pct), 0.03) }}>
      <td className="py-1.5 pl-2.5 pr-3">{r.name}</td>
      <td className="py-1.5 pr-3 text-right tabular-nums">{level(r.level)}</td>
      <td className={`py-1.5 pr-3 text-right tabular-nums ${tone(r.day_pct)}`}>{r.day_pct == null ? "" : pct(frac(r.day_pct), 2)}</td>
      <td className={`py-1.5 pr-2.5 text-right tabular-nums ${tone(r.week_pct)}`}>{r.week_pct == null ? "" : pct(frac(r.week_pct), 2)}</td>
    </tr>
  );
}

/** The exchange's own index closes: the All Share Index, the five official sector indices and the other NGX
 * indices, from the Daily Official List. Hides itself if the list cannot be read, so no gap shows as a number. */
export function NgxOfficialIndices({ compact = false }: { compact?: boolean }) {
  const [t, setT] = useState<Table | null>(null);

  useEffect(() => {
    get<Table>("/api/markets/ngx/indices").then(setT).catch(() => setT({ available: false, note: "" }));
  }, []);

  if (!t) return null;
  if (!t.available) {
    return t.note ? <p className="mt-2 text-[0.75rem] text-[color:var(--dim)]">{t.note}</p> : null;
  }
  const head = (
    <thead>
      <tr className="text-left text-[0.6875rem] uppercase tracking-wide text-[color:var(--dim)]">
        <th className="py-1 pl-2.5 pr-3 font-normal">Index</th>
        <th className="py-1 pr-3 text-right font-normal">Close</th>
        <th className="py-1 pr-3 text-right font-normal">Day</th>
        <th className="py-1 pr-2.5 text-right font-normal">5 days</th>
      </tr>
    </thead>
  );
  return (
    <section className={compact ? "mt-3" : "mt-10"}>
      <h2 className={compact ? "text-sm font-medium" : "eyebrow"}>Official NGX sector indices</h2>
      <p className="mt-1 text-[0.75rem] text-[color:var(--muted)]">
        Published by the exchange, as of {asOf(t.as_of ?? null)}{t.stale ? " (older than the latest trading days, treat with care)" : ""}. Source: {t.source}.
      </p>
      <div className="mt-2 overflow-x-auto">
        <table className="w-full text-[0.8125rem]">
          {head}
          <tbody>
            {t.asi && <Row r={t.asi} />}
            {(t.sectors ?? []).map((r) => <Row key={r.symbol} r={r} />)}
          </tbody>
        </table>
      </div>
      {(t.others?.length ?? 0) > 0 && (
        <details className="mt-2">
          <summary className="cursor-pointer text-[0.8125rem] underline underline-offset-2">Other NGX indices ({t.others!.length})</summary>
          <div className="mt-2 overflow-x-auto">
            <table className="w-full text-[0.8125rem]">
              {head}
              <tbody>{t.others!.map((r) => <Row key={r.symbol} r={r} />)}</tbody>
            </table>
          </div>
        </details>
      )}
    </section>
  );
}
