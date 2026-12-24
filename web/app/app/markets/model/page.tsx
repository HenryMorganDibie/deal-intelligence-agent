"use client";

import { useCallback, useEffect, useMemo, useRef, useState, type ReactNode } from "react";
import { MarketsTitle } from "../../../../components/app/MarketsNav";
import { Container } from "../../../../components/primitives";
import { ErrorNote } from "../../../../components/app/ui";
import { ProBadge, SeePlansLink } from "../../../../components/app/PlanLinks";
import { ApiError } from "../../../../lib/api";
import { get, post, postFile } from "../../../../lib/market";
import {
  CORRELATION_LABELS, DRIVERS, HIST_ROWS, MULTIPLE_NAMES, SCALES, amount, autoScale, completeInputs, exampleInputs, fade, mult, pct, perShare,
  resizeDrivers, type DriverKey, type HistKey, type ModelInputs, type ModelOutput, type Multiples, type ProjYear, type RegisterRow,
  type Tranche,
} from "../../../../lib/financial-model";

const STORAGE_KEY = "deal-intelligence-financial-model-v1";
type Tab = "assumptions" | "statements" | "valuation" | "risk" | "relative" | "evidence" | "checks";
const TABS: [Tab, string][] = [["assumptions", "Assumptions"], ["statements", "Statements"], ["valuation", "Valuation"],
  ["risk", "Risk and scenarios"], ["relative", "Comparables and LBO"], ["evidence", "Evidence"], ["checks", "Checks"]];
const METHOD_NAMES: Record<string, string> = { gordon: "Perpetuity growth", value_driver: "Value driver (RONIC)", exit_multiple: "Exit multiple" };

export default function FinancialModelPage() {
  const [inputs, setInputs] = useState<ModelInputs>(() => exampleInputs());
  const [out, setOut] = useState<ModelOutput | null>(null);
  const [tab, setTab] = useState<Tab>("assumptions");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [notes, setNotes] = useState<string[]>([]);
  const [lookup, setLookup] = useState({ name: "", ticker: "", country: "" });
  const [reports, setReports] = useState({ urls: "", currency: "", price: "", shares: "" });
  const [seeding, setSeeding] = useState(false);
  const [downloading, setDownloading] = useState(false);
  const [scale, setScale] = useState("1e9");
  const [stale, setStale] = useState(false);
  const started = useRef(false);

  const run = useCallback(async (next: ModelInputs) => {
    setBusy(true);
    setError(null);
    try {
      const res = await post<ModelOutput>("/api/valuation/model", next);
      setOut(res);
      setStale(false);
      setScale(autoScale(next.historicals[next.historicals.length - 1]?.revenue));
      try { window.localStorage.setItem(STORAGE_KEY, JSON.stringify(next)); } catch { /* storage unavailable */ }
    } catch (e) {
      setError(e instanceof ApiError ? e.message : "The model could not be run.");
    } finally {
      setBusy(false);
    }
  }, []);

  useEffect(() => {
    if (started.current) return;
    started.current = true;
    let first = exampleInputs();
    try {
      const saved = window.localStorage.getItem(STORAGE_KEY);
      if (saved) first = completeInputs(JSON.parse(saved));
    } catch { /* ignore a damaged draft */ }
    const params = new URLSearchParams(window.location.search);
    const name = params.get("company")?.trim();
    if (name) setLookup({ name, ticker: params.get("ticker")?.trim() || "", country: params.get("country")?.trim() || "" });
    setInputs(first);
    void run(first);
  }, [run]);

  const update = (fn: (m: ModelInputs) => ModelInputs) => {
    setInputs((m) => fn(m));
    setStale(true);
  };

  async function seed() {
    if (!lookup.name.trim()) {
      setError("Enter a company name to load its financials.");
      return;
    }
    setSeeding(true);
    setError(null);
    try {
      const res = await get<{ inputs: Partial<ModelInputs>; notes: string[] }>("/api/valuation/model/seed", {
        name: lookup.name.trim(), ticker: lookup.ticker.trim(), country: lookup.country.trim(),
      });
      const next = completeInputs(res.inputs);
      setInputs(next);
      setNotes(res.notes);
      setTab("assumptions");
      await run(next);
    } catch (e) {
      setError(e instanceof ApiError ? e.message : "The company's financials could not be loaded.");
    } finally {
      setSeeding(false);
    }
  }

  async function seedFromReports() {
    const urls = reports.urls.split(/\s+/).map((u) => u.trim()).filter(Boolean).slice(0, 3);
    if (!lookup.name.trim() || !/^[A-Za-z]{3}$/.test(reports.currency.trim()) || urls.length === 0) {
      setError("Enter the company name, its three letter reporting currency (for example GHS) and at least one report link.");
      return;
    }
    setSeeding(true);
    setError(null);
    try {
      const num = (v: string) => (v.trim() && Number(v) > 0 ? Number(v) : undefined);
      const res = await post<{ inputs: Partial<ModelInputs>; notes: string[] }>("/api/valuation/model/seed-reports", {
        name: lookup.name.trim(), currency: reports.currency.trim().toUpperCase(), urls, country: lookup.country.trim() || undefined,
        price: num(reports.price), shares: num(reports.shares),
      });
      const next = completeInputs(res.inputs);
      setInputs(next);
      setNotes(res.notes);
      setTab("assumptions");
      await run(next);
    } catch (e) {
      setError(e instanceof ApiError ? e.message : "The reports could not be read.");
    } finally {
      setSeeding(false);
    }
  }

  async function download() {
    setDownloading(true);
    setError(null);
    try {
      const { blob, filename } = await postFile("/api/valuation/model/xlsx", inputs);
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = filename;
      document.body.appendChild(a);
      a.click();
      a.remove();
      setTimeout(() => URL.revokeObjectURL(url), 2000);
    } catch (e) {
      setError(e instanceof ApiError ? e.message : "The Excel model could not be prepared.");
    } finally {
      setDownloading(false);
    }
  }

  const div = SCALES.find((s) => s.id === scale)?.div ?? 1;
  const passed = out ? out.checks.filter((c) => c.passed).length : 0;
  const failing = out ? out.checks.filter((c) => !c.passed && c.severity === "error").length : 0;

  return (
    <Container className="py-8">
      <MarketsTitle title="Financial model"
        actions={<div className="flex flex-wrap gap-2">
          <button type="button" className="btn btn-primary" onClick={() => run(inputs)} disabled={busy}>{busy ? "Running…" : stale ? "Run model (inputs changed)" : "Run model"}</button>
          <span className="flex items-center gap-2">
            <button type="button" className="btn btn-ghost" onClick={download} disabled={downloading || !out}>{downloading ? "Preparing…" : "Download Excel"}</button>
            {out?.locked?.length ? <ProBadge source="model_excel" /> : null}
          </span>
        </div>}>
        A three-statement model with WACC, DCF, scenarios, Monte Carlo, comparables and LBO, checked line by line. Load a
        listed company&apos;s statements or start from the illustrative company, then change any assumption.
      </MarketsTitle>

      <section className="panel p-4" aria-label="Load a company">
        <div className="grid gap-3 md:grid-cols-[2fr_1fr_1fr_auto_auto] md:items-end">
          <Labeled id="fm-name" label="Company">
            <input id="fm-name" className="field" value={lookup.name} placeholder="e.g. Dangote Cement"
              onChange={(e) => setLookup({ ...lookup, name: e.target.value })} />
          </Labeled>
          <Labeled id="fm-ticker" label="Ticker (optional)">
            <input id="fm-ticker" className="field" value={lookup.ticker} onChange={(e) => setLookup({ ...lookup, ticker: e.target.value })} />
          </Labeled>
          <Labeled id="fm-country" label="Country (optional)">
            <input id="fm-country" className="field" value={lookup.country} onChange={(e) => setLookup({ ...lookup, country: e.target.value })} />
          </Labeled>
          <button type="button" className="btn btn-secondary" onClick={seed} disabled={seeding}>{seeding ? "Loading…" : "Load financials"}</button>
          <button type="button" className="btn btn-ghost" onClick={() => { const ex = exampleInputs(); setInputs(ex); setNotes([]); void run(ex); }}>Illustrative company</button>
        </div>
        <details className="mt-3 text-[0.8125rem]">
          <summary className="cursor-pointer text-[color:var(--muted)]">Company not found, or on an exchange without a filings feed? Load it from its annual reports</summary>
          <div className="mt-3 grid gap-3 md:grid-cols-[1fr_1fr_1fr_auto] md:items-end">
            <Labeled id="fm-rep-urls" label="Report links, newest first (up to 3, one per line)">
              <textarea id="fm-rep-urls" className="field" rows={3} value={reports.urls} placeholder="https://…/annual-report-2025.pdf"
                onChange={(e) => setReports({ ...reports, urls: e.target.value })} />
            </Labeled>
            <Labeled id="fm-rep-ccy" label="Reporting currency (3 letters)">
              <input id="fm-rep-ccy" className="field" maxLength={3} value={reports.currency} placeholder="GHS"
                onChange={(e) => setReports({ ...reports, currency: e.target.value })} />
            </Labeled>
            <div className="grid gap-3 sm:grid-cols-2 md:grid-cols-1">
              <Labeled id="fm-rep-price" label="Share price (optional)">
                <input id="fm-rep-price" className="field" inputMode="decimal" value={reports.price} onChange={(e) => setReports({ ...reports, price: e.target.value })} />
              </Labeled>
              <Labeled id="fm-rep-shares" label="Shares outstanding (optional)">
                <input id="fm-rep-shares" className="field" inputMode="decimal" value={reports.shares} onChange={(e) => setReports({ ...reports, shares: e.target.value })} />
              </Labeled>
            </div>
            <button type="button" className="btn btn-secondary" onClick={seedFromReports} disabled={seeding}>{seeding ? "Reading…" : "Load from reports"}</button>
          </div>
          <p className="mt-2 text-[color:var(--muted)]">Each report gives two years, so three give four. Links must be public https PDFs. Uses the Company and Country fields above.</p>
        </details>
        {notes.length > 0 && (
          <ul className="mt-3 list-disc space-y-1 pl-5 text-[0.8125rem] text-[color:var(--muted)]">{notes.map((n) => <li key={n}>{n}</li>)}</ul>
        )}
      </section>

      {error && <div className="mt-4"><ErrorNote message={error} /></div>}

      {out && <Summary out={out} inputs={inputs} passed={passed} failing={failing} onChecks={() => setTab("checks")} />}

      <div role="tablist" aria-label="Model sections" className="mt-6 flex gap-5 overflow-x-auto border-b hairline">
        {TABS.map(([id, label]) => (
          <button key={id} role="tab" type="button" aria-selected={tab === id} onClick={() => setTab(id)}
            className={`-mb-px shrink-0 border-b-2 pb-2.5 pt-1 text-[0.875rem] ${tab === id ? "border-[color:var(--text)] text-[color:var(--text)]" : "border-transparent text-[color:var(--muted)] hover:text-[color:var(--text)]"}`}>
            {label}
          </button>
        ))}
        <label className="ml-auto flex shrink-0 items-center gap-2 pb-2 text-xs text-[color:var(--muted)]">
          Amounts in
          <select className="field !w-auto !py-1 text-xs" value={scale} onChange={(e) => setScale(e.target.value)} aria-label="Display scale">
            {SCALES.map((s) => <option key={s.id} value={s.id}>{s.label}</option>)}
          </select>
        </label>
      </div>

      <div className="mt-5">
        {tab === "assumptions" && <Assumptions m={inputs} update={update} div={div} />}
        {tab === "statements" && (out ? <Statements out={out} div={div} /> : <Empty busy={busy} />)}
        {tab === "valuation" && (out ? <Valuation out={out} div={div} /> : <Empty busy={busy} />)}
        {tab === "risk" && (out ? <Risk out={out} price={inputs.bridge.price ?? null} /> : <Empty busy={busy} />)}
        {tab === "relative" && (out ? <Relative out={out} m={inputs} update={update} div={div} /> : <Empty busy={busy} />)}
        {tab === "evidence" && (out ? <Evidence out={out} div={div} /> : <Empty busy={busy} />)}
        {tab === "checks" && (out ? <Checks out={out} /> : <Empty busy={busy} />)}
      </div>
      <p className="mt-8 text-[0.75rem] text-[color:var(--dim)]">
        Models are estimates built on the inputs shown; they are not investment advice. The Excel download keeps every forecast
        line as a live formula and is included in Pro and Team.
      </p>
    </Container>
  );
}

