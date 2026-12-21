"use client";

import { useMemo, useState } from "react";
import { COUNTRIES, type InclusionRow } from "../lib/inclusive-finance-data";

function hostOf(url: string): string {
  try {
    return new URL(url).hostname.replace(/^www\./, "");
  } catch {
    return "article";
  }
}

const money = (x: number) => x.toLocaleString("en-US", { minimumFractionDigits: 0, maximumFractionDigits: 2 });

/** Filterable register of every record reviewed: counted deals and the ones set aside, each with its reason. */
export function InclusionEvidenceRegister({ rows }: { rows: InclusionRow[] }) {
  const [view, setView] = useState("Counted");
  const [type, setType] = useState("All types");
  const [group, setGroup] = useState("All groups");
  const [query, setQuery] = useState("");
  const groups = useMemo(() => ["All groups", ...Array.from(new Set(rows.map((r) => r.group))).sort()], [rows]);

  const shown = useMemo(() => {
    const q = query.trim().toLowerCase();
    return rows
      .filter((r) => (view === "Counted" ? !r.excluded : view === "Set aside" ? !!r.excluded : true))
      .filter((r) => (type === "All types" || r.type === type) && (group === "All groups" || r.group === group))
      .filter((r) => !q || [r.target, r.financiers, r.group].join(" ").toLowerCase().includes(q));
  }, [rows, view, type, group, query]);

  const counted = shown.reduce((s, r) => s + r.countedM, 0);
  const reported = shown.reduce((s, r) => s + r.reportedM, 0);

  return (
    <section aria-label="Register of every record reviewed" className="my-7 overflow-hidden rounded-2xl border hairline">
      <div className="border-b hairline bg-[color:var(--panel)] p-4 sm:p-5">
        <div className="flex flex-wrap items-end justify-between gap-3">
          <p className="max-w-xl text-sm text-[color:var(--muted)]">
            Every record we reviewed, with the decision and the reason. Each target opens its public Deal Intelligence record. The article link is the page our check read.
          </p>
          <p className="font-mono text-xs text-[color:var(--dim)]" aria-live="polite">
            {shown.length} / {rows.length} records, counted ${money(counted)}M, as reported ${money(reported)}M
          </p>
        </div>
        <div className="mt-4 grid gap-3 sm:grid-cols-2 lg:grid-cols-[1fr_150px_130px_260px]">
          <label className="block">
            <span className="sr-only">Search by company, financier or group</span>
            <input value={query} onChange={(e) => setQuery(e.target.value)} placeholder="Search company or financier" className="field h-10" />
          </label>
          <label className="block">
            <span className="sr-only">Decision</span>
            <select value={view} onChange={(e) => setView(e.target.value)} className="field h-10">
              {["Counted", "Set aside", "All records"].map((x) => <option key={x}>{x}</option>)}
            </select>
          </label>
          <label className="block">
            <span className="sr-only">Filter by instrument</span>
            <select value={type} onChange={(e) => setType(e.target.value)} className="field h-10">
              {["All types", "Debt", "Equity", "Mixed", "Not stated"].map((x) => <option key={x}>{x}</option>)}
            </select>
          </label>
          <label className="block">
            <span className="sr-only">Filter by group</span>
            <select value={group} onChange={(e) => setGroup(e.target.value)} className="field h-10">
              {groups.map((x) => <option key={x}>{x}</option>)}
            </select>
          </label>
        </div>
      </div>
      <div className="overflow-x-auto">
        <table className="w-full min-w-[1060px] border-collapse text-left text-sm">
          <thead>
            <tr className="border-b hairline text-[0.68rem] uppercase tracking-[0.12em] text-[color:var(--dim)]">
              <th className="px-4 py-3 font-medium">Date used</th>
              <th className="px-4 py-3 font-medium">Target and record</th>
              <th className="px-4 py-3 font-medium">Country</th>
              <th className="px-4 py-3 font-medium">Instrument</th>
              <th className="px-4 py-3 text-right font-medium">Reported $M</th>
              <th className="px-4 py-3 text-right font-medium">Counted $M</th>
              <th className="px-4 py-3 font-medium">Status as reported</th>
              <th className="px-4 py-3 font-medium">Named financiers</th>
              <th className="px-4 py-3 font-medium">Source</th>
              <th className="px-4 py-3 text-right font-medium">Publishers</th>
              <th className="px-4 py-3 font-medium">Note</th>
            </tr>
          </thead>
          <tbody>
            {shown.map((r, i) => (
              <tr key={r.id} className={i < shown.length - 1 ? "border-b hairline" : ""}>
                <td className="whitespace-nowrap px-4 py-3 font-mono text-xs text-[color:var(--muted)]">{r.announced}</td>
                <td className="px-4 py-3 font-medium leading-5">
                  <a href={`/deals/${r.id}`} className="text-verified hover:underline">{r.target}</a>
                  <span className="block text-xs font-normal text-[color:var(--dim)]">{r.group}</span>
                </td>
                <td className="px-4 py-3 text-xs">{COUNTRIES[r.country] ?? r.country}</td>
                <td className="px-4 py-3 text-xs">{r.type}</td>
                <td className="whitespace-nowrap px-4 py-3 text-right font-mono text-xs">{money(r.reportedM)}</td>
                <td className="whitespace-nowrap px-4 py-3 text-right font-mono text-xs">{r.excluded ? "0" : money(r.countedM)}</td>
                <td className="px-4 py-3 text-xs leading-5">{r.status}</td>
                <td className="max-w-[200px] px-4 py-3 text-xs leading-5 text-[color:var(--muted)]">{r.financiers}</td>
                <td className="px-4 py-3 text-xs">
                  <a href={r.article} target="_blank" rel="noopener noreferrer" className="break-all text-verified hover:underline">{hostOf(r.article)}</a>
                </td>
                <td className="px-4 py-3 text-right font-mono text-xs">
                  <a href={`/deals/${r.id}#sources`} className="text-verified hover:underline">{r.publishers}</a>
                </td>
                <td className="max-w-[280px] px-4 py-3 text-xs leading-5 text-[color:var(--muted)]">
                  {r.excluded && <b className="text-[color:var(--text)]">{r.excluded}. </b>}
                  {r.hand && <span className="text-verified">Checked by hand. </span>}
                  {r.note}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {shown.length === 0 && <p className="p-8 text-center text-sm text-[color:var(--muted)]">No records match those filters. Clear the search or choose another filter.</p>}
      <div className="border-t hairline px-4 py-3 text-xs leading-5 text-[color:var(--dim)]">
        Date used is the date we relied on, which can differ from the date stored on the record. Publishers is the number of distinct publishers on the record. It is an upper bound on independent corroboration, because outlets often republish one press release.
      </div>
    </section>
  );
}
