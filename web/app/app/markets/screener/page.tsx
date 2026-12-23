"use client";

import Link from "next/link";
import { useEffect, useState, type ReactNode } from "react";
import { MarketsTitle } from "../../../../components/app/MarketsNav";
import { Container } from "../../../../components/primitives";
import { ErrorNote, Field, Loading, Pagination, Table, Td, usd, words } from "../../../../components/app/ui";
import { ProBadge } from "../../../../components/app/PlanLinks";
import { ApiError } from "../../../../lib/api";
import { usePlan } from "../../../../lib/plan";
import { AFRICAN_COUNTRIES } from "../../../../lib/countries";
import { get, getFile } from "../../../../lib/market";
import { asOf, companyHref, directoryHref, quoteWhen, pct, price, tone, type Directory, type Screener } from "../../../../lib/markets-data";

const EXCHANGES: [string, string][] = [
  ["", "All exchanges"], ["jse", "Johannesburg"], ["ngx", "Nigeria"], ["egx", "Egypt"], ["nse", "Nairobi"],
  ["bvc", "Casablanca"], ["brvm", "BRVM"], ["gse", "Ghana"], ["sem", "Mauritius"], ["bvmt", "Tunis"],
  ["bse", "Botswana"], ["dse", "Dar es Salaam"], ["luse", "Lusaka"], ["mse", "Malawi"], ["nsx", "Namibia"],
  ["rse", "Rwanda"], ["zse", "Zimbabwe"], ["use", "Uganda"], ["vfex", "Victoria Falls (USD)"],
  ["bvmac", "BVMAC (Central Africa)"], ["bodiva", "Angola"], ["sgbv", "Algeria"], ["ese", "Eswatini"],
  ["merj", "Seychelles (MERJ)"], ["esx", "Ethiopia (no price feed)"],
];
const SORTS: [string, string][] = [["mcap", "Market cap"], ["chg_1d", "Today's change"], ["ytd", "YTD in USD"],
  ["value", "Value traded"], ["pe", "Lowest P/E"], ["dividend", "Dividend yield"], ["name", "Name"]];
const PRIVATE_SORTS: [string, string][] = [["recent", "Latest activity"], ["raised", "Amount raised"],
  ["size", "Latest valuation"], ["deals", "Most deals"], ["name", "Name"]];
const SECTOR_GROUPS = ["Financials", "Telecom", "Technology", "Oil & Gas", "Utilities", "Health Care", "Agriculture",
  "Basic Materials", "Consumer Goods", "Consumer Services", "Industrials", "Real Estate"];

const STAGES = ["Pre-seed", "Seed", "Series A", "Series B", "Series C", "Debt"];
const RAISED: [string, string][] = [["", "Any amount raised"], ["1000000", "$1m+"], ["10000000", "$10m+"],
  ["50000000", "$50m+"], ["100000000", "$100m+"]];

function monthsAgo(n: number): string {
  const d = new Date();
  d.setMonth(d.getMonth() - n);
  return d.toISOString().slice(0, 10);
}
const ACTIVE: [string, string][] = [["", "Any time"], ["3", "Last 3 months"], ["12", "Last 12 months"], ["24", "Last 2 years"]];

const COUNTRY_NAME = new Map(AFRICAN_COUNTRIES);

/** On a phone, filters other than Search sit behind one button so results come first; from the small breakpoint up
 * the wrapper takes no space of its own and the fields stay in the form's grid as before. */
function MoreFilters({ active, children }: { active: number; children: ReactNode }) {
  const [open, setOpen] = useState(false);
  return (
    <>
      <button type="button" className="btn btn-ghost h-10 w-full justify-between sm:hidden" aria-expanded={open}
        onClick={() => setOpen((v) => !v)}>
        <span>{open ? "Hide filters" : "Filters"}{active ? ` · ${active} on` : ""}</span>
        <span aria-hidden="true">{open ? "▴" : "▾"}</span>
      </button>
      <div className={`${open ? "grid" : "hidden"} gap-3 sm:contents`}>{children}</div>
    </>
  );
}

type PrivateFilters = { q: string; country: string; sector: string; sort: string; stage: string; investor: string; min_raised: string; active: string };
const PRIVATE_EMPTY: PrivateFilters = { q: "", country: "", sector: "", sort: "recent", stage: "", investor: "", min_raised: "", active: "" };
const SAVED = "deal-intel:private-company-searches";

