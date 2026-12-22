"use client";

import Link from "next/link";
import { useState, type FormEvent } from "react";
import { Container } from "../../../../components/primitives";
import { ErrorNote, Loading, PageHeader, Table, Td, usd, words } from "../../../../components/app/ui";
import { ApiError } from "../../../../lib/api";
import { SECTORS, get } from "../../../../lib/market";
import { APPROACH_FOOTNOTE, APPROACH_LABELS, type InvestorApproach } from "../../../../lib/investor-approach";

const STAGES = ["pre-seed", "seed", "series a", "series b", "series c", "series d", "growth", "bridge"];
const FACTOR_LABELS: Record<string, string> = {
  sector: "Sector history",
  country: "Country history",
  stage: "Stage history",
  round_size: "Reported round-size context",
  activity: "Activity recency",
};

type FitFactor = { key: string; score: number; evidence: string; deal_ids?: string[] };
type Mandate = {
  focus: string;
  geographies: string[];
  stages: string[];
  sectors: string[];
  ticket_size: number | null;
  ticket_text?: string | null;
  approach?: InvestorApproach | null;
  sources: { label: string; url: string }[];
};
type FitResult = {
  name: string;
  type: string | null;
  hq: string | null;
  mandate: Mandate | null;
  fit_score: number;
  deal_count: number;
  typical_round_usd: number | null;
  last_seen: string | null;
  factors: FitFactor[];
  recent: { id: string; target: string | null; announced: string | null; headline: string }[];
};

