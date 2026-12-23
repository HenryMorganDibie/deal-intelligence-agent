"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { Container } from "../../../../components/primitives";
import { ErrorNote, Loading, PageHeader } from "../../../../components/app/ui";
import { ApiError } from "../../../../lib/api";
import { get } from "../../../../lib/market";

type Programme = {
  name: string;
  kind: "grant" | "accelerator" | "fellowship" | "competition" | "fund";
  run_by: string;
  offer_text: string;
  equity_taken: "yes" | "no" | "not_stated";
  who_can_apply: string;
  route: "programme_application" | "contact_page" | "not_stated";
  url: string;
  note: string;
  checked_on: string;
  sources: { label: string; url: string }[];
  evidence_note: string;
  review: {
    state: "current" | "reverify";
    reasons: string[];
    reviewed_days_ago: number;
    page_check: { status: string; last_read: string | null; changed_on: string | null } | null;
  };
};

function pageCheckLine(check: Programme["review"]["page_check"]): string {
  if (!check || !check.last_read) return "The official page has not been read automatically yet.";
  if (check.status === "ok") {
    return check.changed_on
      ? `Official page read ${check.last_read}; its text changed on ${check.changed_on}.`
      : `Official page read ${check.last_read}; its text matches what was reviewed.`;
  }
  if (check.status === "blocked") return `Official page read ${check.last_read}, but it could not be read in full in this review.`;
  if (check.status === "gone") return `Official page read ${check.last_read}; it no longer exists at this address.`;
  if (check.status === "moved") return `Official page read ${check.last_read}; it now redirects to a different site.`;
  return `Official page read ${check.last_read}, but it could not be reached.`;
}

const KIND_LABELS: Record<Programme["kind"], string> = {
  grant: "Grant",
  accelerator: "Accelerator",
  fellowship: "Fellowship",
  competition: "Prize or competition",
  fund: "Fund",
};
const EQUITY_LABELS: Record<Programme["equity_taken"], string> = {
  yes: "Takes equity, as the programme states",
  no: "Equity-free, as the programme states",
  not_stated: "Equity terms not stated on the page read",
};

export default function FounderProgrammesPage() {
  const [programmes, setProgrammes] = useState<Programme[] | null>(null);
  const [note, setNote] = useState("");
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    get<{ programmes: Programme[]; note: string }>("/api/founder-programmes")
      .then((response) => {
        setProgrammes(response.programmes);
        setNote(response.note);
      })
      .catch((err) => setError(err instanceof ApiError ? err.message : "Programmes could not be loaded."));
  }, []);

  return (
    <Container className="max-w-5xl py-10 lg:py-14">
      <Link href="/investors" className="text-[0.8125rem] text-[color:var(--muted)] hover:text-[color:var(--text)]">
        ← Investor screener
      </Link>
      <div className="mt-4">
        <PageHeader eyebrow="Funding beyond equity rounds" title="Grants, accelerators and prizes for African founders">
          Each entry is described from the programme&apos;s own pages. Deadlines and whether a call is open are not recorded because they change, so check the programme&apos;s page before you apply.
        </PageHeader>
      </div>
      {error && <ErrorNote message={error} />}
      {!programmes && !error && <Loading label="Loading programmes…" />}
      {programmes && (
        <>
          <p className="mb-4 text-xs leading-relaxed text-[color:var(--muted)]">{note} This is a curated list, not every programme. Looking for investors instead?{" "}
            <Link href="/investors/fit" className="text-verified hover:underline">Find investor fit</Link>.</p>
          <ul className="grid gap-4">
            {programmes.map((p) => (
              <li key={p.name} className="panel p-4">
                <div className="flex flex-wrap items-baseline justify-between gap-2">
                  <h2 className="text-base font-medium">
                    {p.name}
                    {p.review.state === "reverify" && (
                      <span className="ml-2 rounded-full border border-[color:var(--border)] px-2 py-0.5 align-middle text-[0.65rem] font-normal text-[color:var(--muted)]">
                        Being re-verified
                      </span>
                    )}
                  </h2>
                  <span className="text-xs text-[color:var(--muted)]">{KIND_LABELS[p.kind]} · {p.run_by}</span>
                </div>
                <dl className="mt-3 grid gap-3 text-sm sm:grid-cols-2">
                  <div className="sm:col-span-2">
                    <dt className="text-xs text-[color:var(--dim)]">Offer, as the programme states it</dt>
                    <dd>{p.offer_text}</dd>
                  </div>
                  <div>
                    <dt className="text-xs text-[color:var(--dim)]">Equity</dt>
                    <dd>{EQUITY_LABELS[p.equity_taken]}</dd>
                  </div>
                  <div>
                    <dt className="text-xs text-[color:var(--dim)]">Who can apply</dt>
                    <dd>{p.who_can_apply}</dd>
                  </div>
                  <div className="sm:col-span-2">
                    <dt className="text-xs text-[color:var(--dim)]">How to apply</dt>
                    <dd>
                      <a href={p.url} target="_blank" rel="noreferrer" className="text-verified hover:underline">Official page ↗</a>
                      <span className="block text-xs text-[color:var(--muted)]">{p.note} Reviewed {p.checked_on} ({p.review.reviewed_days_ago} days ago).</span>
                    </dd>
                  </div>
                </dl>
                <p className="mt-3 text-[0.7rem] text-[color:var(--dim)]">{p.evidence_note}</p>
                <p className="mt-1 text-[0.7rem] text-[color:var(--muted)]">
                  {pageCheckLine(p.review.page_check)}
                  {p.review.reasons.length > 0 && <> Re-verification due: {p.review.reasons.join(" ")}</>}
                </p>
                <p className="mt-1 flex flex-wrap gap-x-3 text-[0.7rem]">
                  {p.sources.map((source) => (
                    <a key={source.url} href={source.url} target="_blank" rel="noreferrer" className="text-verified hover:underline">{source.label} ↗</a>
                  ))}
                </p>
              </li>
            ))}
          </ul>
        </>
      )}
    </Container>
  );
}