// ── Summary ───────────────────────────────────────────────────────────────────

function Summary({ out, inputs, passed, failing, onChecks }: { out: ModelOutput; inputs: ModelInputs; passed: number; failing: number; onChecks: () => void }) {
  const b = out.bridge;
  const cur = out.currency;
  return (
    <section aria-label="Model summary" className="mt-4 grid gap-3 sm:grid-cols-2 lg:grid-cols-6">
      <Stat label={`Value per share (${METHOD_NAMES[out.dcf.method]})`} value={perShare(b.per_share, cur)} strong testId="fm-per-share" />
      <Stat label="Share price" value={perShare(inputs.bridge.price ?? null, cur)}
        sub={b.upside != null ? `${b.upside >= 0 ? "Upside" : "Downside"} ${pct(Math.abs(b.upside))}` : undefined} />
      <Stat label="Probability-weighted" value={perShare(out.scenarios.weighted_per_share, cur)} sub="Bear, base and bull" />
      <Stat label="WACC" value={pct(out.cost_of_capital.wacc)} sub={`Terminal growth ${pct(out.dcf.terminal_growth)}`} />
      <Stat label="Terminal value share" value={pct(out.dcf.terminal_share, 0)} sub={`Implied exit ${mult(out.dcf.implied_exit_multiple)}`} />
      <button type="button" onClick={onChecks} className="panel p-3 text-left">
        <p className="text-[0.75rem] text-[color:var(--muted)]">Checks</p>
        <p className={`font-display text-xl font-semibold ${failing ? "text-[color:var(--danger,#c0392b)]" : ""}`}>{passed}/{out.checks.length} pass</p>
        <p className="text-[0.75rem] text-[color:var(--dim)]">{failing ? `${failing} must be fixed` : "View all"}</p>
      </button>
    </section>
  );
}

function Stat({ label, value, sub, strong, testId }: { label: string; value: string; sub?: string; strong?: boolean; testId?: string }) {
  return (
    <div className="panel p-3">
      <p className="text-[0.75rem] text-[color:var(--muted)]">{label}</p>
      <p data-testid={testId} className={`font-display font-semibold ${strong ? "text-2xl" : "text-xl"}`}>{value}</p>
      {sub && <p className="text-[0.75rem] text-[color:var(--dim)]">{sub}</p>}
    </div>
  );
}

/** What a locked analysis would add, with the way to unlock it. */
function Locked({ title, children }: { title: string; children: ReactNode }) {
  return (
    <Panel title={title}>
      <div className="flex flex-wrap items-center gap-2">
        <ProBadge source="model_locked" />
        <p className="text-sm text-[color:var(--muted)]">{children}</p>
      </div>
      <p className="mt-2 text-sm">Included in Pro, Team and Institutional. <SeePlansLink source="model_locked" /></p>
    </Panel>
  );
}

function Empty({ busy }: { busy: boolean }) {
  return <p className="text-sm text-[color:var(--muted)]">{busy ? "Running the model…" : "Run the model to see this section."}</p>;
}

// ── Inputs ────────────────────────────────────────────────────────────────────

/** A number box that shows a scaled value (percent, millions) and commits the unscaled number as it is typed. */
function NumInput({ value, onChange, scale = 1, label, className = "", allowEmpty = false }: {
  value: number | null | undefined; onChange: (v: number | null) => void; scale?: number; label: string; className?: string; allowEmpty?: boolean;
}) {
  const [draft, setDraft] = useState<string | null>(null);
  const shown = value == null ? "" : String(Number((value * scale).toPrecision(10)));
  return (
    <input aria-label={label} inputMode="decimal" className={`field kbd !px-2 !py-1 text-right text-[0.8125rem] ${className}`}
      value={draft ?? shown}
      onFocus={() => setDraft(shown)}
      onBlur={() => setDraft(null)}
      onChange={(e) => {
        const t = e.target.value;
        setDraft(t);
        if (!t.trim()) { if (allowEmpty) onChange(null); return; }
        const n = Number(t.replace(/,/g, ""));
        if (Number.isFinite(n)) onChange(n / scale);
      }} />
  );
}

function Labeled({ id, label, children, hint }: { id?: string; label: string; children: ReactNode; hint?: string }) {
  return (
    <div>
      <label htmlFor={id} className="mb-1 block text-xs text-[color:var(--muted)]">{label}</label>
      {children}
      {hint && <p className="mt-1 text-[0.6875rem] text-[color:var(--dim)]">{hint}</p>}
    </div>
  );
}

function Panel({ title, children, hint }: { title: string; children: ReactNode; hint?: string }) {
  return (
    <section className="panel p-4">
      <h2 className="font-display text-base font-semibold">{title}</h2>
      {hint && <p className="mt-0.5 text-[0.75rem] text-[color:var(--dim)]">{hint}</p>}
      <div className="mt-3">{children}</div>
    </section>
  );
}