export default function InvestorFitPage() {
  const [sector, setSector] = useState("");
  const [country, setCountry] = useState("");
  const [stage, setStage] = useState("");
  const [roundSize, setRoundSize] = useState("");
  const [results, setResults] = useState<FitResult[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function search(event: FormEvent) {
    event.preventDefault();
    if (!sector && !country.trim() && !stage && !roundSize) {
      setError("Choose at least one opportunity characteristic.");
      return;
    }
    setBusy(true);
    setError(null);
    try {
      const response = await get<{ results: FitResult[] }>("/api/investors/fit", {
        sector: sector || undefined,
        country: country.trim() || undefined,
        stage: stage || undefined,
        target_round_usd: roundSize ? Number(roundSize) : undefined,
        limit: 50,
      });
      setResults(response.results);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Investor matches could not be loaded.");
      setResults(null);
    } finally {
      setBusy(false);
    }
  }

  return (
    <Container className="max-w-6xl py-10 lg:py-14">
      <Link href="/investors" className="text-[0.8125rem] text-[color:var(--muted)] hover:text-[color:var(--text)]">
        ← Investor screener
      </Link>
      <div className="mt-4">
        <PageHeader eyebrow="Investor discovery" title="Find investors with relevant deal history">
          Matches are ranked from reported equity rounds in the database. The score reflects evidence fit, not a probability of investment.
        </PageHeader>
      </div>

      <form onSubmit={search} className="panel grid gap-3 p-4 sm:grid-cols-2 lg:grid-cols-4">
        <label className="text-xs text-[color:var(--muted)]">
          Sector
          <select value={sector} onChange={(event) => setSector(event.target.value)} className="field mt-1 w-full">
            <option value="">Any sector</option>
            {SECTORS.map((value) => <option key={value} value={value}>{words(value)}</option>)}
          </select>
        </label>
        <label className="text-xs text-[color:var(--muted)]">
          Country
          <input value={country} onChange={(event) => setCountry(event.target.value)} placeholder="e.g. Kenya or KE"
            className="field mt-1 w-full" maxLength={60} />
        </label>
        <label className="text-xs text-[color:var(--muted)]">
          Stage
          <select value={stage} onChange={(event) => setStage(event.target.value)} className="field mt-1 w-full">
            <option value="">Any stage</option>
            {STAGES.map((value) => <option key={value} value={value}>{words(value)}</option>)}
          </select>
        </label>
        <label className="text-xs text-[color:var(--muted)]">
          Target reported round size (USD)
          <input type="number" min="1" step="100000" value={roundSize}
            onChange={(event) => setRoundSize(event.target.value)} placeholder="e.g. 5000000" className="field mt-1 w-full" />
        </label>
        <div className="flex items-end sm:col-span-2 lg:col-span-4">
          <button type="submit" disabled={busy} className="btn btn-primary h-10 px-4 text-sm">
            {busy ? "Finding matches…" : "Find investors"}
          </button>
        </div>
      </form>

      {error && <div className="mt-4"><ErrorNote message={error} /></div>}
      {busy && <div className="mt-6"><Loading label="Comparing reported investor activity…" /></div>}
      {results !== null && !busy && (
        <div className="mt-6">
          <p className="mb-3 text-xs leading-relaxed text-[color:var(--muted)]">
            Reported round sizes describe rounds an investor joined; they are not its cheque size. Public mandates are linked to firm sources and are shown only when curated. {APPROACH_FOOTNOTE} Missing history is not evidence that an investor is unsuitable.
          </p>
          {results.length ? (
            <Table head={["Investor", "Evidence-fit score", "Why it matched", "Public mandate", "Typical reported round", "Last seen", "Recent reported activity"]}>
              {results.map((result) => (
                <tr key={result.name}>
                  <Td>
                    <Link href={`/investors/${encodeURIComponent(result.name)}`} className="hover:underline">{result.name}</Link>
                    <span className="block text-xs text-[color:var(--muted)]">
                      {words(result.type) || "Investor"}{result.hq ? ` · ${result.hq}` : ""}
                    </span>
                  </Td>
                  <Td className="font-medium">{result.fit_score}/100</Td>
                  <Td className="min-w-56">
                    <ul className="space-y-1">
                      {result.factors.map((factor) => (
                        <li key={factor.key} className="text-[0.75rem]">
                          <span className="text-[color:var(--muted)]">{FACTOR_LABELS[factor.key] ?? factor.key}:</span> {factor.evidence}
                          {factor.deal_ids?.length ? (
                            <span className="ml-1">
                              {factor.deal_ids.map((id, index) => (
                                <span key={id}>{index > 0 ? ", " : ""}<Link href={`/deals/${id}`} className="text-verified hover:underline">Evidence {index + 1}</Link></span>
                              ))}
                            </span>
                          ) : null}
                        </li>
                      ))}
                    </ul>
                  </Td>
                  <Td className="min-w-56">
                    {result.mandate ? (
                      <>
                        <p>{result.mandate.focus}</p>
                        <p className="mt-1 text-[0.7rem] text-[color:var(--muted)]">
                          {[
                            result.mandate.geographies.length ? `Geography: ${result.mandate.geographies.join(", ")}` : "",
                            result.mandate.stages.length ? `Stages: ${result.mandate.stages.join(", ")}` : "",
                            result.mandate.sectors.length ? `Sectors: ${result.mandate.sectors.join(", ")}` : "",
                          ].filter(Boolean).join(" · ")}
                        </p>
                        {result.mandate.ticket_text && (
                          <p className="mt-1 text-[0.7rem] text-[color:var(--muted)]">Cheque size, as the firm states it: {result.mandate.ticket_text}</p>
                        )}
                        {result.mandate.approach && (
                          <p className="mt-1 text-[0.7rem]">
                            <span className="text-[color:var(--muted)]">How to approach: </span>
                            {result.mandate.approach.url ? (
                              <a className="text-verified hover:underline" href={result.mandate.approach.url} target="_blank" rel="noreferrer">
                                {APPROACH_LABELS[result.mandate.approach.route]} ↗
                              </a>
                            ) : <span>{APPROACH_LABELS[result.mandate.approach.route]}</span>}
                            <span className="block text-[color:var(--dim)]">{result.mandate.approach.note} Checked {result.mandate.approach.checked_on}.</span>
                          </p>
                        )}
                        <a className="mt-1 inline-block text-[0.7rem] text-verified hover:underline"
                          href={result.mandate.sources[0]?.url} target="_blank" rel="noreferrer">
                          {result.mandate.sources[0]?.label ?? "Firm source"} ↗
                        </a>
                      </>
                    ) : <span className="text-[0.75rem] text-[color:var(--muted)]">No source-verified mandate on file</span>}
                  </Td>
                  <Td className="whitespace-nowrap">{usd(result.typical_round_usd ?? undefined)}</Td>
                  <Td className="kbd whitespace-nowrap text-xs text-[color:var(--muted)]">{result.last_seen ?? "—"}</Td>
                  <Td className="min-w-48">
                    <ul className="space-y-1">
                      {result.recent.map((deal) => (
                        <li key={deal.id}>
                          <Link href={`/deals/${deal.id}`} className="hover:underline">{deal.target ?? "Deal"}</Link>
                          <span className="block text-[0.7rem] text-[color:var(--dim)]">{deal.announced ?? ""}</span>
                        </li>
                      ))}
                    </ul>
                    <p className="mt-1 text-[0.7rem] text-[color:var(--dim)]">Last reported equity activity is not proof of available capital.</p>
                  </Td>
                </tr>
              ))}
            </Table>
          ) : <p className="text-sm text-[color:var(--muted)]">No investor matches found in reported equity rounds for those criteria.</p>}
        </div>
      )}
    </Container>
  );
}
