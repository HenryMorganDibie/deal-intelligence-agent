"use client";

import Link from "next/link";
import { useEffect, useState, use } from "react";
import { Container } from "../../../../components/primitives";
import { ErrorNote, Loading, PageHeader, Stat, Table, Td, usd, words } from "../../../../components/app/ui";
import { ApiError } from "../../../../lib/api";
import { get } from "../../../../lib/market";
import { APPROACH_FOOTNOTE, APPROACH_LABELS, type InvestorApproach } from "../../../../lib/investor-approach";

type Profile = {
  name: string;
  type: string | null;
  hq: string | null;
  mandate?: {
    focus: string;
    geographies: string[];
    stages: string[];
    sectors: string[];
    ticket_size: number | null;
    ticket_text?: string | null;
    approach?: InvestorApproach | null;
    checked_on: string;
    sources: { label: string; url: string }[];
    evidence_note: string;
  } | null;
  deal_count: number;
  roles: Record<string, number>;
  aliases?: string[];
  source_coverage?: { deals_with_sources: number; deal_records: number; pct: number };
  disclosed_usd?: number;
  sectors?: Record<string, number>;
  countries?: Record<string, number>;
  co_investors?: { name: string; deals: number }[];
  first_seen?: string | null;
  last_seen?: string | null;
  recent: { id: string; role: string; deal_type: string; target: string | null; amount_usd: number | null; announced: string | null; country: string | null; headline: string;
    sources?: { publisher?: string; title?: string; url?: string; date?: string }[] }[];
  type_inferred?: boolean;
  lead_count?: number;
  typical_round_usd?: number | null;
  activity_by_year?: Record<string, number>;
  rounds_by_stage?: Record<string, number>;
  portfolio?: { company: string; first_deal: string | null; role: string; deal_id: string; status: string;
    status_date: string | null; status_deal_id?: string | null;
    sources?: { publisher?: string; title?: string; url?: string }[];
    status_sources?: { publisher?: string; title?: string; url?: string }[] }[];
  published_portfolio?: { company: string; url: string; authority: string;
    reported_deal?: { deal_id: string; first_deal: string | null } | null }[];
  fund_activity?: { id: string; fund_or_manager: string; relation: string; stage: string | null; amount_usd: number | null;
    announced: string | null; lps: string[]; headline: string; sources?: { publisher?: string; title?: string; url?: string }[] }[];
  fund_lifecycle?: { fund: string | null; announced: string; amount_usd: number | null; years_since: number; phase: string; note: string } | null;
  related?: { name: string; relation: string }[];
};

type TabId = "overview" | "portfolio" | "transactions" | "funds";
const ALL_TABS: [TabId, string][] = [["overview", "Overview"], ["portfolio", "Portfolio"], ["transactions", "Transactions"], ["funds", "Funds"]];
const TAB_IDS: TabId[] = ["overview", "portfolio", "transactions", "funds"];

