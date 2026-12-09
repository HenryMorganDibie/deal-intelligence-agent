"use client";

type Metric = {
  indicator: string; label: string; unit: string; note?: string;
  latest: { year: number; value: number } | null;
  previous: { year: number; value: number } | null;
  change: number | null; trend: string; redenominated_in?: number | null;
  history: { year: number; value: number }[];
  more_recent?: { value: number | null; period: string | null; frequency: string | null; source: string | null; unit: string | null; out_of_date?: boolean; estimate_kind?: "estimate" | "projection" } | null;
};
export type CountryIntelligenceData = {
  generated_at: string;
  macro: { source: string; retrieved: string | null; coverage: { available: number; expected: number; share: number };
    latest_observation_year: number | null; rows: Metric[];
    current_source?: string; interpretation: string;
    signals?: { label: string; value: number; unit: string | null; period: string | null; frequency: string | null; source: string | null; out_of_date: boolean; unconfirmed: boolean }[];
    current_retained_since?: string | null };
  capital_flows: {
    current_period: { period_start: string; period_end: string; deal_records: number; deals_with_disclosed_amount: number;
      disclosed_amount_usd: number | null; disclosure_rate: number | null };
    previous_period: { deal_records: number };
    deal_count_change_pct: number | null;
    investor_origin: { deals_with_known_investor_origin: number; deals_with_unknown_origin: number;
      known_deal_origin_country_appearances: number; origins: { country: string; name: string; deal_origin_country_appearances: number;
        share_of_known_appearances: number | null; domestic: boolean }[]; counting_note: string };
    sector_mix: { sector: string; deal_records: number }[];
    deal_type_mix: { deal_type: string; deal_records: number }[];
    cross_border: { deal_records: number; disclosed_amount_usd: number | null; note: string };
    methodology: string;
  };
  opportunities: { period: { since: string; until: string }; country_deal_records: number; africa_deal_records: number;
    sectors: { sector: string; country_deals: number; country_share: number | null; africa_share: number | null;
      relative_specialisation: number | null; disclosed_deals: number }[]; methodology: string };
  political: { period: { since: string; until: string }; monitored_events: number;
    event_types: { type: string; count: number }[]; elections: { label: string; dates: { date: string; label: string; past: boolean }[] }[];
    recent_events: { id?: string; headline?: string; day?: string; signal_type?: string; sources?: { url?: string; title?: string }[] }[];
    interpretation: string };
  coverage: { macro_indicators_available: number; macro_indicators_expected: number; macro_coverage: number;
    missing_macro_indicators: string[]; risk_score_partial: boolean; risk_missing_components: string[];
    dashboard_datasets: Record<string, boolean>; note: string };
  trade: { status: string; reason: string };
  sovereign_debt: { status: string; available: string[]; missing: string[] };
  scenarios: { available: boolean; baseline_score?: number; scenarios?: { name: string; assumed_score_change: number; illustrative_score: number }[];
    reason?: string; methodology?: string };
  imf_outlook: { years: string[]; projected_from: string; source: string; source_url: string;
    rows: { indicator: string; label: string; values: Record<string, number | null> }[] } | null;
  sources: { name: string; url: string }[];
};

const number = (value: number | null | undefined, digits = 1) =>
  value == null ? "n/a" : new Intl.NumberFormat("en-US", { maximumFractionDigits: digits }).format(value);
const usd = (value: number | null | undefined) =>
  value == null ? "Not disclosed" : new Intl.NumberFormat("en-US", { style: "currency", currency: "USD",
    notation: "compact", maximumFractionDigits: 1 }).format(value);
const pct = (value: number | null | undefined) => value == null ? "n/a" : `${(value * 100).toFixed(1)}%`;
const titleCase = (value: string) => value.replaceAll("_", " ").replace(/\b\w/g, (c) => c.toUpperCase());

function Panel({ title, note, children }: { title: string; note?: string; children: React.ReactNode }) {
  return <section className="panel p-4 sm:p-5">
    <h3 className="font-medium">{title}</h3>
    {note && <p className="mt-1 text-xs leading-relaxed text-[color:var(--muted)]">{note}</p>}
    <div className="mt-3">{children}</div>
  </section>;
}