function Assumptions({ m, update, div }: { m: ModelInputs; update: (fn: (m: ModelInputs) => ModelInputs) => void; div: number }) {
  const years = Array.from({ length: m.years }, (_, i) => (m.historicals[m.historicals.length - 1]?.year ?? 2025) + i + 1);
  const setCap = (k: keyof ModelInputs["capital"]) => (v: number | null) => update((x) => ({ ...x, capital: { ...x.capital, [k]: v } }));
  const setTerm = (k: keyof ModelInputs["terminal"]) => (v: number | null) => update((x) => ({ ...x, terminal: { ...x.terminal, [k]: v } }));
  const setBridge = (k: keyof ModelInputs["bridge"]) => (v: number | null) => update((x) => ({ ...x, bridge: { ...x.bridge, [k]: v } }));
  const setDriver = (k: DriverKey, i: number, v: number | null) => update((x) => {
    const arr = [...(x.drivers[k] || Array(x.years).fill(0))];
    arr[i] = v ?? 0;
    return { ...x, drivers: { ...x.drivers, [k]: arr } };
  });
  const [fadeRow, setFadeRow] = useState<{ key: DriverKey; start: string; end: string } | null>(null);
  const setHist = (yi: number, k: HistKey, v: number | null) => update((x) => {
    const h = x.historicals.map((row, i) => (i === yi ? { ...row, [k]: v ?? undefined } : row));
    return { ...x, historicals: h };
  });
  const c = m.capital;

  return (
    <div className="grid gap-4">
      <Panel title="Model settings">
        <div className="grid gap-3 sm:grid-cols-3 lg:grid-cols-6">
          <Labeled id="fm-co" label="Company">
            <input id="fm-co" className="field" value={m.company} onChange={(e) => update((x) => ({ ...x, company: e.target.value }))} />
          </Labeled>
          <Labeled id="fm-cur" label="Currency">
            <input id="fm-cur" className="field" maxLength={3} value={m.currency} onChange={(e) => update((x) => ({ ...x, currency: e.target.value.toUpperCase() }))} />
          </Labeled>
          <Labeled id="fm-years" label="Forecast years">
            <select id="fm-years" className="field" value={m.years}
              onChange={(e) => update((x) => { const n = Number(e.target.value); return { ...x, years: n, drivers: resizeDrivers(x.drivers, n) }; })}>
              {[3, 4, 5, 6, 7, 8, 9, 10].map((n) => <option key={n} value={n}>{n}</option>)}
            </select>
          </Labeled>
          <Labeled id="fm-vdate" label="Valuation date">
            <input id="fm-vdate" type="date" className="field" value={m.valuation_date} onChange={(e) => update((x) => ({ ...x, valuation_date: e.target.value }))} />
          </Labeled>
          <Labeled id="fm-pend" label="Base year end">
            <input id="fm-pend" type="date" className="field" value={m.base_period_end} onChange={(e) => update((x) => ({ ...x, base_period_end: e.target.value }))} />
          </Labeled>
          <Labeled id="fm-mid" label="Discounting">
            <select id="fm-mid" className="field" value={m.mid_year ? "mid" : "end"} onChange={(e) => update((x) => ({ ...x, mid_year: e.target.value === "mid" }))}>
              <option value="mid">Mid-year</option><option value="end">Year-end</option>
            </select>
          </Labeled>
        </div>
      </Panel>

      <Panel title="Historical financials" hint="The last year is the base year the forecast starts from. Balance sheet gaps are booked to other assets or liabilities and reported in Checks.">
        <div className="overflow-x-auto">
          <table className="w-full min-w-[640px] text-[0.8125rem]">
            <thead><tr className="text-left text-[color:var(--muted)]"><th className="py-1.5 pr-3 font-normal">{`In ${SCALES.find((s) => s.div === div)?.label.toLowerCase()}`}</th>
              {m.historicals.map((h) => <th key={h.year} className="py-1.5 pr-2 text-right font-normal">{h.year}</th>)}</tr></thead>
            <tbody>
              {HIST_ROWS.map(({ key, label }) => (
                <tr key={key} className="border-t hairline">
                  <td className="py-1 pr-3">{label}</td>
                  {m.historicals.map((h, yi) => (
                    <td key={h.year} className="py-1 pr-2"><NumInput label={`${label} ${h.year}`} value={h[key] ?? null} scale={1 / div} allowEmpty onChange={(v) => setHist(yi, key, v)} /></td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <div className="mt-2 flex gap-2">
          <button type="button" className="btn btn-ghost !py-1 text-xs" onClick={() => update((x) => ({ ...x, historicals: [{ year: x.historicals[0].year - 1 }, ...x.historicals].slice(-6) }))}>Add an earlier year</button>
          {m.historicals.length > 1 && <button type="button" className="btn btn-ghost !py-1 text-xs" onClick={() => update((x) => ({ ...x, historicals: x.historicals.slice(1) }))}>Remove earliest year</button>}
        </div>
      </Panel>

      <Panel title="Operating and financing drivers" hint="One value per forecast year. Use Fade to draw a straight line from a first-year to a last-year value.">
        <div className="overflow-x-auto">
          <table className="w-full min-w-[720px] text-[0.8125rem]">
            <thead><tr className="text-left text-[color:var(--muted)]"><th className="py-1.5 pr-3 font-normal">Driver</th>
              {years.map((y) => <th key={y} className="py-1.5 pr-2 text-right font-normal">{y}</th>)}<th /></tr></thead>
            <tbody>
              {DRIVERS.map(({ key, label, kind }) => {
                const scale = kind === "pct" ? 100 : kind === "amount" ? 1 / div : 1;
                const unit = kind === "pct" ? "%" : kind === "days" ? "days" : "";
                return (
                  <tr key={key} className="border-t hairline">
                    <td className="py-1 pr-3">{label}{unit && <span className="text-[color:var(--dim)]"> ({unit})</span>}</td>
                    {years.map((y, i) => (
                      <td key={y} className="py-1 pr-2"><NumInput label={`${label} ${y}`} value={m.drivers[key]?.[i] ?? 0} scale={scale} onChange={(v) => setDriver(key, i, v)} /></td>
                    ))}
                    <td className="py-1">
                      {fadeRow?.key === key ? (
                        <span className="flex items-center gap-1">
                          <input aria-label={`${label} first year`} className="field !w-16 !px-1 !py-1 text-xs" value={fadeRow.start} onChange={(e) => setFadeRow({ ...fadeRow, start: e.target.value })} />
                          <input aria-label={`${label} last year`} className="field !w-16 !px-1 !py-1 text-xs" value={fadeRow.end} onChange={(e) => setFadeRow({ ...fadeRow, end: e.target.value })} />
                          <button type="button" className="btn btn-ghost !px-2 !py-1 text-xs" onClick={() => {
                            const a = Number(fadeRow.start) / scale, b = Number(fadeRow.end) / scale;
                            if (Number.isFinite(a) && Number.isFinite(b)) update((x) => ({ ...x, drivers: { ...x.drivers, [key]: fade(a, b, x.years) } }));
                            setFadeRow(null);
                          }}>Apply</button>
                        </span>
                      ) : (
                        <button type="button" className="btn btn-ghost !px-2 !py-1 text-xs" onClick={() => setFadeRow({ key, start: String(Number(((m.drivers[key]?.[0] ?? 0) * scale).toPrecision(6))), end: String(Number(((m.drivers[key]?.[m.years - 1] ?? 0) * scale).toPrecision(6))) })}>Fade</button>
                      )}
                    </td>
                  </tr>
                );
              })}
              <tr className="border-t hairline"><td className="py-1 pr-3">Tax losses brought forward</td>
                <td className="py-1 pr-2"><NumInput label="Tax losses brought forward" value={m.drivers.nol_opening ?? 0} scale={1 / div} onChange={(v) => update((x) => ({ ...x, drivers: { ...x.drivers, nol_opening: v ?? 0 } }))} /></td></tr>
            </tbody>
          </table>
        </div>
      </Panel>

      <div className="grid gap-4 lg:grid-cols-2">
        <Panel title="Cost of capital" hint="CAPM with a country premium, beta relevered to the target structure, and a synthetic-rating cost of debt unless you enter one.">
          <div className="grid gap-3 sm:grid-cols-3">
            <Labeled label="Rates built in"><select aria-label="Rates built in" className="field" value={c.basis} onChange={(e) => update((x) => ({ ...x, capital: { ...x.capital, basis: e.target.value as "usd" | "local" } }))}><option value="local">Dollars, converted to local</option><option value="usd">Model currency directly</option></select></Labeled>
            <Labeled label="Risk-free rate (%)"><NumInput label="Risk-free rate" value={c.risk_free} scale={100} onChange={setCap("risk_free")} /></Labeled>
            <Labeled label="Equity risk premium (%)"><NumInput label="Equity risk premium" value={c.erp} scale={100} onChange={setCap("erp")} /></Labeled>
            <Labeled label="Country risk premium (%)"><NumInput label="Country risk premium" value={c.crp} scale={100} onChange={setCap("crp")} /></Labeled>
            <Labeled label="Country exposure (lambda)"><NumInput label="Lambda" value={c.lambda} onChange={setCap("lambda")} /></Labeled>
            <Labeled label="Size / specific premium (%)"><NumInput label="Size premium" value={c.size_premium ?? 0} scale={100} onChange={setCap("size_premium")} /></Labeled>
            <Labeled label="Unlevered beta"><NumInput label="Unlevered beta" value={c.unlevered_beta} onChange={setCap("unlevered_beta")} /></Labeled>
            <Labeled label="Levered beta override"><NumInput label="Levered beta override" value={c.levered_beta} allowEmpty onChange={setCap("levered_beta")} /></Labeled>
            <Labeled label="Target debt / capital (%)"><NumInput label="Target debt weight" value={c.target_debt_weight} scale={100} onChange={setCap("target_debt_weight")} /></Labeled>
            <Labeled label="Marginal tax rate (%)"><NumInput label="Marginal tax rate" value={c.marginal_tax} scale={100} onChange={setCap("marginal_tax")} /></Labeled>
            <Labeled label="Pre-tax cost of debt (%)" hint="Blank: synthetic rating"><NumInput label="Pre-tax cost of debt" value={c.pretax_cost_of_debt} scale={100} allowEmpty onChange={setCap("pretax_cost_of_debt")} /></Labeled>
            <Labeled label="Country default spread (%)"><NumInput label="Country default spread" value={c.country_default_spread} scale={100} onChange={setCap("country_default_spread")} /></Labeled>
            <Labeled label="Local inflation (%)"><NumInput label="Local inflation" value={c.local_inflation} scale={100} allowEmpty onChange={setCap("local_inflation")} /></Labeled>
            <Labeled label="US inflation (%)"><NumInput label="US inflation" value={c.us_inflation} scale={100} onChange={setCap("us_inflation")} /></Labeled>
            <Labeled label="WACC override (%)" hint="Blank: use the build"><NumInput label="WACC override" value={c.wacc_override} scale={100} allowEmpty onChange={setCap("wacc_override")} /></Labeled>
          </div>
        </Panel>
        <div className="grid gap-4">
          <Panel title="Terminal value">
            <div className="grid gap-3 sm:grid-cols-4">
              <Labeled label="Method"><select aria-label="Terminal method" className="field" value={m.terminal.method} onChange={(e) => update((x) => ({ ...x, terminal: { ...x.terminal, method: e.target.value as ModelInputs["terminal"]["method"] } }))}>
                <option value="gordon">Perpetuity growth</option><option value="value_driver">Value driver (RONIC)</option><option value="exit_multiple">Exit multiple</option></select></Labeled>
              <Labeled label="Terminal growth (%)"><NumInput label="Terminal growth" value={m.terminal.growth} scale={100} onChange={setTerm("growth")} /></Labeled>
              <Labeled label="RONIC (%)"><NumInput label="RONIC" value={m.terminal.ronic} scale={100} allowEmpty onChange={setTerm("ronic")} /></Labeled>
              <Labeled label="Exit EV/EBITDA (x)"><NumInput label="Exit multiple" value={m.terminal.exit_multiple} onChange={setTerm("exit_multiple")} /></Labeled>
            </div>
          </Panel>
          <Panel title="Equity bridge" hint="Cash and debt default to the base-year balance sheet when left blank.">
            <div className="grid gap-3 sm:grid-cols-3">
              <Labeled label="Basic shares"><NumInput label="Basic shares" value={m.bridge.shares_basic} allowEmpty onChange={setBridge("shares_basic")} /></Labeled>
              <Labeled label="Share price"><NumInput label="Share price" value={m.bridge.price} allowEmpty onChange={setBridge("price")} /></Labeled>
              <Labeled label="Cash"><NumInput label="Bridge cash" value={m.bridge.cash} scale={1 / div} allowEmpty onChange={setBridge("cash")} /></Labeled>
              <Labeled label="Debt"><NumInput label="Bridge debt" value={m.bridge.debt} scale={1 / div} allowEmpty onChange={setBridge("debt")} /></Labeled>
              <Labeled label="Lease liabilities"><NumInput label="Leases" value={m.bridge.leases ?? 0} scale={1 / div} onChange={setBridge("leases")} /></Labeled>
              <Labeled label="Minority interest"><NumInput label="Minority interest" value={m.bridge.minority_interest ?? 0} scale={1 / div} onChange={setBridge("minority_interest")} /></Labeled>
              <Labeled label="Preferred equity"><NumInput label="Preferred" value={m.bridge.preferred ?? 0} scale={1 / div} onChange={setBridge("preferred")} /></Labeled>
              <Labeled label="Pension deficit"><NumInput label="Pensions" value={m.bridge.pensions ?? 0} scale={1 / div} onChange={setBridge("pensions")} /></Labeled>
              <Labeled label="Non-operating investments"><NumInput label="Investments" value={m.bridge.investments ?? 0} scale={1 / div} onChange={setBridge("investments")} /></Labeled>
            </div>
            <OptionsEditor m={m} update={update} />
          </Panel>
        </div>
      </div>

      <div className="grid gap-4 lg:grid-cols-2">
        <TrancheEditor m={m} update={update} />
        <Panel title="Scenarios" hint="Shifts apply to every forecast year's revenue growth and gross margin, and to the WACC.">
          <table className="w-full text-[0.8125rem]">
            <thead><tr className="text-left text-[color:var(--muted)]"><th className="font-normal">Name</th><th className="font-normal">Prob. %</th><th className="font-normal">Growth ±%</th><th className="font-normal">Margin ±%</th><th className="font-normal">WACC ±%</th></tr></thead>
            <tbody>{m.scenarios.map((s, i) => (
              <tr key={i}>
                <td className="py-1 pr-2"><input aria-label={`Scenario ${i + 1} name`} className="field !py-1 text-[0.8125rem]" value={s.name} onChange={(e) => update((x) => ({ ...x, scenarios: x.scenarios.map((r, j) => (j === i ? { ...r, name: e.target.value } : r)) }))} /></td>
                {(["probability", "growth_shift", "margin_shift", "wacc_shift"] as const).map((k) => (
                  <td key={k} className="py-1 pr-2"><NumInput label={`${s.name} ${k}`} value={s[k]} scale={100} onChange={(v) => update((x) => ({ ...x, scenarios: x.scenarios.map((r, j) => (j === i ? { ...r, [k]: v ?? 0 } : r)) }))} /></td>
                ))}
              </tr>))}</tbody>
          </table>
        </Panel>
        <Panel title="Monte Carlo simulation" hint="Correlated normal shocks to growth, margin, WACC and terminal growth; a fixed seed makes runs repeatable. Bear and bull in the scenarios use the same spreads.">
          <div className="grid gap-3 sm:grid-cols-3">
            <Labeled label="Runs"><NumInput label="Runs" value={m.monte_carlo.runs} onChange={(v) => update((x) => ({ ...x, monte_carlo: { ...x.monte_carlo, runs: Math.round(v ?? 0) } }))} /></Labeled>
            <Labeled label="Growth sd (%)"><NumInput label="Growth sd" value={m.monte_carlo.growth_sd} scale={100} onChange={(v) => update((x) => ({ ...x, monte_carlo: { ...x.monte_carlo, growth_sd: v ?? 0 } }))} /></Labeled>
            <Labeled label="Margin sd (%)"><NumInput label="Margin sd" value={m.monte_carlo.margin_sd} scale={100} onChange={(v) => update((x) => ({ ...x, monte_carlo: { ...x.monte_carlo, margin_sd: v ?? 0 } }))} /></Labeled>
            <Labeled label="WACC sd (%)"><NumInput label="WACC sd" value={m.monte_carlo.wacc_sd} scale={100} onChange={(v) => update((x) => ({ ...x, monte_carlo: { ...x.monte_carlo, wacc_sd: v ?? 0 } }))} /></Labeled>
            <Labeled label="Terminal growth sd (%)"><NumInput label="Terminal sd" value={m.monte_carlo.terminal_sd} scale={100} onChange={(v) => update((x) => ({ ...x, monte_carlo: { ...x.monte_carlo, terminal_sd: v ?? 0 } }))} /></Labeled>
            <Labeled label="Seed"><NumInput label="Seed" value={m.monte_carlo.seed} onChange={(v) => update((x) => ({ ...x, monte_carlo: { ...x.monte_carlo, seed: Math.round(v ?? 0) } }))} /></Labeled>
          </div>
          <p className="mt-4 text-xs text-[color:var(--muted)]">Correlations between the shocks (-0.95 to 0.95). A few annual observations cannot estimate these, so they are stated judgements: edit them to your view.</p>
          <div className="mt-2 grid gap-3 sm:grid-cols-3">
            {CORRELATION_LABELS.map(([key, label]) => (
              <Labeled key={key} label={label}>
                <NumInput label={`Correlation ${label}`} value={m.monte_carlo.correlation[key]} onChange={(v) => update((x) => ({ ...x, monte_carlo: { ...x.monte_carlo, correlation: { ...x.monte_carlo.correlation, [key]: Math.max(-0.95, Math.min(0.95, v ?? 0)) } } }))} />
              </Labeled>
            ))}
          </div>
          <label className="mt-3 flex items-center gap-2 text-xs text-[color:var(--muted)]">
            <input type="checkbox" checked={m.monte_carlo.independent} onChange={(e) => update((x) => ({ ...x, monte_carlo: { ...x.monte_carlo, independent: e.target.checked } }))} />
            Run with independent shocks (ignore the correlations)
          </label>
        </Panel>
      </div>
    </div>
  );
}

function OptionsEditor({ m, update }: { m: ModelInputs; update: (fn: (m: ModelInputs) => ModelInputs) => void }) {
  const opts = m.bridge.options || [];
  const set = (list: { count: number; strike: number }[]) => update((x) => ({ ...x, bridge: { ...x.bridge, options: list } }));
  return (
    <div className="mt-3">
      <p className="text-xs text-[color:var(--muted)]">Options and convertibles (treasury stock method)</p>
      {opts.map((o, i) => (
        <div key={i} className="mt-1 flex items-center gap-2">
          <NumInput label={`Option tranche ${i + 1} count`} value={o.count} onChange={(v) => set(opts.map((r, j) => (j === i ? { ...r, count: v ?? 0 } : r)))} />
          <span className="text-xs text-[color:var(--dim)]">at</span>
          <NumInput label={`Option tranche ${i + 1} strike`} value={o.strike} onChange={(v) => set(opts.map((r, j) => (j === i ? { ...r, strike: v ?? 0 } : r)))} />
          <button type="button" className="btn btn-ghost !px-2 !py-1 text-xs" onClick={() => set(opts.filter((_, j) => j !== i))}>Remove</button>
        </div>
      ))}
      <button type="button" className="btn btn-ghost mt-1 !py-1 text-xs" onClick={() => set([...opts, { count: 0, strike: 0 }])}>Add a tranche</button>
    </div>
  );
}

// ── Statements ────────────────────────────────────────────────────────────────

type Row = [key: string, label: string, kind?: "bold" | "pct" | "mult" | "check"];
const IS_ROWS: Row[] = [["revenue", "Revenue", "bold"], ["growth", "Growth", "pct"], ["cogs", "Cost of sales"], ["gross_profit", "Gross profit", "bold"],
  ["gross_margin", "Gross margin", "pct"], ["opex", "Operating costs"], ["ebitda", "EBITDA", "bold"], ["ebitda_margin", "EBITDA margin", "pct"],
  ["da", "D&A"], ["ebit", "EBIT", "bold"], ["interest_expense", "Interest expense"], ["interest_income", "Interest income"],
  ["ebt", "Profit before tax", "bold"], ["nol_used", "Tax losses used"], ["tax", "Income tax"], ["net_income", "Net income", "bold"]];
const BS_ROWS: Row[] = [["cash", "Cash"], ["receivables", "Receivables"], ["inventory", "Inventory"], ["other_current_assets", "Other current assets"],
  ["ppe", "PP&E"], ["other_noncurrent_assets", "Other non-current assets"], ["total_assets", "Total assets", "bold"],
  ["payables", "Payables"], ["other_current_liabilities", "Other current liabilities"], ["debt", "Term debt"], ["revolver", "Revolver"],
  ["other_noncurrent_liabilities", "Other non-current liabilities"], ["total_liabilities", "Total liabilities", "bold"],
  ["equity", "Shareholders' equity", "bold"], ["balance_check", "Check (0 = balanced)", "check"]];
const CF_ROWS: Row[] = [["net_income", "Net income"], ["da", "D&A"], ["change_nwc", "Increase in working capital"],
  ["cash_from_operations", "Cash from operations", "bold"], ["capex", "Capex"], ["cash_from_investing", "Cash from investing", "bold"],
  ["change_debt", "Term debt issued (repaid)"], ["revolver_draw", "Revolver drawn"], ["revolver_repay", "Revolver repaid"],
  ["dividends", "Dividends"], ["cash_from_financing", "Cash from financing", "bold"], ["net_change_cash", "Net change in cash", "bold"]];
const FCF_ROWS: Row[] = [["ebit", "EBIT"], ["operating_taxes", "Operating taxes"], ["nopat", "NOPAT", "bold"], ["da", "D&A"],
  ["capex", "Capex"], ["change_nwc", "Increase in working capital"], ["fcff", "Free cash flow to the firm", "bold"],
  ["fcfe", "Free cash flow to equity", "bold"], ["roic", "ROIC", "pct"], ["net_debt_to_ebitda", "Net debt / EBITDA", "mult"],
  ["interest_cover", "EBIT / interest", "mult"]];

function baseColumn(out: ModelOutput): Record<string, number | null> {
  const h = out.historicals[out.historicals.length - 1] as Record<string, number | undefined>;
  const o = out.projection.opening;
  const rev = h.revenue ?? null;
  const gp = rev != null && h.cogs != null ? rev - h.cogs : null;
  const ebitda = gp != null && h.opex != null ? gp - h.opex : null;
  const ebit = ebitda != null && h.da != null ? ebitda - h.da : null;
  const assets = ["cash", "receivables", "inventory", "other_current_assets", "ppe", "other_noncurrent_assets"].reduce((s, k) => s + (Number(o[k]) || 0), 0);
  const liabs = ["payables", "other_current_liabilities", "debt", "revolver", "other_noncurrent_liabilities"].reduce((s, k) => s + (Number(o[k]) || 0), 0);
  const ebt = ebit != null ? ebit - (h.interest_expense ?? 0) + (h.interest_income ?? 0) : null;
  return { ...h, ...o, revenue: rev, gross_profit: gp, ebitda, ebit, ebt, gross_margin: gp != null && rev ? gp / rev : null,
    ebitda_margin: ebitda != null && rev ? ebitda / rev : null, total_assets: assets, total_liabilities: liabs, balance_check: 0 } as Record<string, number | null>;
}

function StatementTable({ title, rows, out, div, showBase = true }: { title: string; rows: Row[]; out: ModelOutput; div: number; showBase?: boolean }) {
  const base = baseColumn(out);
  const cell = (v: number | null | undefined, kind?: Row[2]) =>
    kind === "pct" ? pct(v) : kind === "mult" ? mult(v) : kind === "check" ? (v != null && Math.abs(v) < 1e-3 ? "0" : amount(v, 1, 2)) : amount(v, div, div === 1 ? 0 : 1);
  return (
    <Panel title={title}>
      <div className="overflow-x-auto">
        <table className="w-full min-w-[640px] text-[0.8125rem]">
          <thead><tr className="text-left text-[color:var(--muted)]"><th className="py-1.5 pr-3 font-normal" />
            {showBase && <th className="py-1.5 pr-3 text-right font-normal">{out.base_year}A</th>}
            {out.projection.years.map((y) => <th key={y.year} className="py-1.5 pr-3 text-right font-normal">{y.year}E</th>)}</tr></thead>
          <tbody>{rows.map(([k, label, kind]) => (
            <tr key={k} className={`border-t hairline ${kind === "bold" ? "font-semibold" : ""}`}>
              <td className="py-1 pr-3">{label}</td>
              {showBase && <td className="kbd py-1 pr-3 text-right text-[color:var(--muted)]">{k in base ? cell(base[k], kind) : ""}</td>}
              {out.projection.years.map((y: ProjYear) => <td key={y.year} className="kbd py-1 pr-3 text-right">{cell(y[k] as number | null, kind)}</td>)}
            </tr>))}</tbody>
        </table>
      </div>
    </Panel>
  );
}

function Statements({ out, div }: { out: ModelOutput; div: number }) {
  return (
    <div className="grid gap-4">
      <StatementTable title="Income statement" rows={IS_ROWS} out={out} div={div} />
      <StatementTable title="Balance sheet" rows={BS_ROWS} out={out} div={div} />
      <StatementTable title="Cash flow statement" rows={CF_ROWS} out={out} div={div} showBase={false} />
      <StatementTable title="Free cash flow and returns" rows={FCF_ROWS} out={out} div={div} showBase={false} />
    </div>
  );
}

// ── Valuation ─────────────────────────────────────────────────────────────────

function KV({ rows }: { rows: [string, string, boolean?][] }) {
  return (
    <table className="w-full text-[0.8125rem]"><tbody>
      {rows.map(([k, v, bold]) => <tr key={k} className={`border-t hairline ${bold ? "font-semibold" : ""}`}><td className="py-1 pr-3">{k}</td><td className="kbd py-1 text-right">{v}</td></tr>)}
    </tbody></table>
  );
}

function Valuation({ out, div }: { out: ModelOutput; div: number }) {
  const w = out.cost_of_capital as Record<string, number | null> & { synthetic_rating: string | null };
  const d = out.dcf;
  const b = out.bridge as Record<string, number | null | undefined>;
  const cur = out.currency;
  const a = (v: number | null | undefined) => amount(v, div, div === 1 ? 0 : 1);
  return (
    <div className="grid gap-4">
      <div className="grid gap-4 lg:grid-cols-3">
        <Panel title="Cost of capital">
          <KV rows={[["Unlevered beta", (w.unlevered_beta ?? 0).toFixed(2)], ["Debt / equity", pct(w.debt_to_equity)], ["Levered beta", (w.levered_beta ?? 0).toFixed(2)],
            ["Cost of equity (US dollar)", pct(w.cost_of_equity_usd)], ["Cost of equity", pct(w.cost_of_equity), true],
            ["Interest cover (year 1)", mult(w.interest_cover)], ["Synthetic rating", w.synthetic_rating ? `${w.synthetic_rating} (+${pct(w.default_spread, 2)})` : "Entered"],
            ["Pre-tax cost of debt", pct(w.pretax_cost_of_debt)], ["After-tax cost of debt", pct(w.after_tax_cost_of_debt)],
            ["Equity / debt weights", `${pct(w.equity_weight, 0)} / ${pct(w.debt_weight, 0)}`], ["WACC", pct(w.wacc), true]]} />
        </Panel>
        <Panel title="Terminal value">
          <KV rows={[["Perpetuity growth", a(d.terminal_values.gordon)], ["Value driver (RONIC)", a(d.terminal_values.value_driver)],
            ["Exit multiple", a(d.terminal_values.exit_multiple)], ["Implied exit multiple (perpetuity)", mult(d.implied_exit_multiple)],
            ["Implied growth (exit multiple)", pct(d.implied_perpetuity_growth, 2)], ["Terminal share of EV", pct(d.terminal_share, 0)],
            ["Stub: first year counted", pct(d.stub, 0)]]} />
        </Panel>
        <Panel title="Value per share by method">
          <KV rows={[...(["gordon", "value_driver", "exit_multiple"] as const).map((k) => [METHOD_NAMES[k], perShare(out.per_share_by_method[k], cur), k === d.method] as [string, string, boolean]),
            ["Probability-weighted scenarios", perShare(out.scenarios.weighted_per_share, cur)]]} />
        </Panel>
      </div>
      <Panel title="Discounted cash flow" hint={`Discounted at ${pct(d.wacc)} with ${out.dcf.rows[0] && out.dcf.rows[0].time < out.dcf.rows[0].fraction ? "mid-year" : "year-end"} timing.`}>
        <div className="overflow-x-auto">
          <table className="w-full min-w-[560px] text-[0.8125rem]">
            <thead><tr className="text-left text-[color:var(--muted)]"><th className="py-1.5 font-normal" />{d.rows.map((r) => <th key={r.year} className="py-1.5 pr-3 text-right font-normal">{r.year}E</th>)}</tr></thead>
            <tbody>
              {([["FCFF counted", (r) => a(r.fcff)], ["Fraction of year", (r) => r.fraction.toFixed(2)], ["Discount period", (r) => r.time.toFixed(2)],
                ["Discount factor", (r) => r.discount_factor.toFixed(4)], ["Present value", (r) => a(r.pv)]] as [string, (r: ModelOutput["dcf"]["rows"][0]) => string][]).map(([label, f]) => (
                <tr key={label} className="border-t hairline"><td className="py-1 pr-3">{label}</td>{d.rows.map((r) => <td key={r.year} className="kbd py-1 pr-3 text-right">{f(r)}</td>)}</tr>))}
            </tbody>
          </table>
        </div>
      </Panel>
      <Panel title="Enterprise value to equity value">
        <KV rows={[["Present value of forecast FCFF", a(d.pv_forecast)], ["Present value of terminal value", a(d.pv_terminal[d.method])],
          ["Enterprise value", a(b.enterprise_value), true], ["Plus cash", a(b.cash)], ["Plus non-operating investments", a(b.investments)],
          ["Less debt", a(b.debt)], ["Less lease liabilities", a(b.leases)], ["Less minority interest", a(b.minority_interest)],
          ["Less preferred equity", a(b.preferred)], ["Less pension deficit", a(b.pensions)], ["Equity value", a(b.equity_value), true],
          ["Diluted shares", amount(b.diluted_shares)], ["Value per share", perShare(b.per_share, cur), true]]} />
        {out.bridge.note && <p className="mt-2 text-xs text-[color:var(--muted)]">{out.bridge.note}</p>}
      </Panel>
    </div>
  );
}

// ── Risk ──────────────────────────────────────────────────────────────────────

function HeatGrid({ title, rows, cols, grid, rowFmt, colFmt, centre, rowLabel, colLabel }: {
  title: string; rows: number[]; cols: number[]; grid: (number | null)[][]; rowFmt: (v: number) => string; colFmt: (v: number) => string;
  centre: number | null; rowLabel: string; colLabel: string;
}) {
  const flat = grid.flat().filter((v): v is number => v != null);
  const lo = Math.min(...flat), hi = Math.max(...flat);
  const tone = (v: number | null) => {
    if (v == null || centre == null || hi === lo) return undefined;
    const t = v >= centre ? (v - centre) / Math.max(1e-9, hi - centre) : -(centre - v) / Math.max(1e-9, centre - lo);
    return t >= 0 ? `rgba(34,139,94,${(0.08 + 0.3 * t).toFixed(2)})` : `rgba(192,57,43,${(0.08 + 0.3 * -t).toFixed(2)})`;
  };
  return (
    <Panel title={title}>
      <table className="w-full text-[0.8125rem]">
        <thead><tr><th className="py-1 pr-2 text-left text-xs font-normal text-[color:var(--muted)]">{rowLabel} \ {colLabel}</th>
          {cols.map((c) => <th key={c} className="py-1 pr-2 text-right text-xs font-normal text-[color:var(--muted)]">{colFmt(c)}</th>)}</tr></thead>
        <tbody>{rows.map((r, i) => (
          <tr key={r}><td className="py-1 pr-2 text-xs text-[color:var(--muted)]">{rowFmt(r)}</td>
            {grid[i].map((v, j) => <td key={j} className={`kbd py-1 pr-2 text-right ${i === 2 && j === 2 ? "font-semibold" : ""}`} style={{ background: tone(v) }}>{perShare(v)}</td>)}</tr>))}</tbody>
      </table>
    </Panel>
  );
}

function Risk({ out, price }: { out: ModelOutput; price: number | null }) {
  const s = out.sensitivities;
  const signed = (v: number) => `${v > 0 ? "+" : ""}${(v * 100).toFixed(0)}%`;
  const mc = out.monte_carlo;
  return (
    <div className="grid gap-4">
      <FootballField rows={out.football_field} price={price} current={out.bridge.per_share ?? null} currency={out.currency} />
      <div className="grid gap-4 lg:grid-cols-3">
        <HeatGrid title="WACC by terminal growth" rows={s.wacc} cols={s.growth} grid={s.wacc_by_growth} rowFmt={(v) => pct(v)} colFmt={(v) => pct(v)}
          centre={s.wacc_by_growth[2]?.[2] ?? null} rowLabel="WACC" colLabel="g" />
        <HeatGrid title="WACC by exit multiple" rows={s.wacc} cols={s.exit_multiple} grid={s.wacc_by_exit_multiple} rowFmt={(v) => pct(v)} colFmt={(v) => mult(v)}
          centre={s.wacc_by_exit_multiple[2]?.[2] ?? null} rowLabel="WACC" colLabel="Exit" />
        <HeatGrid title="Revenue growth by gross margin" rows={s.growth_shift} cols={s.margin_shift} grid={s.growth_by_margin} rowFmt={signed} colFmt={signed}
          centre={s.growth_by_margin[2]?.[2] ?? null} rowLabel="Growth" colLabel="Margin" />
      </div>
      <div className="grid gap-4 lg:grid-cols-2">
        <Panel title="Scenarios">
          <table className="w-full text-[0.8125rem]">
            <thead><tr className="text-left text-[color:var(--muted)]"><th className="font-normal">Scenario</th><th className="text-right font-normal">Probability</th><th className="text-right font-normal">WACC</th><th className="text-right font-normal">Final EBITDA margin</th><th className="text-right font-normal">Value per share</th></tr></thead>
            <tbody>{out.scenarios.rows.map((r) => (
              <tr key={r.name} className="border-t hairline"><td className="py-1">{r.name}</td><td className="kbd text-right">{pct(r.probability, 0)}</td><td className="kbd text-right">{pct(r.wacc)}</td>
                <td className="kbd text-right">{pct(r.ebitda_margin_final)}</td><td className="kbd text-right font-semibold">{perShare(r.per_share)}</td></tr>))}
              <tr className="border-t hairline font-semibold"><td className="py-1">Probability-weighted</td><td className="kbd text-right">{pct(out.scenarios.probability_total, 0)}</td><td /><td /><td className="kbd text-right">{perShare(out.scenarios.weighted_per_share)}</td></tr>
            </tbody>
          </table>
        </Panel>
        {out.locked?.includes("monte_carlo") ? (
          <Locked title="Monte Carlo simulation">Thousands of runs that shock growth, margins, WACC and terminal growth together, giving a value range, percentiles and the probability the value beats the share price.</Locked>
        ) : (
        <Panel title="Monte Carlo simulation" hint={mc?.valid ? `${mc.valid.toLocaleString()} valid runs of ${mc.runs.toLocaleString()}` : undefined}>
          {mc?.percentiles && mc.histogram ? (
            <>
              <Histogram hist={mc.histogram} price={price} />
              <div className="mt-3 grid grid-cols-4 gap-2 text-center text-[0.75rem]">
                {(["5", "25", "50", "75", "95"] as const).slice(0, 4).map((q) => <div key={q}><p className="text-[color:var(--muted)]">P{q}</p><p className="kbd font-semibold">{perShare(mc.percentiles![q])}</p></div>)}
              </div>
              <p className="mt-2 text-[0.75rem] text-[color:var(--muted)]">
                Mean {perShare(mc.mean)}, 95th percentile {perShare(mc.percentiles["95"])}.
                {mc.probability_above_price != null && ` Probability the value exceeds the share price: ${pct(mc.probability_above_price, 0)}.`}
              </p>
              {mc.comparison && (
                <p className="mt-1 text-[0.75rem] text-[color:var(--muted)]">
                  {mc.correlated ? "Shocks are correlated. " : "Shocks are independent. "}
                  {mc.comparison.label} shocks, same seed: mean {perShare(mc.comparison.mean)}, 5th to 95th percentile {perShare(mc.comparison.p5)} to {perShare(mc.comparison.p95)}
                  (this run: {perShare(mc.percentiles["5"])} to {perShare(mc.percentiles["95"])}).
                </p>
              )}
            </>
          ) : <p className="text-sm text-[color:var(--muted)]">Set runs above zero to simulate.</p>}
        </Panel>
        )}
      </div>
    </div>
  );
}

function FootballField({ rows, price, current, currency }: { rows: ModelOutput["football_field"]; price: number | null; current: number | null; currency: string }) {
  if (!rows.length) return null;
  const vals = rows.flatMap((r) => [r.low, r.high]).concat(price ? [price] : [], current ? [current] : []);
  const lo = Math.min(...vals) * 0.95, hi = Math.max(...vals) * 1.05;
  // L: method names; G: a gutter for the low-value labels so they never meet the names; R: room for the high labels.
  const W = 1000, L = 330, G = 60, R = 60, H = rows.length * 34 + 40;
  const x = (v: number) => L + G + ((v - lo) / (hi - lo)) * (W - L - G - R);
  return (
    <Panel title="Football field" hint={`Value per share by method, ${currency}. The dashed line is the share price.`}>
      <svg viewBox={`0 0 ${W} ${H}`} className="w-full" role="img" aria-label="Football field of value per share by method">
        {price != null && price > 0 && (
          <g><line x1={x(price)} x2={x(price)} y1="4" y2={H - 22} stroke="#C9A227" strokeWidth="2" strokeDasharray="6 4" />
            <text x={x(price)} y={H - 6} textAnchor="middle" fontSize="12" fill="#C9A227">Price {price.toFixed(2)}</text></g>
        )}
        {rows.map((r, i) => {
          const y = 14 + i * 34;
          return (
            <g key={r.label}>
              <text x={L - 10} y={y + 15} textAnchor="end" fontSize="13" fill="currentColor" opacity="0.8">{r.label}</text>
              <rect x={x(r.low)} y={y + 3} width={Math.max(2, x(r.high) - x(r.low))} height="18" rx="3" fill="#2F6F8F" opacity="0.75" />
              {r.mid != null && <line x1={x(r.mid)} x2={x(r.mid)} y1={y} y2={y + 24} stroke="currentColor" strokeWidth="2" />}
              <text x={x(r.low) - 4} y={y + 16} textAnchor="end" fontSize="11" fill="currentColor" opacity="0.6">{r.low.toFixed(2)}</text>
              <text x={x(r.high) + 4} y={y + 16} fontSize="11" fill="currentColor" opacity="0.6">{r.high.toFixed(2)}</text>
            </g>
          );
        })}
      </svg>
    </Panel>
  );
}

function Histogram({ hist, price }: { hist: { start: number; width: number; counts: number[] }; price: number | null }) {
  const W = 600, H = 180, max = Math.max(1, ...hist.counts);
  const bw = W / hist.counts.length;
  const end = hist.start + hist.width * hist.counts.length;
  const px = price != null && price >= hist.start && price <= end ? ((price - hist.start) / (end - hist.start)) * W : null;
  return (
    <svg viewBox={`0 0 ${W} ${H + 20}`} className="w-full" role="img" aria-label="Distribution of simulated value per share">
      {hist.counts.map((c, i) => <rect key={i} x={i * bw + 1} y={H - (c / max) * H} width={bw - 2} height={(c / max) * H} fill="#2F6F8F" opacity="0.7" />)}
      {px != null && <line x1={px} x2={px} y1="0" y2={H} stroke="#C9A227" strokeWidth="2" strokeDasharray="5 4" />}
      <text x="0" y={H + 16} fontSize="12" fill="currentColor" opacity="0.6">{hist.start.toFixed(2)}</text>
      <text x={W} y={H + 16} fontSize="12" textAnchor="end" fill="currentColor" opacity="0.6">{end.toFixed(2)}</text>
    </svg>
  );
}

// ── Comparables and LBO ───────────────────────────────────────────────────────

function MultiplesEditor({ title, rows, keys, onChange }: { title: string; rows: Multiples[]; keys: ("ev_ebitda" | "ev_sales" | "pe" | "pb")[]; onChange: (r: Multiples[]) => void }) {
  return (
    <Panel title={title}>
      <table className="w-full text-[0.8125rem]">
        <thead><tr className="text-left text-[color:var(--muted)]"><th className="font-normal">Name</th>{keys.map((k) => <th key={k} className="font-normal">{MULTIPLE_NAMES[k]}</th>)}<th /></tr></thead>
        <tbody>{rows.map((r, i) => (
          <tr key={i}>
            <td className="py-1 pr-2"><input aria-label={`${title} ${i + 1} name`} className="field !py-1 text-[0.8125rem]" value={r.name} onChange={(e) => onChange(rows.map((x, j) => (j === i ? { ...x, name: e.target.value } : x)))} /></td>
            {keys.map((k) => <td key={k} className="py-1 pr-2"><NumInput label={`${r.name || title} ${MULTIPLE_NAMES[k]}`} value={r[k] ?? null} allowEmpty onChange={(v) => onChange(rows.map((x, j) => (j === i ? { ...x, [k]: v } : x)))} /></td>)}
            <td><button type="button" className="btn btn-ghost !px-2 !py-1 text-xs" onClick={() => onChange(rows.filter((_, j) => j !== i))}>Remove</button></td>
          </tr>))}</tbody>
      </table>
      <button type="button" className="btn btn-ghost mt-2 !py-1 text-xs" onClick={() => onChange([...rows, { name: "" }])}>Add a row</button>
    </Panel>
  );
}

function Relative({ out, m, update, div }: { out: ModelOutput; m: ModelInputs; update: (fn: (m: ModelInputs) => ModelInputs) => void; div: number }) {
  const rel = out.relative;
  const L = out.lbo;
  const lbo = m.lbo;
  const setL = (k: keyof NonNullable<ModelInputs["lbo"]>) => (v: number | null) => update((x) => ({ ...x, lbo: { ...(x.lbo || exampleInputs().lbo!), [k]: v ?? 0 } }));
  const a = (v: number | null | undefined) => amount(v, div, div === 1 ? 0 : 1);
  return (
    <div className="grid gap-4">
      <div className="grid gap-4 lg:grid-cols-2">
        <MultiplesEditor title="Trading comparables" rows={m.comps} keys={["ev_ebitda", "ev_sales", "pe", "pb"]} onChange={(r) => update((x) => ({ ...x, comps: r }))} />
        <MultiplesEditor title="Precedent transactions" rows={m.precedents} keys={["ev_ebitda", "ev_sales"]} onChange={(r) => update((x) => ({ ...x, precedents: r }))} />
      </div>
      {(rel.comps.length > 0 || rel.precedents.length > 0) && (
        <Panel title="Implied value per share" hint="Interquartile multiples applied to base-year figures; EV multiples go through the same equity bridge as the DCF.">
          <table className="w-full text-[0.8125rem]">
            <thead><tr className="text-left text-[color:var(--muted)]"><th className="font-normal">Basis</th><th className="text-right font-normal">Peers</th><th className="text-right font-normal">25th / median / 75th</th><th className="text-right font-normal">Value per share</th></tr></thead>
            <tbody>{[...rel.comps.map((r) => ["Trading", r] as const), ...rel.precedents.map((r) => ["Transactions", r] as const)].map(([kind, r]) => (
              <tr key={kind + r.multiple} className="border-t hairline"><td className="py-1">{kind}, {MULTIPLE_NAMES[r.multiple]}</td><td className="kbd text-right">{r.peers}</td>
                <td className="kbd text-right">{mult(r.low)} / {mult(r.median)} / {mult(r.high)}</td>
                <td className="kbd text-right">{perShare(r.per_share_low)} – {perShare(r.per_share_high)} <span className="font-semibold">({perShare(r.per_share_median)})</span></td></tr>))}</tbody>
          </table>
        </Panel>
      )}
      {out.locked?.includes("lbo") && (
        <Locked title="LBO returns">A sponsor case on this company: entry and exit multiples, leverage, a debt schedule with cash sweep, IRR and money multiple, and an IRR grid. Your LBO inputs below are kept.</Locked>
      )}
      <Panel title="LBO returns" hint="A sponsor buys at the entry multiple of base-year EBITDA, sweeps free cash flow to debt, and exits at the exit multiple.">
        <label className="flex items-center gap-2 text-sm"><input type="checkbox" checked={!!lbo?.enabled}
          onChange={(e) => update((x) => ({ ...x, lbo: { ...(x.lbo || exampleInputs().lbo!), enabled: e.target.checked } }))} /> Include an LBO case</label>
        {lbo?.enabled && (
          <div className="mt-3 grid gap-3 sm:grid-cols-4 lg:grid-cols-7">
            <Labeled label="Entry EV/EBITDA"><NumInput label="LBO entry multiple" value={lbo.entry_multiple} onChange={setL("entry_multiple")} /></Labeled>
            <Labeled label="Exit EV/EBITDA"><NumInput label="LBO exit multiple" value={lbo.exit_multiple} onChange={setL("exit_multiple")} /></Labeled>
            <Labeled label="Debt / EBITDA"><NumInput label="LBO leverage" value={lbo.leverage} onChange={setL("leverage")} /></Labeled>
            <Labeled label="Interest rate (%)"><NumInput label="LBO interest" value={lbo.interest_rate} scale={100} onChange={setL("interest_rate")} /></Labeled>
            <Labeled label="Hold (years)"><NumInput label="LBO hold" value={lbo.hold_years} onChange={(v) => setL("hold_years")(Math.round(v ?? 1))} /></Labeled>
            <Labeled label="Fees (% of EV)"><NumInput label="LBO fees" value={lbo.fees_pct} scale={100} onChange={setL("fees_pct")} /></Labeled>
            <Labeled label="Cash sweep (%)"><NumInput label="LBO sweep" value={lbo.sweep} scale={100} onChange={setL("sweep")} /></Labeled>
          </div>
        )}
        {L && !L.error && (
          <div className="mt-4 grid gap-4 lg:grid-cols-3">
            <KV rows={[["Entry enterprise value", a(L.entry_ev)], ["Debt raised", a(L.entry_debt)], ["Sponsor equity", a(L.entry_equity), true],
              ["Exit enterprise value", a(L.exit_ev)], ["Debt at exit", a(L.exit_debt)], ["Cash at exit", a(L.exit_cash)], ["Equity at exit", a(L.exit_equity), true],
              ["Money multiple", mult(L.moic, 2), true], ["IRR", pct(L.irr), true]]} />
            <div className="overflow-x-auto lg:col-span-2">
              <table className="w-full text-[0.8125rem]">
                <thead><tr className="text-left text-[color:var(--muted)]"><th className="font-normal">Year</th><th className="text-right font-normal">EBITDA</th><th className="text-right font-normal">Interest</th><th className="text-right font-normal">Levered FCF</th><th className="text-right font-normal">Debt</th><th className="text-right font-normal">Debt/EBITDA</th></tr></thead>
                <tbody>{L.schedule.map((y) => <tr key={y.year} className="border-t hairline"><td className="py-1">{y.year}</td><td className="kbd text-right">{a(y.ebitda)}</td><td className="kbd text-right">{a(y.interest)}</td><td className="kbd text-right">{a(y.levered_fcf)}</td><td className="kbd text-right">{a(y.debt)}</td><td className="kbd text-right">{mult(y.debt_to_ebitda)}</td></tr>)}</tbody>
              </table>
              <p className="mt-3 text-xs text-[color:var(--muted)]">IRR by entry (rows) and exit (columns) multiple</p>
              <table className="mt-1 text-[0.8125rem]"><thead><tr><th />{L.exit_multiples.map((x) => <th key={x} className="px-3 text-right text-xs font-normal text-[color:var(--muted)]">{mult(x)}</th>)}</tr></thead>
                <tbody>{L.entry_multiples.map((e, i) => <tr key={e}><td className="pr-3 text-xs text-[color:var(--muted)]">{mult(e)}</td>{L.irr_grid[i].map((v, j) => <td key={j} className="kbd px-3 text-right">{pct(v)}</td>)}</tr>)}</tbody></table>
            </div>
          </div>
        )}
        {L?.error && <p className="mt-2 text-sm text-[color:var(--muted)]">{L.error}</p>}
      </Panel>
      {out.bank && !out.bank.error && (
        <Panel title="Banks and insurers">
          <KV rows={[["Cost of equity", pct(out.bank.cost_of_equity)], ["Value per share: excess return", perShare(out.bank.per_share_excess_return), true],
            ["Value per share: dividend discount", perShare(out.bank.per_share_ddm)], ["Justified price / book", mult(out.bank.justified_pb, 2)],
            ["Implied price / book", mult(out.bank.implied_pb, 2)]]} />
        </Panel>
      )}
    </div>
  );
}

// ── Checks ────────────────────────────────────────────────────────────────────

function Checks({ out }: { out: ModelOutput }) {
  const order = { error: 0, warning: 1, ok: 2 } as const;
  const list = useMemo(() => [...out.checks].sort((a, b) => order[a.severity] - order[b.severity]), [out.checks]); // eslint-disable-line react-hooks/exhaustive-deps
  return (
    <Panel title="Model checks" hint="Integrity checks on the statements, and judgement checks on the valuation. Warnings are worth a look; failures need fixing.">
      <ul className="divide-y hairline">
        {list.map((c) => (
          <li key={c.name} className="flex gap-3 py-2 text-[0.8125rem]">
            <span className={`tag shrink-0 ${c.passed ? "text-verified" : c.severity === "warning" ? "text-[color:var(--warning,#b7791f)]" : "text-[color:var(--danger,#c0392b)]"}`}>
              {c.passed ? "Pass" : c.severity === "warning" ? "Warning" : "Fail"}
            </span>
            <span><span className="font-medium">{c.name}.</span> <span className="text-[color:var(--muted)]">{c.detail}</span></span>
          </li>
        ))}
      </ul>
    </Panel>
  );
}

// ── Evidence ──────────────────────────────────────────────────────────────────

const METRIC_NAMES: Record<string, string> = { revenue: "Revenue", ebitda: "EBITDA", net_income: "Net income" };

function usdShort(v: number | null | undefined): string {
  if (v == null || !Number.isFinite(v)) return "–";
  const a = Math.abs(v);
  return a >= 1e9 ? `$${(v / 1e9).toFixed(2)}bn` : a >= 1e6 ? `$${(v / 1e6).toFixed(1)}m` : `$${Math.round(v / 1e3)}k`;
}

function regValue(r: RegisterRow, v: number | null): string {
  if (v == null) return "–";
  return r.kind === "days" ? `${v.toFixed(0)} days` : r.kind === "x" ? mult(v) : r.kind === "beta" ? v.toFixed(2) : pct(v);
}

function Th({ children, right = false }: { children: ReactNode; right?: boolean }) {
  return <th className={`py-1.5 pr-3 font-medium ${right ? "text-right" : "text-left"}`}>{children}</th>;
}

function Evidence({ out, div }: { out: ModelOutput; div: number }) {
  const r = out.historical_review, reg = out.assumptions, pc = out.peer_capital, pb = out.precedent_benchmark, v = out.validation;
  return (
    <div className="space-y-5" data-testid="evidence">
      {out.ltm && <LtmPanel out={out} div={div} />}
      {(out.debt_schedule || out.leases) && <DebtPanel out={out} div={div} />}
      {r && (
        <Panel title="Historical statements" hint={r.note}>
          <p className="mb-3 text-[0.8125rem]">
            <span className="font-semibold">{pct(r.completeness, 0)}</span> of the core lines given across {r.years.length} year(s).{" "}
            Income statement {r.income_tested ? (r.income_ties ? "ties to net income in every year tested." : "does not tie in every year: see below.") : "not tested (lines missing)."}{" "}
            Balance sheet {r.balance_tested ? (r.balance_ties ? "balances in every year tested." : "does not balance in every year.") : "not tested."}
          </p>
          <div className="overflow-x-auto">
            <table className="w-full text-[0.8125rem]" data-testid="historical-review">
              <thead className="text-[color:var(--muted)]"><tr><Th>Year</Th><Th right>Lines given</Th><Th right>Income statement gap</Th><Th right>Balance sheet gap</Th><Th right>Cash change not explained</Th><Th>Missing</Th></tr></thead>
              <tbody>
                {r.years.map((y) => (
                  <tr key={y.year} className="border-t hairline">
                    <td className="py-1 pr-3">{y.year}</td>
                    <td className="kbd py-1 pr-3 text-right">{y.provided} / {y.of}</td>
                    <td className={`kbd py-1 pr-3 text-right ${y.income_gap_pct != null && Math.abs(y.income_gap_pct) > 0.02 ? "text-[color:var(--warning,#b7791f)]" : ""}`}>
                      {y.income_gap_pct == null ? "–" : `${amount(y.income_gap, div, 2)} (${pct(y.income_gap_pct)} of revenue)`}
                    </td>
                    <td className="kbd py-1 pr-3 text-right" title={y.balance_basis ? `Tested on ${y.balance_basis}` : undefined}>
                      {y.balance_gap_pct == null ? "–" : `${pct(y.balance_gap_pct, 2)} of assets`}
                    </td>
                    <td className="kbd py-1 pr-3 text-right">{y.cash_unexplained_pct == null ? "–" : `${pct(y.cash_unexplained_pct)} of revenue`}</td>
                    <td className="py-1 text-[color:var(--muted)]">{y.missing.length ? y.missing.join(", ") : "None"}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          {r.issues.length > 0 && <ul className="mt-3 list-disc space-y-1 pl-5 text-[0.8125rem] text-[color:var(--muted)]">{r.issues.map((i) => <li key={i}>{i}</li>)}</ul>}
        </Panel>
      )}
      {reg && (
        <Panel title="Assumption register" hint="Every driver against the company's own record, with where the figure came from. A flag means the forecast leaves the range the company has reported.">
          <div className="overflow-x-auto">
            <table className="w-full text-[0.8125rem]" data-testid="assumption-register">
              <thead className="text-[color:var(--muted)]"><tr><Th>Assumption</Th><Th right>Forecast</Th><Th right>Company record</Th><Th>Basis and source</Th></tr></thead>
              <tbody>
                {reg.rows.map((x) => (
                  <tr key={x.key} className="border-t hairline align-top">
                    <td className="py-1 pr-3">{x.label}{x.flag && <span className="tag ml-2 text-[color:var(--warning,#b7791f)]">Outside record</span>}</td>
                    <td className="kbd py-1 pr-3 text-right">{x.first === x.last ? regValue(x, x.first) : `${regValue(x, x.first)} → ${regValue(x, x.last)}`}</td>
                    <td className="kbd py-1 pr-3 text-right">{x.hist_avg == null ? "–" : `${regValue(x, x.hist_avg)} avg (${regValue(x, x.hist_low)} to ${regValue(x, x.hist_high)}, ${x.hist_years.length} yr)`}</td>
                    <td className="py-1">
                      <span className={x.basis === "Placeholder" ? "text-[color:var(--warning,#b7791f)]" : ""}>{x.basis}</span>
                      {(x.source || x.detail) && <span className="block text-[0.75rem] text-[color:var(--muted)]">{[x.source, x.detail].filter(Boolean).join(". ")}</span>}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Panel>
      )}
      <Panel title="Peer set: beta and capital structure" hint={pc?.note}>
        {!pc || !pc.rows.length ? (
          <p className="text-[0.8125rem] text-[color:var(--muted)]">No peer set. Load a listed company to measure its sector peers&apos; betas and capital structures.</p>
        ) : (
          <>
            <p className="mb-3 text-[0.8125rem]">
              {pc.betas} measured beta(s): median unlevered <span className="kbd font-semibold">{pc.median_unlevered_beta?.toFixed(2) ?? "–"}</span>
              {pc.q1_unlevered_beta != null && <> (interquartile {pc.q1_unlevered_beta.toFixed(2)} to {pc.q3_unlevered_beta?.toFixed(2)})</>}.
              {" "}Median debt / capital <span className="kbd font-semibold">{pct(pc.median_debt_weight, 0)}</span> across {pc.structures} peer(s).
            </p>
            <div className="overflow-x-auto">
              <table className="w-full text-[0.8125rem]" data-testid="peer-capital">
                <thead className="text-[color:var(--muted)]"><tr><Th>Peer</Th><Th right>Levered beta</Th><Th right>R²</Th><Th right>Weeks</Th><Th right>Debt / capital</Th><Th right>Unlevered</Th><Th right>EV/EBITDA</Th><Th right>EV/Sales</Th></tr></thead>
                <tbody>
                  {pc.rows.map((p) => (
                    <tr key={`${p.exchange}:${p.symbol}:${p.name}`} className="border-t hairline">
                      <td className="py-1 pr-3">{p.name}<span className="ml-1 text-[0.75rem] text-[color:var(--muted)]">{p.exchange?.toUpperCase()} {p.symbol}</span>
                        {p.beta_note && <span className="block text-[0.75rem] text-[color:var(--muted)]">No beta: {p.beta_note}</span>}</td>
                      <td className="kbd py-1 pr-3 text-right">{p.levered_beta?.toFixed(2) ?? "–"}</td>
                      <td className="kbd py-1 pr-3 text-right">{p.beta_r2 != null ? p.beta_r2.toFixed(2) : "–"}</td>
                      <td className="kbd py-1 pr-3 text-right">{p.beta_weeks ?? "–"}</td>
                      <td className="kbd py-1 pr-3 text-right">{pct(p.debt_weight, 0)}</td>
                      <td className="kbd py-1 pr-3 text-right">{p.unlevered_beta != null ? p.unlevered_beta.toFixed(2) : "–"}</td>
                      <td className="kbd py-1 pr-3 text-right">{mult(p.ev_ebitda)}</td>
                      <td className="kbd py-1 text-right">{mult(p.ev_sales, 2)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </>
        )}
      </Panel>
      <Panel title="Precedent transactions" hint={pb?.note}>
        {!pb || !pb.deals.length ? (
          <p className="text-[0.8125rem] text-[color:var(--muted)]">No precedent transactions in the sector on record. Enter any you know under Comparables and LBO.</p>
        ) : (
          <>
            <p className="mb-3 text-[0.8125rem]">
              {pb.deals.length} deal(s) in the sector; {pb.valued} with a value for 100% of the target{pb.valued ? <> (median {usdShort(pb.median_implied_usd)})</> : null}.
              {pb.model_ev_usd != null && <> This model&apos;s enterprise value is {usdShort(pb.model_ev_usd)}{pb.model_rank != null && <>, larger than {pct(pb.model_rank, 0)} of them</>}.</>}
            </p>
            <div className="overflow-x-auto">
              <table className="w-full text-[0.8125rem]" data-testid="precedents">
                <thead className="text-[color:var(--muted)]"><tr><Th>Date</Th><Th>Target</Th><Th>Buyer</Th><Th right>Price</Th><Th right>Stake</Th><Th right>Value of 100%</Th><Th right>Multiple</Th></tr></thead>
                <tbody>
                  {pb.deals.map((d) => (
                    <tr key={d.record ?? `${d.target}-${d.date}`} className="border-t hairline">
                      <td className="kbd py-1 pr-3">{d.date ?? "–"}</td>
                      <td className="py-1 pr-3">{d.url ? <a href={d.url} className="text-verified hover:underline">{d.target}</a> : d.target}<span className="ml-1 text-[0.75rem] text-[color:var(--muted)]">{d.country}</span></td>
                      <td className="py-1 pr-3">{d.buyer ?? "–"}</td>
                      <td className="kbd py-1 pr-3 text-right">{usdShort(d.value_usd)}</td>
                      <td className="kbd py-1 pr-3 text-right">{d.stake_pct != null ? `${d.stake_pct > 1 ? d.stake_pct : d.stake_pct * 100}%` : "–"}</td>
                      <td className="kbd py-1 pr-3 text-right" title={d.basis}>{usdShort(d.implied_value_usd)}</td>
                      <td className="kbd py-1 text-right">{d.ev_ebitda ? `${mult(d.ev_ebitda)} EBITDA` : d.ev_sales ? `${mult(d.ev_sales, 2)} sales` : "–"}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </>
        )}
      </Panel>
      <Panel title="Validation against the company's own years" hint={v?.method}>
        {!v ? (
          <p className="text-[0.8125rem] text-[color:var(--muted)]">At least three years of revenue are needed to test the forecasting method on the company&apos;s own history.</p>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-[0.8125rem]" data-testid="validation">
              <thead className="text-[color:var(--muted)]"><tr><Th>Line</Th><Th right>Mean absolute error</Th><Th right>Repeating last year</Th><Th right>Years tested</Th><Th>Year by year</Th></tr></thead>
              <tbody>
                {Object.entries(v.summary).map(([k, s]) => (
                  <tr key={k} className="border-t hairline">
                    <td className="py-1 pr-3">{METRIC_NAMES[k] ?? k}</td>
                    <td className={`kbd py-1 pr-3 text-right ${s.mape <= s.naive_mape ? "text-verified" : ""}`}>{pct(s.mape)}</td>
                    <td className="kbd py-1 pr-3 text-right">{pct(s.naive_mape)}</td>
                    <td className="kbd py-1 pr-3 text-right">{s.n}</td>
                    <td className="kbd py-1 text-[color:var(--muted)]">{v.rows.filter((x) => x.metric === k).map((x) => `${x.year}: ${x.error > 0 ? "+" : ""}${pct(x.error)}`).join(", ")}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Panel>
    </div>
  );
}

const LTM_LINES: [string, string][] = [["revenue", "Revenue"], ["ebitda", "EBITDA"], ["operating_profit", "Operating profit"],
  ["profit_before_tax", "Profit before tax"], ["profit_after_tax", "Profit after tax"]];

function LtmPanel({ out, div }: { out: ModelOutput; div: number }) {
  const L = out.ltm!;
  const base = out.historicals[out.historicals.length - 1];
  const fy: Record<string, number | undefined> = { revenue: base?.revenue, profit_after_tax: base?.net_income,
    ebitda: base && base.revenue != null ? base.revenue - (base.cogs ?? 0) - (base.opex ?? 0) : undefined };
  const ebitda = L.items.ebitda ?? (L.items.operating_profit != null && L.items.depreciation != null ? L.items.operating_profit + Math.abs(L.items.depreciation) : undefined);
  const items: Record<string, number | undefined> = { ...L.items, ebitda };
  return (
    <Panel title={`Last twelve months to ${L.period_end}`} hint={L.basis}>
      <table className="w-full text-[0.8125rem]" data-testid="ltm">
        <thead className="text-[color:var(--muted)]"><tr><Th>Line</Th><Th right>Last twelve months</Th><Th right>Base year {out.base_year}</Th><Th right>Change</Th></tr></thead>
        <tbody>
          {LTM_LINES.filter(([k]) => items[k] != null).map(([k, label]) => (
            <tr key={k} className="border-t hairline">
              <td className="py-1 pr-3">{label}</td>
              <td className="kbd py-1 pr-3 text-right">{amount(items[k] ?? null, div, 1)}</td>
              <td className="kbd py-1 pr-3 text-right">{amount(fy[k] ?? null, div, 1)}</td>
              <td className="kbd py-1 text-right">{fy[k] ? pct((items[k] as number) / (fy[k] as number) - 1) : "–"}</td>
            </tr>
          ))}
        </tbody>
      </table>
      <p className="mt-2 text-[0.75rem] text-[color:var(--muted)]">Comparables apply to {out.relative.metric_basis ?? "the base year"}.</p>
    </Panel>
  );
}

function DebtPanel({ out, div }: { out: ModelOutput; div: number }) {
  const d = out.debt_schedule, l = out.leases;
  const years = out.projection.years.map((y) => y.year);
  return (
    <Panel title="Debt maturity and leases" hint="Repayments by tranche set the model's debt repayments and, weighted by opening balances, its interest rate. The lease liability is deducted in the equity bridge (EBITDA after IFRS 16 carries no lease cost).">
      <div className="overflow-x-auto">
        <table className="w-full text-[0.8125rem]" data-testid="debt-schedule">
          <thead className="text-[color:var(--muted)]"><tr><Th>Repayments</Th><Th right>Amount</Th><Th right>Rate</Th>{years.map((y) => <Th key={y} right>{y}</Th>)}<Th right>Later</Th></tr></thead>
          <tbody>
            {d?.tranches.map((t) => (
              <tr key={t.name} className="border-t hairline align-top">
                <td className="py-1 pr-3">{t.name}<span className="block text-[0.75rem] text-[color:var(--muted)]">{t.amortisation === "bullet" ? "Bullet" : "Straight-line"}, {t.maturity_years} yr. {t.basis}</span></td>
                <td className="kbd py-1 pr-3 text-right">{amount(t.amount, div, 1)}</td>
                <td className="kbd py-1 pr-3 text-right">{pct(t.rate)}</td>
                {t.repayments.map((r, i) => <td key={i} className="kbd py-1 pr-3 text-right">{amount(r, div, 1)}</td>)}
                <td className="kbd py-1 text-right">{amount(t.beyond_horizon, div, 1)}</td>
              </tr>
            ))}
            {d && (
              <tr className="border-t hairline font-semibold">
                <td className="py-1 pr-3">Total debt</td><td className="kbd py-1 pr-3 text-right">{amount(d.total, div, 1)}</td>
                <td className="kbd py-1 pr-3 text-right">{pct(d.rate[0])}</td>
                {d.repayment.map((r, i) => <td key={i} className="kbd py-1 pr-3 text-right">{amount(r, div, 1)}</td>)}
                <td className="kbd py-1 text-right">{amount(d.beyond_horizon, div, 1)}</td>
              </tr>
            )}
            {l && (
              <tr className="border-t hairline">
                <td className="py-1 pr-3">Lease liability (principal run-off)<span className="block text-[0.75rem] text-[color:var(--muted)]">{l.basis}</span></td>
                <td className="kbd py-1 pr-3 text-right">{amount(l.balance, div, 1)}</td><td className="kbd py-1 pr-3 text-right">{pct(l.rate)}</td>
                {l.rows.map((r) => <td key={r.year} className="kbd py-1 pr-3 text-right">{amount(r.principal, div, 1)}</td>)}
                <td className="kbd py-1 text-right">{amount(l.beyond_horizon, div, 1)}</td>
              </tr>
            )}
          </tbody>
        </table>
      </div>
    </Panel>
  );
}

function TrancheEditor({ m, update }: { m: ModelInputs; update: (fn: (m: ModelInputs) => ModelInputs) => void }) {
  const rows: Tranche[] = m.debt_schedule?.tranches ?? [];
  const set = (next: Tranche[]) => update((x) => ({ ...x, debt_schedule: next.length ? { tranches: next } : null }));
  const edit = (i: number, patch: Partial<Tranche>) => set(rows.map((r, j) => (j === i ? { ...r, ...patch } : r)));
  return (
    <Panel title="Debt by tranche" hint="Optional. When tranches are entered they replace the debt repayment and interest rate drivers. Rates are percentages.">
      <table className="w-full text-[0.8125rem]">
        <thead className="text-[color:var(--muted)]"><tr><Th>Tranche</Th><Th right>Amount</Th><Th right>Rate %</Th><Th right>Years</Th><Th>Repayment</Th><Th>{""}</Th></tr></thead>
        <tbody>
          {rows.map((r, i) => (
            <tr key={i} className="border-t hairline">
              <td className="py-1 pr-2"><input className="field" aria-label={`Tranche ${i + 1} name`} value={r.name} onChange={(e) => edit(i, { name: e.target.value })} /></td>
              <td className="py-1 pr-2"><NumInput label={`Tranche ${i + 1} amount`} value={r.amount} onChange={(v) => edit(i, { amount: v ?? 0 })} /></td>
              <td className="py-1 pr-2"><NumInput label={`Tranche ${i + 1} rate`} value={r.rate} scale={100} onChange={(v) => edit(i, { rate: v ?? 0 })} /></td>
              <td className="py-1 pr-2"><NumInput label={`Tranche ${i + 1} years`} value={r.maturity_years} onChange={(v) => edit(i, { maturity_years: Math.max(1, Math.round(v ?? 1)) })} /></td>
              <td className="py-1 pr-2">
                <select className="field" aria-label={`Tranche ${i + 1} repayment`} value={r.amortisation} onChange={(e) => edit(i, { amortisation: e.target.value as Tranche["amortisation"] })}>
                  <option value="bullet">Bullet at maturity</option><option value="straight">Straight-line</option>
                </select>
              </td>
              <td className="py-1"><button type="button" className="btn btn-ghost !px-2 !py-1 text-xs" onClick={() => set(rows.filter((_, j) => j !== i))}>Remove</button></td>
            </tr>
          ))}
        </tbody>
      </table>
      <button type="button" className="btn btn-ghost mt-2 text-xs" onClick={() => set([...rows, { name: `Tranche ${rows.length + 1}`, amount: 0, rate: 0.15, maturity_years: 3, amortisation: "bullet" }])}>Add tranche</button>
    </Panel>
  );
}