function PrivateCompanies() {
  const [f, setF] = useState<PrivateFilters>(PRIVATE_EMPTY);
  const [saved, setSaved] = useState<{ name: string; f: PrivateFilters }[]>([]);
  const [exporting, setExporting] = useState(false);
  useEffect(() => {
    // Read after the first paint: the server render has no saved searches, so the two must start equal.
    const t = setTimeout(() => {
      try { setSaved(JSON.parse(localStorage.getItem(SAVED) || "[]")); } catch { setSaved([]); }
    }, 0);
    return () => clearTimeout(t);
  }, []);
  const persist = (rows: { name: string; f: PrivateFilters }[]) => {
    setSaved(rows);
    try { localStorage.setItem(SAVED, JSON.stringify(rows)); } catch { /* storage unavailable: the search is just not kept */ }
  };
  const apiParams = (x: PrivateFilters) => {
    const { active, ...rest } = x;
    return Object.fromEntries(Object.entries({ ...rest, since: active ? monthsAgo(Number(active)) : "" }).filter(([, v]) => v));
  };
  const exportCsv = async () => {
    setExporting(true);
    try {
      const { blob, filename } = await getFile("/api/companies/directory/export", apiParams(f));
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url; a.download = filename; a.click();
      URL.revokeObjectURL(url);
    } catch (e) {
      setError(e instanceof ApiError ? e.message : "The export could not be prepared.");
    } finally {
      setExporting(false);
    }
  };
  const [offset, setOffset] = useState(0);
  const [limit, setLimit] = useState(50);
  const [data, setData] = useState<Directory | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    const params = apiParams(f);
    const t = setTimeout(() => {
      get<Directory>("/api/companies/directory", { ...params, kind: "private", limit, offset })
        .then((d) => { if (active) { setData(d); setError(null); } })
        .catch((e) => { if (active) setError(e instanceof ApiError ? e.message : "Private companies could not be loaded."); });
    }, f.q ? 250 : 0);
    return () => { active = false; clearTimeout(t); };
  }, [f, offset, limit]);

  const set = (k: keyof PrivateFilters) => (e: { target: { value: string } }) => { setOffset(0); setF({ ...f, [k]: e.target.value }); };
  return (
    <>
      <form className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4" onSubmit={(e) => e.preventDefault()}>
        <Field label="Search">
          <input value={f.q} onChange={set("q")} placeholder="Company name" className="field" />
        </Field>
        <MoreFilters active={[f.country, f.sector, f.stage, f.investor, f.min_raised, f.active, f.sort !== "recent" ? f.sort : ""].filter(Boolean).length}>
        <Field label="Country">
          <select value={f.country} onChange={set("country")} className="field">
            <option value="">All countries</option>
            {AFRICAN_COUNTRIES.map(([iso, name]) => <option key={iso} value={iso}>{name}</option>)}
          </select>
        </Field>
        <Field label="Sector">
          <select value={f.sector} onChange={set("sector")} className="field">
            <option value="">All sectors</option>
            {SECTOR_GROUPS.map((s) => <option key={s} value={s}>{s}</option>)}
          </select>
        </Field>
        <Field label="Last round">
          <select value={f.stage} onChange={set("stage")} className="field">
            <option value="">Any stage</option>
            {STAGES.map((s) => <option key={s} value={s}>{s}</option>)}
          </select>
        </Field>
        <Field label="Backed by">
          <input value={f.investor} onChange={set("investor")} placeholder="Investor name" className="field" />
        </Field>
        <Field label="Raised">
          <select value={f.min_raised} onChange={set("min_raised")} className="field">
            {RAISED.map(([v, l]) => <option key={v} value={v}>{l}</option>)}
          </select>
        </Field>
        <Field label="Latest transaction">
          <select value={f.active} onChange={set("active")} className="field">
            {ACTIVE.map(([v, l]) => <option key={v} value={v}>{l}</option>)}
          </select>
        </Field>
        <Field label="Sort by">
          <select value={f.sort} onChange={set("sort")} className="field">
            {PRIVATE_SORTS.map(([v, l]) => <option key={v} value={v}>{l}</option>)}
          </select>
        </Field>
        </MoreFilters>
      </form>
      <div className="mt-3 flex flex-wrap items-center gap-2 text-xs">
        <button type="button" className="btn btn-ghost h-9" onClick={() => {
          const name = [f.q, f.country, f.sector, f.stage, f.investor].filter(Boolean).join(" ") || "All private companies";
          persist([{ name, f }, ...saved.filter((x) => x.name !== name)].slice(0, 12));
        }}>Save this search</button>
        <button type="button" className="btn btn-ghost h-9" disabled={exporting} onClick={exportCsv}>
          {exporting ? "Preparing CSV…" : "Export CSV"}
        </button>
        {saved.map((x) => (
          <span key={x.name} className="inline-flex items-center gap-1 rounded-full border hairline px-3 py-1">
            <button type="button" className="hover:underline" onClick={() => { setOffset(0); setF(x.f); }}>{x.name}</button>
            <button type="button" aria-label={`Remove saved search ${x.name}`} className="text-[color:var(--dim)]"
              onClick={() => persist(saved.filter((y) => y.name !== x.name))}>x</button>
          </span>
        ))}
      </div>
      {error && <ErrorNote message={error} />}
      {!data && !error && <Loading label="Loading private companies…" />}
      {data && (
        <section className="mt-6">
          <p className="mb-2 text-xs text-[color:var(--dim)]">{data.total.toLocaleString()} private companies</p>
          <Table head={["Company", "Country", "Sector", "Deals", "Equity raised", "Debt raised", "Last round", "Latest valuation", "Last activity", "Investors"]} minWidth="72rem">
            {data.rows.map((r) => (
              <tr key={r.name + (r.country ?? "")}>
                <Td><Link href={directoryHref(r)} className="hover:underline">{r.name}</Link>{r.acquired ? <span className="block text-xs text-[color:var(--dim)]">acquired</span> : null}</Td>
                <Td className="text-xs">{COUNTRY_NAME.get(r.country ?? "") ?? r.country ?? ""}</Td>
                <Td className="text-xs text-[color:var(--muted)]">{r.sector ?? <span className="font-sans text-xs text-[color:var(--dim)]">not reported</span>}</Td>
                <Td className="kbd">{r.deal_count}</Td>
                <Td className="kbd">{r.equity_raised_usd ? usd(r.equity_raised_usd) : <span className="font-sans text-xs text-[color:var(--dim)]">not reported</span>}</Td>
                <Td className="kbd">{r.debt_raised_usd ? usd(r.debt_raised_usd) : ""}</Td>
                <Td className="text-xs">{r.last_round ? words(r.last_round) : r.last_deal_type ? words(r.last_deal_type) : ""}</Td>
                <Td className="kbd">{r.valuation_usd ? <span title={r.valuation_date ?? undefined}>{usd(r.valuation_usd)}</span> : ""}</Td>
                <Td className="text-xs text-[color:var(--dim)]">{r.last_deal_date ?? ""}</Td>
                <Td className="text-xs text-[color:var(--muted)]">{(r.investors ?? []).slice(0, 3).join(", ")}{(r.investor_count ?? 0) > 3 ? ` +${(r.investor_count ?? 0) - 3}` : ""}</Td>
              </tr>
            ))}
          </Table>
          <Pagination total={data.total} offset={offset} limit={limit} onPageChange={setOffset}
            onPageSizeChange={(n) => { setLimit(n); setOffset(0); }} />
          <p className="mt-3 text-xs leading-relaxed text-[color:var(--dim)]">
            Every company the deals database records as the target of a funding round, loan, acquisition, merger, exit or
            listing. Amounts and valuations are as reported in the press or implied by a disclosed stake and price.
          </p>
        </section>
      )}
    </>
  );
}
const SIZES: [string, string][] = [["", "Any size"], ["10000000", "$10m+"], ["100000000", "$100m+"],
  ["1000000000", "$1bn+"]];

