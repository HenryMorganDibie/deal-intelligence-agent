"use client";

type Metric = {
  indicator: string; label: string; unit: string; note?: string;
  latest: { year: number; value: number } | null;
  previous: { year: number; value: number } | null;
  change: number | null; trend: string; redenominated_in?: number | null;
  history: { year: number; value: number }[];
  more_recent?: { value: number | null; period: string | null; frequency: string | null; source: string | null; unit: string | null; out_of_date?: boolean; estimate_kind?: "estimate" | "projection" } | null;
};
type Split = { [key: string]: number | null };
type SovereignDebt = {
  status: string;
  annual: { code: string; label: string; unit: string; latest: { period: string; value: number }; history: { period: string; value: number }[]; source: string }[];
  imf_gross_debt: { label: string; unit: string; values: Record<string, number | null>; projected_from: string | null; source: string } | null;
  quarterly: { period: string; unit: string; basis: string; total: number | null; by_creditor: Split; by_currency: Split;
    by_instrument: Split; by_maturity: Split; history: { period: string; total: number | null; domestic: number | null; external: number | null }[];
    note: string; source: string } | null;
  quarterly_reason: string | null;
  not_covered: { item: string; reason: string }[];
  retrieved?: string | null;
};
type Partner = { name: string; iso3: string; value: number; share: number | null };
type Product = { code: string; name: string; value: number; share: number | null };
type TradeProfile = {
  status: string; reason?: string; latest_year?: number;
  series?: { year: number; exports?: number; imports?: number }[]; balance_usd?: number | null;
  partners?: { exports: Partner[]; imports: Partner[] }; products?: { exports: Product[]; imports: Product[] };
  basis?: string; note?: string; retrieved?: string;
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
  trade: TradeProfile;
  sovereign_debt: SovereignDebt;
  scenarios: { available: boolean; baseline_score?: number; baseline_tier?: string; from_year?: number;
    scenarios?: { key: string; name: string; evidence: string; now: number | null; after: number | null; unit: string | null;
      score: number; score_change: number; tier: string }[];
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

const QUARTER_LABEL = (p: string) => p.replace(/^(\d{4})Q(\d)$/, "Q$2 $1");
const debtValue = (unit: string, v: number) => unit.startsWith("%") ? `${number(v)}% of GDP` : usd(v);

/** One bar split into published parts, each as a share of the published total. The parts are not forced to add up. */
function SplitBar({ title, total, parts }: { title: string; total: number | null; parts: { label: string; value: number | null; tone: string }[] }) {
  const shown = parts.filter((p) => p.value != null);
  if (!total || shown.length === 0) return null;
  return <div>
    <p className="text-xs text-[color:var(--muted)]">{title}</p>
    <div className="mt-1 flex h-2 overflow-hidden rounded-full bg-white/[0.06]" role="img"
      aria-label={shown.map((p) => `${p.label} ${number(p.value)}% of GDP`).join(", ")}>
      {shown.map((p) => <span key={p.label} className={p.tone} style={{ width: `${Math.min(100, ((p.value as number) / total) * 100)}%` }} />)}
    </div>
    <div className="mt-1 flex flex-wrap gap-x-4 text-xs text-[color:var(--dim)]">
      {shown.map((p) => <span key={p.label}>{p.label} <strong className="kbd text-[color:var(--text)]">{number(p.value)}%</strong></span>)}
    </div>
  </div>;
}

function ShareList({ title, rows }: { title: string; rows: { key: string; name: string; value: number; share: number | null }[] }) {
  if (rows.length === 0) return null;
  const top = Math.max(...rows.map((r) => r.share ?? 0), 0.0001);
  return <div className="min-w-0">
    <p className="text-xs text-[color:var(--muted)]">{title}</p>
    <ul className="mt-1 space-y-1">
      {rows.map((r) => <li key={r.key} className="text-xs">
        <div className="flex justify-between gap-3"><span className="min-w-0 truncate" title={r.name}>{r.name}</span>
          <span className="kbd shrink-0 text-[color:var(--muted)]">{usd(r.value)}{r.share != null ? ` · ${(r.share * 100).toFixed(1)}%` : ""}</span></div>
        <div className="mt-0.5 h-1 rounded-full bg-white/[0.06]"><div className="h-1 rounded-full bg-[color:var(--accent,#7dd3a8)]" style={{ width: `${((r.share ?? 0) / top) * 100}%` }} /></div>
      </li>)}
    </ul>
  </div>;
}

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
  const debt = data.sovereign_debt;
  const trade = data.trade;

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

    <Panel title="Sovereign debt" note="World Bank and IMF figures as published, each with its year or quarter. Nothing is estimated.">
      {debt.annual.length === 0 && !debt.imf_gross_debt && !debt.quarterly ? <p className="text-sm text-[color:var(--muted)]">No published sovereign debt figures are loaded for this country.</p> : <>
        <dl className="grid gap-x-6 gap-y-2 sm:grid-cols-2">
          {debt.annual.map((a) => <div key={a.code} className="flex justify-between gap-3 text-sm">
            <dt className="text-[color:var(--muted)]">{a.label}</dt>
            <dd className="kbd text-right">{debtValue(a.unit, a.latest.value)} <span className="text-xs text-[color:var(--dim)]">{Number(a.latest.period) < Number(data.generated_at.slice(0, 4)) - 4 ? `last published ${a.latest.period}` : a.latest.period}</span></dd>
          </div>)}
          {debt.imf_gross_debt && <div className="flex justify-between gap-3 text-sm sm:col-span-2">
            <dt className="text-[color:var(--muted)]">{debt.imf_gross_debt.label} ({debt.imf_gross_debt.source})</dt>
            <dd className="kbd text-right">{Object.entries(debt.imf_gross_debt.values).filter(([, v]) => v != null).map(([y, v]) =>
              <span key={y} className="ml-3">{y}{debt.imf_gross_debt?.projected_from && Number(y) >= Number(debt.imf_gross_debt.projected_from) ? " (projection)" : ""}: {number(v as number)}% of GDP</span>)}</dd>
          </div>}
        </dl>
        {debt.quarterly ? <div className="mt-5 space-y-3 border-t hairline pt-4">
          <p className="text-sm font-medium">Central government debt, {QUARTER_LABEL(debt.quarterly.period)}: {number(debt.quarterly.total)}% of GDP</p>
          <div className="grid gap-4 sm:grid-cols-2">
            <SplitBar title="Who it is owed to" total={debt.quarterly.total} parts={[
              { label: "Domestic creditors", value: debt.quarterly.by_creditor.domestic, tone: "bg-emerald-400/70" },
              { label: "External creditors", value: debt.quarterly.by_creditor.external, tone: "bg-sky-400/70" }]} />
            <SplitBar title="Currency" total={debt.quarterly.total} parts={[
              { label: "Domestic currency", value: debt.quarterly.by_currency.domestic, tone: "bg-emerald-400/70" },
              { label: "Foreign currency", value: debt.quarterly.by_currency.foreign, tone: "bg-sky-400/70" }]} />
            <SplitBar title="Instrument" total={debt.quarterly.total} parts={[
              { label: "Debt securities", value: debt.quarterly.by_instrument.debt_securities, tone: "bg-emerald-400/70" },
              { label: "Loans", value: debt.quarterly.by_instrument.loans, tone: "bg-sky-400/70" }]} />
            <SplitBar title="Maturity" total={debt.quarterly.total} parts={[
              { label: "Short term", value: debt.quarterly.by_maturity.short_term, tone: "bg-amber-400/70" },
              { label: "Long term, due within a year", value: debt.quarterly.by_maturity.long_term_due_within_year, tone: "bg-orange-400/70" },
              { label: "Long term, due after a year", value: debt.quarterly.by_maturity.long_term_due_after_year, tone: "bg-sky-400/70" }]} />
          </div>
          <p className="text-xs text-[color:var(--dim)]">{debt.quarterly.basis}, as a share of GDP. {debt.quarterly.note} Source: {debt.quarterly.source}.</p>
        </div> : <p className="mt-4 border-t hairline pt-3 text-xs text-[color:var(--muted)]">{debt.quarterly_reason}</p>}
      </>}
      <ul className="mt-4 space-y-1 text-xs text-[color:var(--dim)]">
        {debt.not_covered.map((n) => <li key={n.item}><strong className="font-medium text-[color:var(--muted)]">Not covered: {n.item}.</strong> {n.reason}</li>)}
      </ul>
    </Panel>

    <Panel title="Trade intelligence" note={trade.status === "available" ? `Goods trade as declared by the country to the UN, latest year ${trade.latest_year}. ${trade.basis ?? ""}` : "Goods trade as declared to the UN Comtrade database."}>
      {trade.status !== "available" ? <p className="text-sm text-[color:var(--muted)]">{trade.reason}</p> : <>
        <div className="overflow-x-auto"><table className="w-full min-w-[22rem] text-left text-xs">
          <thead><tr className="border-b hairline text-[color:var(--dim)]"><th className="py-1.5 pr-3 font-normal">Year</th><th className="pr-3 font-normal">Exports</th><th className="pr-3 font-normal">Imports</th><th className="font-normal">Exports less imports</th></tr></thead>
          <tbody>{[...(trade.series ?? [])].reverse().map((r) => <tr key={r.year} className="border-b hairline">
            <td className="py-1.5 pr-3 kbd">{r.year}</td>
            <td className="pr-3 kbd">{r.exports != null ? usd(r.exports) : "not declared"}</td>
            <td className="pr-3 kbd">{r.imports != null ? usd(r.imports) : "not declared"}</td>
            <td className="kbd">{r.exports != null && r.imports != null ? usd(r.exports - r.imports) : ""}</td></tr>)}</tbody>
        </table></div>
        <div className="mt-5 grid gap-5 sm:grid-cols-2">
          <ShareList title={`Top export partners, ${trade.latest_year}`} rows={(trade.partners?.exports ?? []).map((p) => ({ key: p.iso3, name: p.name, value: p.value, share: p.share }))} />
          <ShareList title={`Top import partners, ${trade.latest_year}`} rows={(trade.partners?.imports ?? []).map((p) => ({ key: p.iso3, name: p.name, value: p.value, share: p.share }))} />
          <ShareList title="Top exports by commodity chapter" rows={(trade.products?.exports ?? []).map((p) => ({ key: p.code, name: p.name, value: p.value, share: p.share }))} />
          <ShareList title="Top imports by commodity chapter" rows={(trade.products?.imports ?? []).map((p) => ({ key: p.code, name: p.name, value: p.value, share: p.share }))} />
        </div>
        <p className="mt-3 text-xs text-[color:var(--dim)]">{trade.note} Source: UN Comtrade, retrieved {trade.retrieved}.</p>
      </>}
    </Panel>

    <Panel title="Scenario sensitivity" note={scenario.methodology ?? scenario.reason}>
      {scenario.available ? <>
        <p className="text-xs text-[color:var(--muted)]">Baseline structural risk: <strong className="text-[color:var(--text)]">{number(scenario.baseline_score)}/100</strong> ({scenario.baseline_tier}). Each row repeats a move this country has already made since {scenario.from_year}.</p>
        <div className="mt-3 overflow-x-auto"><table className="w-full min-w-[30rem] text-left text-xs">
          <thead><tr className="border-b hairline text-[color:var(--dim)]"><th className="py-1.5 pr-3 font-normal">Scenario</th><th className="pr-3 font-normal">Input, now to scenario</th><th className="pr-3 font-normal">Score</th><th className="font-normal">Change</th></tr></thead>
          <tbody>{(scenario.scenarios ?? []).map((r) => <tr key={r.key} className="border-b hairline align-top">
            <td className="py-2 pr-3"><span className="block text-sm">{r.name}</span><span className="block text-[color:var(--dim)]">{r.evidence}</span></td>
            <td className="pr-3 kbd">{r.now != null && r.after != null ? `${number(r.now)} to ${number(r.after)} ${r.unit ?? ""}` : "all of the above"}</td>
            <td className="pr-3 kbd">{number(r.score)}/100 <span className="block text-[color:var(--dim)]">{r.tier}</span></td>
            <td className="kbd">{r.score_change > 0 ? "+" : ""}{number(r.score_change)}</td></tr>)}</tbody>
        </table></div>
      </> : <p className="text-sm text-[color:var(--muted)]">{scenario.reason}</p>}
      <p className="mt-3 text-xs text-[color:var(--dim)]">These rescore the country through its own risk formulas using episodes it has already had. They are not forecasts, carry no probability and are not investment advice.</p>
    </Panel>

    <div className="flex flex-wrap gap-3 text-xs text-[color:var(--muted)]">
      {data.sources.map((source) => <a key={source.name} href={source.url} target="_blank" rel="noreferrer noopener" className="underline underline-offset-2">{source.name}</a>)}
    </div>
  </section>;
}
