"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { Container } from "../../../../components/primitives";
import { ErrorNote, Loading, PageHeader, usd, words } from "../../../../components/app/ui";
import { ApiError } from "../../../../lib/api";
import { get } from "../../../../lib/market";

type Profile = {
  name: string;
  type: string | null;
  hq: string | null;
  deal_count: number;
  roles: Record<string, number>;
  lead_count?: number;
  typical_round_usd?: number | null;
  disclosed_usd?: number;
  sectors?: Record<string, number>;
  countries?: Record<string, number>;
  rounds_by_stage?: Record<string, number>;
  co_investors?: { name: string; deals: number }[];
  recent: { id: string; target: string | null; announced: string | null; headline: string }[];
  activity_by_year?: Record<string, number>;
  source_coverage?: { deals_with_sources: number; deal_records: number; pct: number };
};

function ranked(values?: Record<string, number>): string {
  return Object.entries(values ?? {}).slice(0, 4).map(([name, count]) => `${words(name)} (${count})`).join(", ") || "—";
}

export default function InvestorComparePage() {
  const [profiles, setProfiles] = useState<Profile[] | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    const names = [...new Set(new URLSearchParams(window.location.search).getAll("name").map((n) => n.trim()).filter(Boolean))].slice(0, 4);
    if (names.length < 2) {
      setError("Choose at least two investors from the screener to compare them.");
      return;
    }
    let active = true;
    Promise.all(names.map((name) => get<Profile>(`/api/investors/${encodeURIComponent(name)}`)))
      .then((rows) => { if (active) setProfiles(rows); })
      .catch((err) => {
        if (active) setError(err instanceof ApiError ? err.message : "The investor comparison could not be loaded.");
      });
    return () => { active = false; };
  }, []);

  if (error) return <Container className="max-w-5xl py-10"><ErrorNote message={error} />
    <Link href="/investors" className="text-sm underline">Back to investor screener</Link></Container>;
  if (!profiles) return <Container className="py-10"><Loading label="Loading investor comparison…" /></Container>;

  const metrics: [string, (p: Profile) => string][] = [
    ["Type", (p) => words(p.type) || "—"],
    ["Headquarters", (p) => p.hq || "—"],
    ["Deals recorded", (p) => p.deal_count.toLocaleString()],
    ["Rounds led", (p) => (p.lead_count ?? 0).toLocaleString()],
    ["Typical reported round", (p) => usd(p.typical_round_usd)],
    ["Value of deals involved", (p) => usd(p.disclosed_usd)],
    ["Sectors", (p) => ranked(p.sectors)],
    ["Countries", (p) => ranked(p.countries)],
    ["Rounds by stage", (p) => ranked(p.rounds_by_stage)],
    ["Deal activity by year", (p) => Object.entries(p.activity_by_year ?? {}).slice(-5)
      .map(([year, count]) => `${year}: ${count}`).join(", ") || "—"],
    ["Top co-investors", (p) => (p.co_investors ?? []).slice(0, 4).map((c) => `${c.name} (${c.deals})`).join(", ") || "—"],
    ["Deal records with source URLs", (p) => p.source_coverage
      ? `${p.source_coverage.deals_with_sources}/${p.source_coverage.deal_records} (${p.source_coverage.pct}%)` : "—"],
  ];

  return (
    <Container className="max-w-6xl py-10 lg:py-14">
      <Link href="/investors" className="text-[0.8125rem] text-[color:var(--muted)] hover:text-[color:var(--text)]">
        ← Investor screener
      </Link>
      <div className="mt-4">
        <PageHeader eyebrow="Investor comparison" title="Compare activity and evidence">
          Comparison uses reported deal records; deal values are not investor cheque sizes, and source coverage is record-level.
        </PageHeader>
      </div>
      <div className="-mx-4 overflow-x-auto px-4 sm:mx-0 sm:px-0">
        <table className="w-full min-w-[52rem] border-collapse text-left text-[0.8125rem]">
          <thead>
            <tr className="border-b hairline text-[0.75rem] text-[color:var(--dim)]">
              <th className="py-3 pr-4 font-normal">Metric</th>
              {profiles.map((p) => <th key={p.name} className="min-w-40 py-3 pr-4 font-normal">
                <Link href={`/investors/${encodeURIComponent(p.name)}`} className="text-[0.9375rem] text-[color:var(--text)] hover:underline">
                  {p.name}
                </Link>
              </th>)}
            </tr>
          </thead>
          <tbody>
            {metrics.map(([label, value]) => <tr key={label} className="border-b hairline">
              <th className="py-3 pr-4 font-normal text-[color:var(--muted)]">{label}</th>
              {profiles.map((p) => <td key={p.name} className="py-3 pr-4 align-top">{value(p)}</td>)}
            </tr>)}
            <tr className="border-b hairline">
              <th className="py-3 pr-4 font-normal text-[color:var(--muted)]">Recent deals</th>
              {profiles.map((p) => <td key={p.name} className="py-3 pr-4 align-top">
                <ul className="space-y-2">
                  {p.recent.slice(0, 4).map((d) => <li key={d.id}>
                    <Link href={`/deals/${d.id}`} className="hover:underline">{d.target ?? "Deal"}</Link>
                    <span className="block text-[0.75rem] text-[color:var(--dim)]">{d.announced ?? ""} · {d.headline}</span>
                  </li>)}
                  {!p.recent.length && <li>—</li>}
                </ul>
              </td>)}
            </tr>
          </tbody>
        </table>
      </div>
    </Container>
  );
}
