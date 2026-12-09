"use client";

import { useEffect, useState } from "react";
import { get } from "../../lib/market";

type MacroRow = {
  indicator: string; label: string; unit: string; direction: string; note?: string | null;
  latest: { year: number; value: number } | null; previous: { year: number; value: number } | null;
  change: number | null; trend: string; history: { year: number; value: number }[];
};
type Intelligence = {
  as_of: string;
  macro: { source: string; source_url: string; retrieved: string | null; coverage: { available: number; expected: number; share: number }; latest_observation_year: number | null; rows: MacroRow[]; interpretation: string };
  capital_flows: {
    current_period: { deal_records: number; deals_with_disclosed_amount: number; disclosed_amount_usd: number | null; disclosure_rate: number | null; period_start: string; period_end: string };
    previous_period: { deal_records: number };
    deal_count_change_pct: number | null;
    investor_origin: { deals_with_known_investor_origin: number; deals_with_unknown_origin: number; known_investor_appearances: number; origins: { country: string; name: string; investor_appearances: number; share_of_known_appearances: number | null; domestic: boolean }[]; counting_note: string };
    sector_mix: { sector: string; deal_records: number }[];
    deal_type_mix: { deal_type: string; deal_records: number }[];
    cross_border: { deal_records: number; disclosed_amount_usd: number | null; note: string };
    methodology: string;
  };
  coverage: { macro_indicators_available: number; macro_indicators_expected: number; macro_coverage: number; oldest_latest_observation: number | null; newest_latest_observation: number | null; missing_macro_indicators: string[]; risk_score_partial: boolean; risk_missing_components: string[]; source_limitations: string[] };
  stress_scenarios: { available: boolean; baseline_score?: number; scenarios?: { name: string; assumed_score_change: number; illustrative_score: number }[]; methodology?: string };
};
const compactUsd = (n: number | null) => n == null ? "Not disclosed" : new Intl.NumberFormat("en-US", { style: "currency", currency: "USD", notation: "compact", maximumFractionDigits: 1 }).format(n);
const pct = (n: number | null) => n == null ? "n/a" : `${(n * 100).toFixed(1)}%`;
const directionLabel: Record<string, string> = { improving: "Improving", deteriorating: "Deteriorating", broadly_stable: "Broadly stable", insufficient_history: "Insufficient history" };