export default function InvestorPage(props: { params: Promise<{ name: string }> }) {
  const params = use(props.params);
  const name = decodeURIComponent(params.name);
  const [p, setP] = useState<Profile | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [tab, setTab] = useState<TabId>("overview");

  useEffect(() => {
    get<Profile>(`/api/investors/${encodeURIComponent(name)}`)
      .then(setP)
      .catch((err) => setError(err instanceof ApiError ? err.message : "Could not load the profile."));
  }, [name]);

  useEffect(() => {
    const follow = () => {
      const h = window.location.hash.replace("#", "");
      if (TAB_IDS.includes(h as TabId)) setTab(h as TabId);
    };
    follow();
    window.addEventListener("hashchange", follow);
    return () => window.removeEventListener("hashchange", follow);
  }, []);

  if (error) return <Container className="py-14"><ErrorNote message={error} /></Container>;
  if (!p) return <Container className="py-14"><Loading /></Container>;
  const hasPortfolio = Boolean(p.published_portfolio?.length || p.portfolio?.length);
  const hasFunds = Boolean(p.fund_lifecycle || p.fund_activity?.length);
  const tabs = ALL_TABS.filter(([id]) => (id === "portfolio" ? hasPortfolio : id === "funds" ? hasFunds : true));
  const active: TabId = tabs.some(([id]) => id === tab) ? tab : "overview";
  const pick = (id: TabId) => {
    setTab(id);
    try { window.history.replaceState(null, "", `#${id}`); } catch { /* ignore */ }
  };
  const top = (o?: Record<string, number>) => Object.entries(o ?? {}).map(([k, v]) => `${words(k)} (${v})`).join(", ") || "n/a";
  return (
    <Container className="max-w-5xl py-10 lg:py-14">
      <Link href="/investors" className="text-[0.8125rem] text-[color:var(--muted)] hover:text-[color:var(--text)]">
        ← All investors
      </Link>
      <div className="mt-4">
        <PageHeader eyebrow={(words(p.type) || "Party") + (p.type_inferred ? " (inferred)" : "")} title={p.name}>
          {p.hq ? `Headquarters: ${p.hq}. ` : ""}
          {p.first_seen ? `Active in the database from ${p.first_seen} to ${p.last_seen}.` : "No recorded deals yet."}
        </PageHeader>
        {p.aliases && p.aliases.length > 0 && (
          <p className="-mt-5 text-[0.8125rem] text-[color:var(--muted)]">Also known as: {p.aliases.join(", ")}</p>
        )}
        {p.related && p.related.length > 0 && (
          <p className="mt-3 text-[0.875rem] text-[color:var(--muted)]">
            {p.related.map((r, i) => (
              <span key={r.name}>
                {i > 0 ? " · " : ""}
                {r.relation === "investment arm" ? "Investment arm: " : r.relation === "parent company" ? "Part of " : `${words(r.relation)}: `}
                <Link href={`/investors/${encodeURIComponent(r.name)}`} className="underline hover:text-[color:var(--text)]">{r.name}</Link>
              </span>
            ))}
            . Counted separately: the company buys and sells businesses, the arm invests.
          </p>
        )}
        <Link href={`/watchlists?follow=${encodeURIComponent(p.name)}`} className="btn btn-ghost mt-4 inline-flex h-9 px-4 text-sm">
          Create investor activity alert
        </Link>
        <p className="mt-2 text-[0.75rem] text-[color:var(--muted)]">
          Drafts an alert for reported deals involving this investor and its known names.
        </p>
      </div>
      <div className="grid gap-3 sm:grid-cols-3">
        <Stat label="Deals" value={p.deal_count} note={Object.entries(p.roles).map(([k, v]) => `${k} ${v}`).join(", ")} />
        <Stat label="Rounds led" value={p.lead_count ?? 0} note="Where the article names the lead investor" />
        <Stat label="Typical round" value={usd(p.typical_round_usd ?? undefined)} note="Median size of rounds joined, not its own cheque" />
        <Stat label="Value of deals involved" value={usd(p.disclosed_usd)} />
        <Stat label="Top co-investors" value={p.co_investors?.[0]?.name ?? "n/a"} note={p.co_investors?.slice(1, 4).map((c) => c.name).join(", ")} />
        <Stat label="Activity by year" value={Object.entries(p.activity_by_year ?? {}).slice(-1).map(([y, n]) => `${n} in ${y}`)[0] ?? "n/a"}
          note={Object.entries(p.activity_by_year ?? {}).slice(-5).map(([y, n]) => `${y}: ${n}`).join(" · ")} />
      </div>
      {p.source_coverage && (
        <p className="mt-4 text-[0.8125rem] text-[color:var(--muted)]">
          Source URLs for {p.source_coverage.deals_with_sources.toLocaleString()} of {p.source_coverage.deal_records.toLocaleString()} linked deal records ({p.source_coverage.pct}%). Deal values are round sizes, not this investor’s cheque. Full note under Overview.
        </p>
      )}
      <div role="tablist" aria-label="Investor profile" className="-mx-1 mt-6 mb-2 flex gap-6 overflow-x-auto border-b hairline px-1">
        {tabs.map(([id, label]) => (
          <button key={id} type="button" role="tab" id={`tab-${id}`} aria-controls={`panel-${id}`} aria-selected={active === id} onClick={() => pick(id)}
                  className={`-mb-px shrink-0 border-b-2 pb-2.5 text-[0.9375rem] transition-colors ${
                    active === id ? "border-[color:var(--text)] text-[color:var(--text)]" : "border-transparent text-[color:var(--muted)] hover:text-[color:var(--text)]"}`}>
            {label}
          </button>
        ))}
      </div>
      {active === "overview" && (
        <div role="tabpanel" id="panel-overview">
      <section className="panel mt-6 p-4" aria-labelledby="investor-mandate">
        <h2 id="investor-mandate" className="eyebrow">Firm-published investment focus</h2>
        {p.mandate ? (
          <>
            <p className="mt-2 text-sm leading-relaxed">{p.mandate.focus}</p>
            <dl className="mt-3 grid gap-2 text-[0.8125rem] sm:grid-cols-2">
              {p.mandate.geographies.length > 0 && <div><dt className="text-[color:var(--dim)]">Geography</dt><dd>{p.mandate.geographies.join(", ")}</dd></div>}
              {p.mandate.stages.length > 0 && <div><dt className="text-[color:var(--dim)]">Stages shown by the firm</dt><dd>{p.mandate.stages.join(", ")}</dd></div>}
              {p.mandate.sectors.length > 0 && <div><dt className="text-[color:var(--dim)]">Sectors</dt><dd>{p.mandate.sectors.join(", ")}</dd></div>}
              {p.mandate.ticket_size != null && <div><dt className="text-[color:var(--dim)]">Published ticket size</dt><dd>{usd(p.mandate.ticket_size)}</dd></div>}
              {p.mandate.ticket_text && <div><dt className="text-[color:var(--dim)]">Cheque size, as the firm states it</dt><dd>{p.mandate.ticket_text}</dd></div>}
              {p.mandate.approach && (
                <div className="sm:col-span-2">
                  <dt className="text-[color:var(--dim)]">How to approach this investor</dt>
                  <dd>
                    {p.mandate.approach.url ? (
                      <a href={p.mandate.approach.url} target="_blank" rel="noreferrer" className="text-verified hover:underline">
                        {APPROACH_LABELS[p.mandate.approach.route]} ↗
                      </a>
                    ) : <span>{APPROACH_LABELS[p.mandate.approach.route]}</span>}
                    <span className="block text-xs text-[color:var(--muted)]">
                      {p.mandate.approach.note} Checked {p.mandate.approach.checked_on}. {APPROACH_FOOTNOTE}
                    </span>
                  </dd>
                </div>
              )}
            </dl>
            <p className="mt-2 text-xs text-[color:var(--muted)]">
              {p.mandate.evidence_note} Sources checked {p.mandate.checked_on}.
            </p>
            <ul className="mt-2 flex flex-wrap gap-x-4 gap-y-1 text-xs">
              {p.mandate.sources.map((source) => (
                <li key={source.url}><a href={source.url} target="_blank" rel="noreferrer" className="text-verified hover:underline">{source.label} ↗</a></li>
              ))}
            </ul>
          </>
        ) : (
          <p className="mt-2 text-[0.8125rem] text-[color:var(--muted)]">
            No source-verified mandate is curated for this investor. The historical deal pattern below is observed activity, not a stated mandate.
          </p>
        )}
      </section>
      {p.source_coverage && (
        <div className="panel mt-6 p-4">
          <h2 className="eyebrow">Evidence coverage</h2>
          <p className="mt-2 text-sm">
            Source URLs are available for {p.source_coverage.deals_with_sources.toLocaleString()} of{" "}
            {p.source_coverage.deal_records.toLocaleString()} linked deal records ({p.source_coverage.pct}%).
          </p>
          <p className="mt-1 text-[0.75rem] text-[color:var(--muted)]">
            This is deal-record source coverage, not independent verification of every party, amount, or classification.
            Deal values are round or transaction values, not this investor’s cheque.
          </p>
        </div>
      )}
      <p className="mt-6 text-[0.875rem] text-[color:var(--muted)]">Sectors: {top(p.sectors)}</p>
      <p className="mt-1 text-[0.875rem] text-[color:var(--muted)]">Countries: {top(p.countries)}</p>
      {p.rounds_by_stage && Object.keys(p.rounds_by_stage).length > 0 && (
        <p className="mt-1 text-[0.875rem] text-[color:var(--muted)]">Rounds by stage: {top(p.rounds_by_stage)}</p>
      )}
        </div>
      )}
      {active === "portfolio" && (
        <div role="tabpanel" id="panel-portfolio">
      {p.published_portfolio && p.published_portfolio.length > 0 && (
        <>
          <h2 className="eyebrow mt-10">Listed on the firm’s portfolio page</h2>
          <p className="mt-1 text-[0.8125rem] text-[color:var(--muted)]">
            This list comes from the firm’s own page. “Also in deal records” is an exact normalized-name match, not proof of current ownership.
          </p>
          <ul className="mt-3 flex flex-wrap gap-x-4 gap-y-2 text-sm">
            {p.published_portfolio.map((c) => (
              <li key={c.company}>
                <a href={c.url} target="_blank" rel="noreferrer" className="hover:underline">
                  {c.company} <span className="text-[0.75rem] text-[color:var(--dim)]">↗</span>
                </a>
                {c.reported_deal && (
                  <Link href={`/deals/${c.reported_deal.deal_id}`} className="ml-2 text-[0.75rem] text-verified hover:underline">
                    Also in deal records
                  </Link>
                )}
              </li>
            ))}
          </ul>
        </>
      )}
      {p.portfolio && p.portfolio.length > 0 && (
        <>
          <h2 className="eyebrow mt-10">Deal-reported portfolio and subsequent reported events</h2>
          <div className="mt-4">
            <Table head={["Company", "First deal", "Role", "Since then", "Evidence"]}>
              {p.portfolio.map((c) => (
                <tr key={c.deal_id}>
                  <Td><Link href={`/deals/${c.deal_id}`} className="hover:underline">{c.company}</Link></Td>
                  <Td className="kbd whitespace-nowrap text-[0.75rem] text-[color:var(--muted)]">{c.first_deal ?? ""}</Td>
                  <Td>{c.role}</Td>
                  <Td className="text-[color:var(--muted)]">
                    {c.status_deal_id
                      ? <Link href={`/deals/${c.status_deal_id}`} className="hover:underline">{c.status}{c.status_date ? ` (${c.status_date})` : ""}</Link>
                      : <>{c.status}{c.status_date ? ` (${c.status_date})` : ""}</>}
                  </Td>
                  <Td>
                    <span className="flex flex-wrap gap-x-2 gap-y-1">
                      {(c.sources ?? []).map((s, i) => <a key={`first-${s.url}-${i}`} href={s.url} target="_blank" rel="noreferrer"
                        className="text-verified hover:underline">{s.publisher ?? "First deal source"} ↗</a>)}
                      {(c.status_sources ?? []).map((s, i) => <a key={`status-${s.url}-${i}`} href={s.url} target="_blank" rel="noreferrer"
                        className="text-verified hover:underline">{s.publisher ?? "Event source"} ↗</a>)}
                      {!(c.sources?.length || c.status_sources?.length) && <span className="text-[color:var(--muted)]">No source URLs</span>}
                    </span>
                  </Td>
                </tr>
              ))}
            </Table>
          </div>
        </>
      )}
        </div>
      )}
      {active === "funds" && (
        <div role="tabpanel" id="panel-funds">
      {p.fund_lifecycle && (
        <div className="panel mt-6 p-5">
          <h2 className="eyebrow">Latest fund</h2>
          <p className="mt-2 text-[0.9375rem]">
            {p.fund_lifecycle.fund ?? "Fund"}, announced {p.fund_lifecycle.announced}
            {p.fund_lifecycle.amount_usd ? `, ${usd(p.fund_lifecycle.amount_usd)}` : ""}.{" "}
            Likely <strong>{p.fund_lifecycle.phase}</strong> ({p.fund_lifecycle.years_since} years since the announcement).
          </p>
          <p className="mt-1 text-[0.8125rem] text-[color:var(--muted)]">{p.fund_lifecycle.note}</p>
        </div>
      )}
      {p.fund_activity && p.fund_activity.length > 0 && (
        <>
          <h2 className="eyebrow mt-10">Fund relationships</h2>
          <div className="mt-4">
            <Table head={["Date", "Relationship", "Fund or manager", "Stage", "Reported size", "LPs / anchors", "Sources"]}>
              {p.fund_activity.map((f) => (
                <tr key={`${f.id}-${f.relation}`}>
                  <Td className="kbd whitespace-nowrap text-[0.75rem] text-[color:var(--muted)]">{f.announced ?? ""}</Td>
                  <Td>{f.relation}</Td>
                  <Td>
                    <Link href={`/deals/${f.id}`} className="hover:underline">{f.fund_or_manager}</Link>
                    <span className="block text-[0.75rem] text-[color:var(--dim)]">{f.headline}</span>
                  </Td>
                  <Td>{words(f.stage)}</Td>
                  <Td className="whitespace-nowrap">{usd(f.amount_usd)}</Td>
                  <Td className="text-[color:var(--muted)]">{f.lps.join(", ") || "Not disclosed"}</Td>
                  <Td>
                    <span className="flex flex-wrap gap-x-2 gap-y-1">
                      {(f.sources ?? []).map((s, i) => <a key={`${s.url}-${i}`} href={s.url} target="_blank" rel="noreferrer"
                        className="text-verified hover:underline">{s.publisher ?? "Source"} ↗</a>)}
                    </span>
                  </Td>
                </tr>
              ))}
            </Table>
          </div>
        </>
      )}
        </div>
      )}
      {active === "transactions" && (
        <div role="tabpanel" id="panel-transactions">
      <h2 className="eyebrow mt-10">Recent transactions</h2>
      <div className="mt-4">
        <Table head={["Date", "Role", "Type", "Counterparty", "Amount", "Country"]}>
          {p.recent.map((r) => (
            <tr key={r.id + r.role}>
              <Td className="kbd whitespace-nowrap text-[0.75rem] text-[color:var(--muted)]">{r.announced ?? ""}</Td>
              <Td>{r.role}</Td>
              <Td>{words(r.deal_type)}</Td>
              <Td>
                <Link href={`/deals/${r.id}`} className="hover:underline">
                  {r.target ?? "Deal"}
                </Link>
                <span className="block text-[0.75rem] text-[color:var(--dim)]">{r.headline}</span>
                {r.sources && r.sources.length > 0 && (
                  <span className="mt-1 flex flex-wrap gap-x-2 text-[0.75rem]">
                    {r.sources.map((s, i) => <a key={`${s.url}-${i}`} href={s.url} target="_blank" rel="noreferrer"
                      className="text-verified hover:underline">{s.publisher ?? s.title ?? "Source"} ↗</a>)}
                  </span>
                )}
              </Td>
              <Td className="whitespace-nowrap">{usd(r.amount_usd)}</Td>
              <Td>{r.country ?? "Pan-African"}</Td>
            </tr>
          ))}
        </Table>
      </div>
        </div>
      )}
    </Container>
  );
}
