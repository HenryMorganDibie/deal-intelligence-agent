"use client";

import { useMemo, useState } from "react";
import type { EnergyFlowRow } from "../lib/energy-flows-data";

type SortKey = "usdM" | "announced";

function hostOf(url: string): string {
  try {
    return new URL(url).hostname.replace(/^www\./, "");
  } catch {
    return "article";
  }
}

const money = (x: number) => x.toLocaleString("en-US", { minimumFractionDigits: 0, maximumFractionDigits: 2 });

/** Filterable register of every counted transaction, each linked to its public record and the article that was read. */
export function EnergyFlowsRegister({ rows }: { rows: EnergyFlowRow[] }) {
  const [group, setGroup] = useState("All groups");
  const [type, setType] = useState("All types");
  const [country, setCountry] = useState("All countries");
  const [query, setQuery] = useState("");
  const [sort, setSort] = useState<SortKey>("usdM");
  const countries = useMemo(() => ["All countries", ...Array.from(new Set(rows.map((r) => r.country))).sort()], [rows]);

  const shown = useMemo(() => {
    const q = query.trim().toLowerCase();
    return rows
      .filter((r) => (group === "All groups" || r.group === group) && (type === "All types" || r.type === type)
        && (country === "All countries" || r.country === country)
        && (!q || [r.target, r.financiers, r.segment, r.country].join(" ").toLowerCase().includes(q)))
      .sort((a, b) => (sort === "usdM" ? b.usdM - a.usdM : b.announced.localeCompare(a.announced)));
  }, [rows, group, type, country, query, sort]);

  const total = shown.reduce((s, r) => s + r.usdM, 0);

  return (
    <section aria-label="Register of every counted transaction" className="my-7 overflow-hidden rounded-2xl border hairline">
      <div className="border-b hairline bg-[color:var(--panel)] p-4 sm:p-5">
        <div className="flex flex-wrap items-end justify-between gap-3">
          <p className="max-w-xl text-sm text-[color:var(--muted)]">
            Filter the {rows.length} counted deals. Each target opens its public Deal Intelligence record, which lists every outlet that reported it. The article link is the page our check read.
          </p>
          <p className="font-mono text-xs text-[color:var(--dim)]" aria-live="polite">
            {shown.length} / {rows.length} deals, ${money(total)}M
          </p>
        </div>
        <div className="mt-4 grid gap-3 sm:grid-cols-2 lg:grid-cols-[1fr_150px_130px_170px_150px]">
          <label className="block">
            <span className="sr-only">Search by company, financier or segment</span>
            <input value={query} onChange={(e) => setQuery(e.target.value)} placeholder="Search company or financier" className="field h-10" />
          </label>
          <label className="block">
            <span className="sr-only">Filter by group</span>
            <select value={group} onChange={(e) => setGroup(e.target.value)} className="field h-10">
              {["All groups", "Transition", "Adjacent"].map((x) => <option key={x}>{x}</option>)}
            </select>
          </label>
          <label className="block">
            <span className="sr-only">Filter by instrument</span>
            <select value={type} onChange={(e) => setType(e.target.value)} className="field h-10">
              {["All types", "Debt", "Equity"].map((x) => <option key={x}>{x}</option>)}
            </select>
          </label>
          <label className="block">
            <span className="sr-only">Filter by country</span>
            <select value={country} onChange={(e) => setCountry(e.target.value)} className="field h-10">
              {countries.map((x) => <option key={x}>{x}</option>)}
            </select>
          </label>
          <label className="block">
            <span className="sr-only">Sort</span>
            <select value={sort} onChange={(e) => setSort(e.target.value as SortKey)} className="field h-10">
              <option value="usdM">Largest first</option>
              <option value="announced">Newest first</option>
            </select>
          </label>
        </div>
      </div>
      <div className="overflow-x-auto">
        <table className="w-full min-w-[820px] border-collapse text-left text-sm">
          <thead>
            <tr className="border-b hairline text-[0.68rem] uppercase tracking-[0.12em] text-[color:var(--dim)]">
              <th className="px-4 py-3 font-medium">Announced</th>
              <th className="px-4 py-3 font-medium">Target and record</th>
              <th className="px-4 py-3 font-medium">Group</th>
              <th className="px-4 py-3 font-medium">Type</th>
              <th className="px-4 py-3 text-right font-medium">$M</th>
              <th className="px-4 py-3 font-medium">Country</th>
              <th className="px-4 py-3 font-medium">Named financiers</th>
              <th className="px-4 py-3 font-medium">Article read</th>
              <th className="px-4 py-3 text-right font-medium">Outlets</th>
            </tr>
          </thead>
          <tbody>
            {shown.map((r, i) => (
              <tr key={r.id} className={i < shown.length - 1 ? "border-b hairline" : ""}>
                <td className="whitespace-nowrap px-4 py-3 font-mono text-xs text-[color:var(--muted)]">{r.announced}</td>
                <td className="px-4 py-3 font-medium leading-5">
                  <a href={`/deals/${r.id}`} className="text-verified hover:underline">{r.target}</a>
                  <span className="block text-xs font-normal text-[color:var(--dim)]">{r.segment}</span>
                </td>
                <td className="px-4 py-3 text-xs">{r.group}</td>
                <td className="px-4 py-3 text-xs">{r.type}</td>
                <td className="whitespace-nowrap px-4 py-3 text-right font-mono text-xs">{money(r.usdM)}</td>
                <td className="px-4 py-3 text-xs text-[color:var(--muted)]">{r.country}</td>
                <td className="max-w-[200px] px-4 py-3 text-xs leading-5 text-[color:var(--muted)]">{r.financiers || "None named"}</td>
                <td className="px-4 py-3 text-xs">
                  <a href={r.article} target="_blank" rel="noopener noreferrer" className="break-all text-verified hover:underline">{hostOf(r.article)}</a>
                </td>
                <td className="px-4 py-3 text-right font-mono text-xs">
                  <a href={`/deals/${r.id}#sources`} className="text-verified hover:underline">{r.outlets}</a>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {shown.length === 0 && <p className="p-8 text-center text-sm text-[color:var(--muted)]">No deals match those filters. Clear the search or choose another filter.</p>}
      <div className="border-t hairline px-4 py-3 text-xs leading-5 text-[color:var(--dim)]">
        Confirmed means the article our check read states the same amount and names the company. It is not an official filing. Outlets is the number of distinct publishers on the record; {rows.filter((r) => r.outlets === 1).length} of the {rows.length} deals have one.
      </div>
    </section>
  );
}