export function CountryIntelligencePanel({ data }: { data: CountryIntelligenceData }) {
  const current = data.capital_flows.current_period;
  const scenario = data.scenarios;

  return <section className="mt-12 space-y-4" aria-label="Expanded country intelligence">
    <div>
      <h2 className="eyebrow">Expanded country intelligence</h2>
      <p className="mt-2 text-sm text-[color:var(--muted)]">Annual macro trends, how deal flow changed on the previous 12 months, and what is not yet covered. Investors, sectors, events, elections and data coverage are in the sections of this page above and below. Generated {data.generated_at}.</p>
    </div>

    <Panel title="Macroeconomic conditions" note={`${data.macro.source}. Dataset retrieved ${data.macro.retrieved ?? "date unavailable"}; latest observation year across indicators: ${data.macro.latest_observation_year ?? "unavailable"}. Each metric has its own observation year.`}>
      <div className="mb-3 flex items-center justify-between text-xs">
        <span className="text-[color:var(--muted)]">Indicators available</span>
        <strong>{data.macro.coverage.available} / {data.macro.coverage.expected} · {pct(data.macro.coverage.share)}</strong>
      </div>
      <div className="overflow-x-auto">
        <table className="w-full min-w-[38rem] text-left text-sm">
          <thead className="text-xs text-[color:var(--muted)]"><tr>
            <th className="py-2 font-normal">Indicator</th><th className="py-2 font-normal">Latest</th>
            <th className="py-2 font-normal">Previous</th><th className="py-2 font-normal">Change</th>
            <th className="py-2 font-normal">Direction</th><th className="py-2 font-normal">More recent</th>
          </tr></thead>
          <tbody>{data.macro.rows.map((row) => <tr key={row.indicator} className="border-t hairline">
            <td className="py-2 pr-3">{row.label}<span className="block text-xs text-[color:var(--dim)]">{row.unit}{row.redenominated_in ? ` · currency redenominated in ${row.redenominated_in}; earlier FX values excluded` : ""}</span></td>
            <td className="py-2 kbd">{row.latest ? `${number(row.latest.value)} · ${row.latest.year}` : "n/a"}</td>
            <td className="py-2 kbd">{row.previous ? `${number(row.previous.value)} · ${row.previous.year}` : "n/a"}</td>
            <td className="py-2 kbd">{number(row.change)}</td>
            <td className="py-2 text-xs">{titleCase(row.trend)}</td>
            <td className="py-2 kbd">{row.more_recent?.value != null ? <>{number(row.more_recent.value)} · {row.more_recent.period}<span className="block text-xs text-[color:var(--dim)]">{row.more_recent.source ?? data.macro.current_source}{row.more_recent.estimate_kind ? ` · ${row.more_recent.estimate_kind}` : ""}{row.more_recent.out_of_date ? " · older than its usual update cycle" : ""}</span></> : <span className="text-[color:var(--dim)]">None</span>}</td>
          </tr>)}
          {(data.macro.signals ?? []).map((sig) => <tr key={`${sig.label}-${sig.period}`} className="border-t hairline">
            <td className="py-2 pr-3">{sig.label}<span className="block text-xs text-[color:var(--dim)]">{sig.unit ?? ""}{sig.frequency ? ` · ${sig.frequency}` : ""}</span></td>
            <td className="py-2 text-xs text-[color:var(--dim)]" colSpan={4}>No annual series</td>
            <td className="py-2 kbd">{number(sig.value)} · {sig.period ?? "date unavailable"}<span className="block text-xs text-[color:var(--dim)]">{sig.source ?? "Africa API"}{sig.unconfirmed ? " · unconfirmed" : ""}{sig.out_of_date ? " · older than its usual update cycle" : ""}</span></td>
          </tr>)}</tbody>
        </table>
      </div>
      <p className="mt-3 text-xs text-[color:var(--dim)]">{data.macro.interpretation} The daily exchange rate is under Currency below.{data.macro.current_retained_since ? ` The latest Africa API refresh for this country failed, so its figures are kept from ${data.macro.current_retained_since}.` : ""}</p>
    </Panel>

    <Panel title="Capital flows" note={`Current 365-day window: ${current.period_start} to ${current.period_end}. Disclosed amounts only.`}>
        <div className="grid grid-cols-2 gap-3">
          <div><p className="text-xs text-[color:var(--muted)]">Recorded deals</p><p className="text-xl font-semibold">{number(current.deal_records, 0)}</p>
            <p className="text-xs text-[color:var(--dim)]">{data.capital_flows.deal_count_change_pct == null ? "No comparable prior period" : `${number(data.capital_flows.deal_count_change_pct)}% vs previous 12 months`}</p></div>
          <div><p className="text-xs text-[color:var(--muted)]">Disclosed deal value</p><p className="text-xl font-semibold">{usd(current.disclosed_amount_usd)}</p>
            <p className="text-xs text-[color:var(--dim)]">{number(current.deals_with_disclosed_amount, 0)} deals with disclosed amounts</p></div>
          <div><p className="text-xs text-[color:var(--muted)]">Cross-border records</p><p className="text-xl font-semibold">{number(data.capital_flows.cross_border.deal_records, 0)}</p></div>
        </div>
        <p className="mt-3 text-xs text-[color:var(--dim)]">{data.capital_flows.methodology}</p>
    </Panel>

    <div className="grid gap-4 lg:grid-cols-2">
      <Panel title="Sovereign debt and trade" note="Only source-backed data is shown.">
        <p className="text-sm font-medium">Sovereign debt: {titleCase(data.sovereign_debt.status)}</p>
        <ul className="mt-2 list-disc space-y-1 pl-5 text-xs text-[color:var(--muted)]">
          {data.sovereign_debt.available.map((item) => <li key={item}>{item}</li>)}
          {data.sovereign_debt.missing.map((item) => <li key={item}>Not yet covered: {item}</li>)}
        </ul>
        <p className="mt-3 text-sm font-medium">Trade intelligence: Not yet available</p>
        <p className="mt-1 text-xs text-[color:var(--muted)]">{data.trade.reason}</p>
      </Panel>

      <Panel title="Scenario sensitivity" note={scenario.methodology ?? scenario.reason}>
        {scenario.available ? <>
          <p className="text-xs text-[color:var(--muted)]">Baseline structural risk: {number(scenario.baseline_score)}/100</p>
          <div className="mt-2 space-y-2">{(scenario.scenarios ?? []).map((item) => <div key={item.name} className="flex justify-between gap-3 text-sm">
            <span>{item.name} ({item.assumed_score_change > 0 ? "+" : ""}{item.assumed_score_change})</span>
            <strong className="kbd">{number(item.illustrative_score)}/100</strong>
          </div>)}</div>
        </> : <p className="text-sm text-[color:var(--muted)]">{scenario.reason}</p>}
        <p className="mt-3 text-xs text-[color:var(--dim)]">Illustrative arithmetic only: assumed point changes are not calibrated economic scenarios, forecasts or probabilities.</p>
      </Panel>
    </div>

    <div className="flex flex-wrap gap-3 text-xs text-[color:var(--muted)]">
      {data.sources.map((source) => <a key={source.name} href={source.url} target="_blank" rel="noreferrer noopener" className="underline underline-offset-2">{source.name}</a>)}
    </div>
  </section>;
}