export function CountryIntelligence({ code }: { code: string }) {
  const [data, setData] = useState<Intelligence | null>(null);
  const [error, setError] = useState<string | null>(null);
  useEffect(() => {
    let cancelled = false;
    get<Intelligence>(`/api/countries/${encodeURIComponent(code)}/intelligence`)
      .then((result) => { if (!cancelled) setData(result); })
      .catch((err) => { if (!cancelled) setError(err instanceof Error ? err.message : "Country intelligence is temporarily unavailable."); });
    return () => { cancelled = true; };
  }, [code]);

  return (
    <section className="mt-10" aria-labelledby="country-intelligence-heading">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <p className="eyebrow">Country intelligence</p>
          <h2 id="country-intelligence-heading" className="mt-2 text-xl font-medium">Economy, capital flows and data quality</h2>
          <p className="mt-1 max-w-3xl text-sm text-[color:var(--muted)]">A source-aware analytical layer over annual World Bank indicators and Deal Intelligence transaction records.</p>
        </div>
        {data && <span className="text-xs text-[color:var(--dim)]">Calculated {data.as_of}</span>}
      </div>
      {error && <p role="status" className="panel mt-4 p-4 text-sm text-[color:var(--muted)]">{error}</p>}
      {!data && !error && <p className="mt-4 text-sm text-[color:var(--muted)]">Loading country intelligence…</p>}
      {data && (
        <>
          <div className="mt-4 grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
            <div className="panel p-4"><p className="text-xs text-[color:var(--dim)]">Macro indicators available</p><p className="mt-1 text-2xl font-medium">{data.coverage.macro_indicators_available}/{data.coverage.macro_indicators_expected}</p><p className="mt-1 text-xs text-[color:var(--muted)]">Annual observations</p></div>
            <div className="panel p-4"><p className="text-xs text-[color:var(--dim)]">Latest macro observation</p><p className="mt-1 text-2xl font-medium">{data.coverage.newest_latest_observation ?? "n/a"}</p><p className="mt-1 text-xs text-[color:var(--muted)]">Observation year, not retrieval date</p></div>
            <div className="panel p-4"><p className="text-xs text-[color:var(--dim)]">Deals in last 12 months</p><p className="mt-1 text-2xl font-medium">{data.capital_flows.current_period.deal_records.toLocaleString()}</p><p className="mt-1 text-xs text-[color:var(--muted)]">{data.capital_flows.deal_count_change_pct == null ? "No comparable prior period" : `${data.capital_flows.deal_count_change_pct > 0 ? "+" : ""}${data.capital_flows.deal_count_change_pct}% vs prior 12 months`}</p></div>
            <div className="panel p-4"><p className="text-xs text-[color:var(--dim)]">Disclosed deal value</p><p className="mt-1 text-2xl font-medium">{compactUsd(data.capital_flows.current_period.disclosed_amount_usd)}</p><p className="mt-1 text-xs text-[color:var(--muted)]">{data.capital_flows.current_period.deals_with_disclosed_amount} deals with disclosed amounts</p></div>
          </div>

          <div className="mt-4 grid gap-4 xl:grid-cols-[minmax(0,1.5fr)_minmax(18rem,1fr)]">
            <section className="panel p-4 sm:p-5">
              <div className="flex flex-wrap items-baseline justify-between gap-2"><h3 className="font-medium">Macroeconomic trajectory</h3><span className="text-xs text-[color:var(--dim)]">{data.macro.source} · retrieved {data.macro.retrieved ?? "date unavailable"}</span></div>
              <p className="mt-1 text-xs text-[color:var(--muted)]">{data.macro.interpretation}</p>
              <div className="mt-4 overflow-x-auto">
                <table className="w-full min-w-[42rem] text-left text-sm">
                  <thead className="text-xs text-[color:var(--dim)]"><tr><th className="py-2 pr-3 font-normal">Indicator</th><th className="py-2 pr-3 font-normal">Latest</th><th className="py-2 pr-3 font-normal">Previous</th><th className="py-2 pr-3 font-normal">Direction</th></tr></thead>
                  <tbody>{data.macro.rows.map((row) => <tr key={row.indicator} className="border-t hairline align-top">
                    <td className="py-2 pr-3">{row.label}<span className="block text-xs text-[color:var(--dim)]">{row.unit}{row.note ? ` · ${row.note}` : ""}</span></td>
                    <td className="py-2 pr-3 font-mono text-xs">{row.latest ? `${row.latest.value.toLocaleString("en-US", { maximumFractionDigits: 2 })} · ${row.latest.year}` : "No observation"}</td>
                    <td className="py-2 pr-3 font-mono text-xs">{row.previous ? `${row.previous.value.toLocaleString("en-US", { maximumFractionDigits: 2 })} · ${row.previous.year}` : "n/a"}</td>
                    <td className="py-2 pr-3 text-xs">{directionLabel[row.trend] ?? row.trend}</td>
                  </tr>)}</tbody>
                </table>
              </div>
              <p className="mt-3 text-xs text-[color:var(--dim)]">Source: <a className="underline" href="https://api.worldbank.org/v2/country" target="_blank" rel="noreferrer">World Bank API</a>. Latest and previous years can differ by indicator.</p>
            </section>

            <section className="panel p-4 sm:p-5">
              <h3 className="font-medium">Capital-flow pulse</h3>
              <p className="mt-1 text-xs text-[color:var(--muted)]">{data.capital_flows.current_period.period_start} to {data.capital_flows.current_period.period_end}</p>
              <div className="mt-4"><p className="text-xs text-[color:var(--dim)]">Investor-origin coverage</p><p className="mt-1 text-xl font-medium">{data.capital_flows.investor_origin.deals_with_known_investor_origin} / {data.capital_flows.current_period.deal_records}</p><p className="text-xs text-[color:var(--muted)]">Deals with known investor home countries</p></div>
              <div className="mt-4 border-t hairline pt-3"><p className="text-xs font-medium">Leading investor origins</p>{data.capital_flows.investor_origin.origins.length ? <ul className="mt-2 space-y-2">{data.capital_flows.investor_origin.origins.slice(0, 7).map((o) => <li key={o.country} className="flex justify-between gap-2 text-xs"><span>{o.name}{o.domestic ? " · domestic" : ""}</span><span className="font-mono text-[color:var(--muted)]">{o.investor_appearances} appearances</span></li>)}</ul> : <p className="mt-2 text-xs text-[color:var(--muted)]">No investor home-country data currently available.</p>}</div>
              <p className="mt-3 text-xs text-[color:var(--dim)]">{data.capital_flows.investor_origin.counting_note}</p>
            </section>
          </div>

          <div className="mt-4 grid gap-4 lg:grid-cols-2">
            <section className="panel p-4 sm:p-5">
              <h3 className="font-medium">Sector allocation by recorded deals</h3>
              {data.capital_flows.sector_mix.length ? <div className="mt-3 space-y-2">{data.capital_flows.sector_mix.slice(0, 8).map((row) => <div key={row.sector} className="flex justify-between gap-3 border-b hairline pb-2 text-sm"><span>{row.sector.replace(/_/g, " ")}</span><span className="font-mono text-xs text-[color:var(--muted)]">{row.deal_records}</span></div>)}</div> : <p className="mt-2 text-sm text-[color:var(--muted)]">No classified deals in this period.</p>}
              <p className="mt-3 text-xs text-[color:var(--dim)]">Counts are deal records, not disclosed capital allocation. Multi-country deals can appear in more than one market.</p>
            </section>
            <section className="panel p-4 sm:p-5">
              <h3 className="font-medium">Country data coverage</h3>
              <p className="mt-1 text-sm text-[color:var(--muted)]">{Math.round(data.coverage.macro_coverage * 100)}% of the seven macro indicators have a latest observation.</p>
              <p className="mt-2 text-xs text-[color:var(--dim)]">Missing indicators</p>
              {data.coverage.missing_macro_indicators.length ? <ul className="mt-1 list-disc pl-5 text-xs text-[color:var(--muted)]">{data.coverage.missing_macro_indicators.map((item) => <li key={item}>{item}</li>)}</ul> : <p className="mt-1 text-xs">All listed indicators have observations.</p>}
              <p className="mt-3 text-xs text-[color:var(--dim)]">Risk score completeness: {data.coverage.risk_score_partial ? "partial" : "complete or not flagged partial"}{data.coverage.risk_missing_components.length ? ` · missing: ${data.coverage.risk_missing_components.join(", ")}` : ""}</p>
              <ul className="mt-3 list-disc space-y-1 pl-5 text-xs text-[color:var(--muted)]">{data.coverage.source_limitations.map((item) => <li key={item}>{item}</li>)}</ul>
            </section>
          </div>

          <section className="panel mt-4 p-4 sm:p-5">
            <h3 className="font-medium">Risk-score sensitivity</h3>
            <p className="mt-1 text-xs text-[color:var(--muted)]">{data.stress_scenarios.methodology ?? "Sensitivity unavailable."}</p>
            {data.stress_scenarios.available && <div className="mt-3 grid gap-2 sm:grid-cols-3">{data.stress_scenarios.scenarios?.map((scenario) => <div key={scenario.name} className="rounded border hairline p-3"><p className="text-xs text-[color:var(--muted)]">{scenario.name}</p><p className="mt-1 text-xl font-medium">{scenario.illustrative_score}/100</p><p className="text-xs text-[color:var(--dim)]">Assumed change: {scenario.assumed_score_change > 0 ? "+" : ""}{scenario.assumed_score_change}</p></div>)}</div>}
            <p className="mt-3 text-xs text-[color:var(--dim)]">These are mechanical sensitivities, not economic forecasts, probabilities or recommendations.</p>
          </section>
        </>
      )}
    </section>
  );
}
