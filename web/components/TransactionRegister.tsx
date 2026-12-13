"use client";

import { useMemo, useState } from "react";

export type TransactionRow = {
  market: string;
  transaction: string;
  value: string;
  status: string;
  qualification: string;
};

function statusTone(status: string): string {
  const value = status.toLowerCase();
  if (value.includes("completed") || value.includes("acquisition reported")) return "border-verified/30 bg-verified/10 text-verified";
  if (value.includes("conditional") || value.includes("financing announced")) return "border-[color:var(--caution-rgb)]/30 bg-[color:var(--caution-rgb)]/10 text-[color:var(--caution-rgb)]";
  return "border-[color:var(--line-strong)] bg-[color:var(--panel)] text-[color:var(--muted)]";
}

// On phones the register shows a short preview first; the desktop table is unaffected.
const PHONE_PREVIEW = 5;

export function TransactionRegister({ rows }: { rows: TransactionRow[] }) {
  const [market, setMarket] = useState("All markets");
  const [status, setStatus] = useState("All statuses");
  const [query, setQuery] = useState("");
  const [expanded, setExpanded] = useState(false);
  const markets = useMemo(() => ["All markets", ...Array.from(new Set(rows.map((row) => row.market))).sort()], [rows]);
  const statuses = ["All statuses", "Completed / reported", "Conditional", "Prospective / proposal", "Financing"];
  const filtered = rows.filter((row) => {
    const q = query.trim().toLowerCase();
    const textMatch = !q || [row.market, row.transaction, row.value, row.status, row.qualification].join(" ").toLowerCase().includes(q);
    const marketMatch = market === "All markets" || row.market === market;
    const s = row.status.toLowerCase();
    const statusMatch = status === "All statuses"
      || (status === "Completed / reported" && (s.includes("completed") || s.includes("acquisition reported")))
      || (status === "Conditional" && s.includes("conditional"))
      || (status === "Prospective / proposal" && (s.includes("prospective") || s.includes("proposal") || s.includes("agreement")))
      || (status === "Financing" && s.includes("financing"));
    return textMatch && marketMatch && statusMatch;
  });

  return (
    <section aria-label="Interactive transaction and development register" className="my-7 overflow-hidden rounded-2xl border hairline">
      <div className="border-b hairline bg-[color:var(--panel)] p-4 sm:p-5">
        <div className="flex flex-wrap items-end justify-between gap-3">
          <div><p className="eyebrow">Deal monitor</p><p className="mt-1 text-sm text-[color:var(--muted)]">Filter the developments by market, status or keyword. Values retain their original reported basis.</p></div>
          <p className="font-mono text-xs text-[color:var(--dim)]">{filtered.length} / {rows.length} records</p>
        </div>
        <div className="mt-4 grid gap-3 sm:grid-cols-[1fr_190px_210px]">
          <label className="block"><span className="sr-only">Search transactions</span><input value={query} onChange={(event) => setQuery(event.target.value)} placeholder="Search company, transaction or note…" className="field h-10" /></label>
          <label className="block"><span className="sr-only">Filter by market</span><select value={market} onChange={(event) => setMarket(event.target.value)} className="field h-10">{markets.map((item) => <option key={item}>{item}</option>)}</select></label>
          <label className="block"><span className="sr-only">Filter by status</span><select value={status} onChange={(event) => setStatus(event.target.value)} className="field h-10">{statuses.map((item) => <option key={item}>{item}</option>)}</select></label>
        </div>
      </div>
      <div className="hidden overflow-x-auto md:block">
        <table className="w-full min-w-[760px] border-collapse text-left text-sm">
          <thead><tr className="border-b hairline text-[0.68rem] uppercase tracking-[0.12em] text-[color:var(--dim)]"><th className="px-4 py-3 font-medium">Market</th><th className="px-4 py-3 font-medium">Transaction</th><th className="px-4 py-3 font-medium">Reported value</th><th className="px-4 py-3 font-medium">Status</th><th className="px-4 py-3 font-medium">Qualification</th></tr></thead>
          <tbody>{filtered.map((row, i) => <tr key={row.transaction} className={i < filtered.length - 1 ? "border-b hairline" : ""}><td className="whitespace-nowrap px-4 py-4 text-[color:var(--muted)]">{row.market}</td><td className="max-w-[220px] px-4 py-4 font-medium leading-5">{row.transaction}</td><td className="whitespace-nowrap px-4 py-4 font-mono text-xs">{row.value}</td><td className="px-4 py-4"><span className={`inline-flex rounded-full border px-2.5 py-1 text-[0.65rem] leading-4 ${statusTone(row.status)}`}>{row.status}</span></td><td className="max-w-[280px] px-4 py-4 text-xs leading-5 text-[color:var(--muted)]">{row.qualification}</td></tr>)}</tbody>
        </table>
      </div>
      <div className="divide-y divide-[color:var(--line)] md:hidden">
        {(expanded ? filtered : filtered.slice(0, PHONE_PREVIEW)).map((row) => <article key={row.transaction} className="space-y-2 p-4"><div className="flex flex-wrap items-center justify-between gap-2"><span className="eyebrow">{row.market}</span><span className={`inline-flex rounded-full border px-2.5 py-1 text-[0.65rem] ${statusTone(row.status)}`}>{row.status}</span></div><h3 className="font-medium leading-6">{row.transaction}</h3><p className="font-mono text-xs text-[color:var(--muted)]">{row.value}</p><p className="text-xs leading-5 text-[color:var(--muted)]">{row.qualification}</p></article>)}
        {!expanded && filtered.length > PHONE_PREVIEW && (
          <button type="button" onClick={() => setExpanded(true)} className="w-full p-4 text-center text-sm font-medium text-verified hover:underline">
            Show all {filtered.length} records
          </button>
        )}
      </div>
      {filtered.length === 0 && <p className="p-8 text-center text-sm text-[color:var(--muted)]">No records match those filters. Clear the search or choose another status.</p>}
      <div className="border-t hairline px-4 py-3 text-xs leading-5 text-[color:var(--dim)]">Reported value is not a single comparable measure: consideration, asset value, financing, project cost and prospective investment remain distinct. Status reflects the report&apos;s cited evidence at publication.</div>
    </section>
  );
}
