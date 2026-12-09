"use client";

type Metric = {
  indicator: string; label: string; unit: string; note?: string;
  latest: { year: number; value: number } | null;
  previous: { year: number; value: number } | null;
  change: number | null; trend: string; redenominated_in?: number | null;
  history: { year: number; value: number }[];
  more_recent?: { value: number | null; period: string | null; frequency: string | null; source: string | null; unit: string | null } | null;
};
export type CountryIntelligenceData = {
  generated_at: string;
  macro: { source: string; retrieved: string | null; coverage: { available: number; expected: number; share: number };
    latest_observation_year: number | null; rows: Metric[];
    current?: { metric_key: string; label: string | null; value: number | null; unit: string | null; period: string | null; frequency: string | null; source: string | null }[];
    current_source?: string; interpretation: string };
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
  const origins = data.capital_flows.investor_origin;
  const scenario = data.scenarios;

  return <section className="mt-12 space-y-4" aria-label="Expanded country intelligence">
    <div>
      <h2 className="eyebrow">Expanded country intelligence</h2>
      <p className="mt-2 text-sm text-[color:var(--muted)]">Annual macro trends, investor origins, sector specialisation, political monitoring and dataset coverage. Generated {data.generated_at}.</p>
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
            <td className="py-2 kbd">{row.more_recent?.value != null ? <>{number(row.more_recent.value)} · {row.more_recent.period}<span className="block text-xs text-[color:var(--dim)]">{row.more_recent.source ?? data.macro.current_source}</span></> : <span className="text-[color:var(--dim)]">None</span>}</td>
          </tr>)}</tbody>
        </table>
      </div>
      {data.macro.current?.length ? (
        <div className="mt-4">
          <p className="text-xs text-[color:var(--muted)]">Current signals, not in the annual series ({data.macro.current_source})</p>
          <ul className="mt-2 grid gap-2 text-sm sm:grid-cols-2">
            {data.macro.current.map((o) => <li key={o.metric_key} className="rounded-lg border hairline px-3 py-2">
              {o.label}: <strong>{number(o.value)}</strong> <span className="text-xs text-[color:var(--dim)]">{o.unit ?? ""} · {o.period} · {o.source ?? "source n/a"}</span>
            </li>)}
          </ul>
        </div>
      ) : null}
      <p className="mt-3 text-xs text-[color:var(--dim)]">{data.macro.interpretation}</p>
    </Panel>

    <div className="grid gap-4 lg:grid-cols-2">
      <Panel title="Capital flows" note={`Current 365-day window: ${current.period_start} to ${current.period_end}. Disclosed amounts only.`}>
        <div className="grid grid-cols-2 gap-3">
          <div><p className="text-xs text-[color:var(--muted)]">Recorded deals</p><p className="text-xl font-semibold">{number(current.deal_records, 0)}</p>
            <p className="text-xs text-[color:var(--dim)]">{data.capital_flows.deal_count_change_pct == null ? "No comparable prior period" : `${number(data.capital_flows.deal_count_change_pct)}% vs previous 12 months`}</p></div>
          <div><p className="text-xs text-[color:var(--muted)]">Disclosed deal value</p><p className="text-xl font-semibold">{usd(current.disclosed_amount_usd)}</p>
            <p className="text-xs text-[color:var(--dim)]">{number(current.deals_with_disclosed_amount, 0)} deals with disclosed amounts</p></div>
          <div><p className="text-xs text-[color:var(--muted)]">Disclosure rate</p><p className="text-xl font-semibold">{pct(current.disclosure_rate)}</p></div>
          <div><p className="text-xs text-[color:var(--muted)]">Cross-border records</p><p className="text-xl font-semibold">{number(data.capital_flows.cross_border.deal_records, 0)}</p></div>
        </div>
        <p className="mt-3 text-xs text-[color:var(--dim)]">{data.capital_flows.methodology}</p>
      </Panel>

      <Panel title="Deal-origin countries" note="Counts one appearance per home country per deal record, not individual investors or capital invested.">
        {origins.origins.length ? <div className="space-y-2">
          {origins.origins.slice(0, 8).map((origin) => <div key={origin.country} className="flex items-center justify-between gap-3 text-sm">
            <span>{origin.name}{origin.domestic ? " · Domestic" : ""}</span>
            <span className="kbd text-[color:var(--muted)]">{number(origin.deal_origin_country_appearances, 0)}</span>
          </div>)}
        </div> : <p className="text-sm text-[color:var(--muted)]">Investor home-country data is not available for the current period.</p>}
        <p className="mt-3 text-xs text-[color:var(--dim)]">{number(origins.deals_with_known_investor_origin, 0)} deals with known origin; {number(origins.deals_with_unknown_origin, 0)} with unknown origin.</p>
        <p className="mt-2 text-xs text-[color:var(--dim)]">{origins.counting_note}</p>
      </Panel>
    </div>

    <Panel title="Sector opportunity signals" note={`Recorded deal mix, ${data.opportunities.period.since} to ${data.opportunities.period.until}. Relative specialisation compares sector shares with Africa-wide shares.`}>
      {data.opportunities.sectors.length ? <div className="overflow-x-auto">
        <table className="w-full min-w-[34rem] text-left text-sm">
          <thead className="text-xs text-[color:var(--muted)]"><tr><th className="py-2 font-normal">Sector</th><th className="py-2 font-normal">Deals</th><th className="py-2 font-normal">Country share</th><th className="py-2 font-normal">Africa share</th><th className="py-2 font-normal">Relative specialisation</th></tr></thead>
          <tbody>{data.opportunities.sectors.map((sector) => <tr key={sector.sector} className="border-t hairline">
            <td className="py-2">{titleCase(sector.sector)}</td><td className="py-2 kbd">{number(sector.country_deals, 0)}</td>
            <td className="py-2 kbd">{pct(sector.country_share)}</td><td className="py-2 kbd">{pct(sector.africa_share)}</td>
            <td className="py-2 kbd">{sector.relative_specialisation == null ? "n/a" : `${number(sector.relative_specialisation)}x`}</td>
          </tr>)}</tbody>
        </table>
      </div> : <p className="text-sm text-[color:var(--muted)]">No sector-classified deal records in this period.</p>}
      <p className="mt-3 text-xs text-[color:var(--dim)]">{data.opportunities.methodology}</p>
    </Panel>

    <div className="grid gap-4 lg:grid-cols-2">
      <Panel title="Political and regulatory monitoring" note={data.political.interpretation}>
        <p className="text-sm"><strong>{number(data.political.monitored_events, 0)}</strong> monitored events in the last 180 days.</p>
        {data.political.event_types.length > 0 && <ul className="mt-2 space-y-1 text-sm">{data.political.event_types.slice(0, 6).map((item) =>
          <li key={item.type} className="flex justify-between gap-3"><span>{titleCase(item.type)}</span><span className="kbd">{item.count}</span></li>)}</ul>}
        {data.political.recent_events.length > 0 && <div className="mt-3 border-t hairline pt-3">
          <p className="text-xs font-medium">Recent monitored events</p>
          <ul className="mt-2 space-y-3">
            {data.political.recent_events.map((event, index) => <li key={event.id ?? `${event.day ?? "event"}-${index}`} className="text-sm">
              <p className="font-medium">{event.headline ?? "Monitored event"}</p>
              <p className="mt-0.5 text-xs text-[color:var(--muted)]">{event.day ?? "Date unavailable"}{event.signal_type ? ` · ${titleCase(event.signal_type)}` : ""}</p>
              {event.sources?.filter((source) => source.url && /^https?:\/\//i.test(source.url)).map((source, sourceIndex) =>
                <a key={`${source.url}-${sourceIndex}`} href={source.url} target="_blank" rel="noreferrer noopener"
                  className="mt-1 inline-block text-xs underline underline-offset-2">{source.title ?? "Open source"}</a>)}
            </li>)}
          </ul>
        </div>}
        {data.political.elections.length > 0 && <div className="mt-3 border-t hairline pt-3">
          <p className="text-xs font-medium">Monitored elections</p>
          {data.political.elections.map((election) => <div key={election.label} className="mt-2 text-sm">
            <p>{election.label}</p>{election.dates.map((item) => <p key={item.date} className="text-xs text-[color:var(--muted)]">{item.date} · {item.label}</p>)}
          </div>)}
        </div>}
      </Panel>

      <Panel title="Data coverage and limitations" note={data.coverage.note}>
        <p className="text-sm font-medium">Annual macro indicators: {data.coverage.macro_indicators_available} / {data.coverage.macro_indicators_expected}</p>
        {data.coverage.missing_macro_indicators.length > 0 && <p className="mt-1 text-xs text-[color:var(--muted)]">Missing: {data.coverage.missing_macro_indicators.join(", ")}</p>}
        <div className="mt-3 space-y-1.5 text-sm">
          {Object.entries(data.coverage.dashboard_datasets).map(([key, available]) => <div key={key} className="flex justify-between gap-3">
            <span>{titleCase(key)}</span><span className="text-xs text-[color:var(--muted)]">{available ? "Available" : "Not covered"}</span>
          </div>)}
        </div>
        <p className="mt-3 text-xs text-[color:var(--dim)]">Structural risk score {data.coverage.risk_score_partial ? "is partial" : "coverage is complete or unavailable"}; missing components: {data.coverage.risk_missing_components.length ? data.coverage.risk_missing_components.join(", ") : "none reported"}.</p>
      </Panel>
    </div>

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