type Filters = { exchange: string; sector: string; min_mcap_usd: string; q: string; sort: string; include_stale: string; securities: string };
const EMPTY: Filters = { exchange: "", sector: "", min_mcap_usd: "", q: "", sort: "mcap", include_stale: "", securities: "" };

function toCsv(rows: Screener["rows"]): string {
  const head = ["exchange", "symbol", "name", "sector", "currency", "price", "chg_1d", "ytd", "ytd_usd", "mcap_usd", "date"];
  const cell = (v: unknown) => (v == null ? "" : /[",\n]/.test(String(v)) ? `"${String(v).replace(/"/g, '""')}"` : String(v));
  return [head.join(","), ...rows.map((r) => head.map((k) => cell((r as Record<string, unknown>)[k])).join(","))].join("\n");
}

export default function ScreenerPage() {
  const [view, setView] = useState<"listed" | "private">("listed");
  const [f, setF] = useState<Filters | null>(null);
  const [data, setData] = useState<Screener | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [offset, setOffset] = useState(0);
  const [limit, setLimit] = useState(50);
  const [exporting, setExporting] = useState(false);
  const [exportError, setExportError] = useState<string | null>(null);
  const plan = usePlan();
  const canExport = !plan || plan.exports;          // unknown: let the server decide

  useEffect(() => {
    const q = new URLSearchParams(window.location.search);
    if (q.get("view") === "private") setView("private");
    setF({ ...EMPTY, ...Object.fromEntries([...q.entries()].filter(([k]) => k in EMPTY)) });
  }, []);

  useEffect(() => {
    if (!f) return;
    let active = true;
    const params = Object.fromEntries(Object.entries(f).filter(([, v]) => v));
    window.history.replaceState(null, "", `?${new URLSearchParams(params)}`);
    const t = setTimeout(() => {
      get<Screener>("/api/markets/screener", { ...params, limit, offset })
        .then((d) => { if (active) { setData(d); setError(null); } })
        .catch((e) => { if (active) setError(e instanceof ApiError ? e.message : "The screener could not be loaded."); });
    }, f.q ? 250 : 0);
    return () => { active = false; clearTimeout(t); };
  }, [f, offset, limit]);

  const set = (k: keyof Filters) => (e: { target: { value: string } }) => { if (!f) return; setOffset(0); setF({ ...f, [k]: e.target.value }); };

  // The table shows one page; the export collects every matching share, 500 at a time (the API's page limit).
  async function download() {
    if (!data || !f || exporting) return;
    setExporting(true);
    setExportError(null);
    try {
      const params = Object.fromEntries(Object.entries(f).filter(([, v]) => v));
      const rows: Screener["rows"] = [];
      for (let at = 0; at < data.total; at += 500) {
        rows.push(...(await get<Screener>("/api/markets/screener", { ...params, limit: 500, offset: at })).rows);
      }
      const url = URL.createObjectURL(new Blob([toCsv(rows)], { type: "text/csv" }));
      const a = Object.assign(document.createElement("a"), { href: url, download: "african-equities-screen.csv" });
      a.click();
      URL.revokeObjectURL(url);
    } catch (e) {
      // Shown under the button: the table stays on screen.
      setExportError(e instanceof ApiError ? e.message : "The export could not be completed.");
    } finally {
      setExporting(false);
    }
  }

  return (
    <Container className="pb-10 pt-6 lg:pb-14">
      <MarketsTitle title="Screener">Every listed share and private company we track, filtered by exchange, sector and size.</MarketsTitle>

      <div className="mb-5 flex gap-2" role="tablist" aria-label="Company type">
        {(["listed", "private"] as const).map((v) => (
          <button key={v} role="tab" aria-selected={view === v} onClick={() => setView(v)}
            className={`rounded-full border hairline px-4 py-1.5 text-sm ${view === v ? "bg-white/10" : ""}`}>
            {v === "listed" ? "Listed shares" : "Private companies"}
          </button>
        ))}
      </div>

      {view === "private" && <PrivateCompanies />}

      {view === "listed" && f && (
        <form className="grid gap-3 sm:grid-cols-2 lg:grid-cols-6" onSubmit={(e) => e.preventDefault()}>
          <Field label="Search">
            <input value={f.q} onChange={set("q")} placeholder="Name or ticker" className="field" />
          </Field>
          <MoreFilters active={(["exchange", "sector", "min_mcap_usd", "sort", "securities", "include_stale"] as const)
            .filter((k) => f[k] !== EMPTY[k]).length}>
          <Field label="Exchange">
            <select value={f.exchange} onChange={set("exchange")} className="field">
              {EXCHANGES.map(([v, l]) => <option key={v} value={v}>{l}</option>)}
            </select>
          </Field>
          <Field label="Sector">
            <select value={f.sector} onChange={set("sector")} className="field">
              <option value="">All sectors</option>
              {(data?.sectors ?? (f.sector ? [f.sector] : [])).map((s) => <option key={s} value={s}>{s}</option>)}
            </select>
          </Field>
          <Field label="Market cap">
            <select value={f.min_mcap_usd} onChange={set("min_mcap_usd")} className="field">
              {SIZES.map(([v, l]) => <option key={v} value={v}>{l}</option>)}
            </select>
          </Field>
          <Field label="Sort by">
            <select value={f.sort} onChange={set("sort")} className="field">
              {SORTS.map(([v, l]) => <option key={v} value={v}>{l}</option>)}
            </select>
          </Field>
          <Field label="Securities">
            <select value={f.securities} onChange={set("securities")} className="field">
              <option value="">Ordinary shares</option>
              <option value="preference">Preference shares</option>
              <option value="notes">Notes, structured products and funds</option>
              <option value="dollar_lines">US dollar lines</option>
              <option value="all">Everything listed</option>
            </select>
          </Field>
          <Field label="Prices">
            <select value={f.include_stale} onChange={set("include_stale")} className="field">
              <option value="">Priced in the last week</option>
              <option value="true">Include stale prices</option>
            </select>
          </Field>
          </MoreFilters>
        </form>
      )}

      {view === "listed" && error && <ErrorNote message={error} />}
      {view === "listed" && !data && !error && <Loading label="Loading the screen…" />}
      {view === "listed" && data && (
        <section className="mt-6">
          <div className="mb-2 flex flex-wrap items-center justify-between gap-2 text-xs text-[color:var(--dim)]">
            <span>{data.total.toLocaleString()} {f?.securities && f.securities !== "dollar_lines" ? "listings" : "shares"}</span>
            {canExport ? (
              <button onClick={download} disabled={exporting} className="underline-offset-4 hover:underline disabled:opacity-60">
                {exporting ? "Preparing CSV…" : `Download CSV (all ${data.total.toLocaleString()})`}
              </button>
            ) : (
              <span className="inline-flex items-center">Download CSV<ProBadge source="screener_csv" /></span>
            )}
          </div>
          {exportError && <ErrorNote message={exportError} />}
          <Table head={["Company", "Exchange", "Sector", "Price", "Today", "YTD (local)", "YTD (USD)", "Market cap", "P/E", "Yield", "Traded (USD)", "As of"]} minWidth="72rem">
            {data.rows.map((r) => (
              <tr key={`${r.exchange}:${r.symbol}`} className={r.stale ? "opacity-60" : ""}>
                <Td>
                  <Link href={companyHref(r)} className="hover:underline">{r.name}</Link>
                  <span className="block text-xs text-[color:var(--dim)]">{r.symbol}{r.secondary_of ? ` · secondary listing (primary: ${r.secondary_of.toUpperCase()})` : ""}{r.priced_from ? ` · priced from its ${r.priced_from.toUpperCase()} listing` : ""}{r.foreign_primary ? " · listed primarily abroad" : ""}</span>
                </Td>
                <Td className="text-xs">{r.exchange.toUpperCase()}</Td>
                <Td className="text-xs text-[color:var(--muted)]">{r.sector ?? ""}</Td>
                <Td className="kbd whitespace-nowrap">{r.price != null ? price(r.price, r.currency) : <span className="text-[color:var(--dim)]">no price feed</span>}</Td>
                <Td className={`kbd ${tone(r.chg_1d)}`}>{pct(r.chg_1d, 2)}</Td>
                <Td className={`kbd ${tone(r.ytd)}`}>
                  <span title={r.ytd_suspect ? "Likely unadjusted for a split or bonus issue" : undefined}>{pct(r.ytd)}{r.ytd_suspect ? " ⚑" : ""}</span>
                </Td>
                <Td className={`kbd ${tone(r.ytd_usd)}`}>{r.ytd_suspect ? "n/a" : pct(r.ytd_usd)}</Td>
                <Td className="kbd" >{r.mcap_usd ? usd(r.mcap_usd) : <span className="text-[color:var(--dim)]" title={r.cap_note}>n/a</span>}</Td>
                <Td className="kbd">{r.pe != null ? r.pe.toFixed(1) : ""}</Td>
                <Td className="kbd">{r.dividend_yield != null ? `${(r.dividend_yield * 100).toFixed(1)}%` : ""}</Td>
                <Td className="kbd">{r.value_traded_usd ? usd(r.value_traded_usd) : ""}</Td>
                <Td className="text-xs text-[color:var(--dim)]">{quoteWhen(r)}{r.stale ? " · stale" : ""}</Td>
              </tr>
            ))}
          </Table>
          <Pagination total={data.total} offset={offset} limit={limit} onPageChange={setOffset}
            onPageSizeChange={(n) => { setLimit(n); setOffset(0); }} />
          <p className="mt-3 text-xs leading-relaxed text-[color:var(--dim)]">
            ⚑ A year-to-date loss beyond 60% is more often a split or bonus issue the source has not adjusted for; it is
            flagged and left out of exchange and sector returns. Market caps above $40bn are withheld as source errors.
            Caps of groups listed primarily abroad (BHP, AB InBev) are their worldwide caps and stay out of exchange
            totals. Namibian shares also listed in Johannesburg take their JSE close (the currencies are pegged one for
            one). Ethiopia&apos;s exchange publishes its listings but no daily prices.
          </p>
        </section>
      )}
    </Container>
  );
}
