"use client";

import Link from "next/link";
import { use, useEffect, useState } from "react";
import { Container } from "../../../../components/primitives";
import { Loading, PageHeader, Pill, words } from "../../../../components/app/ui";
import { ApiError } from "../../../../lib/api";
import { get, type ResearchResult } from "../../../../lib/market";

function PublicAnswer({ text }: { text: string }) {
  const paragraphs = text.split(/\n\s*\n/).filter(Boolean);
  return (
    <article className="panel mt-4 space-y-4 p-5 text-[0.9375rem] leading-relaxed">
      {paragraphs.map((paragraph, index) => (
        <p key={index} className="whitespace-pre-wrap">
          {paragraph.split(/(\[\d{1,3}\]|\*\*[^*]+\*\*)/g).map((part, partIndex) => {
            const citation = /^\[(\d{1,3})\]$/.exec(part);
            const bold = /^\*\*(.+)\*\*$/.exec(part);
            if (citation) return <a key={partIndex} href={`#ev-${citation[1]}`} className="mx-0.5 align-super text-xs text-verified hover:underline">{citation[1]}</a>;
            if (bold) return <strong key={partIndex}>{bold[1]}</strong>;
            return part;
          })}
        </p>
      ))}
    </article>
  );
}

export default function SharedResearchPage(props: { params: Promise<{ id: string }> }) {
  const { id } = use(props.params);
  const [result, setResult] = useState<ResearchResult | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    get<ResearchResult>(`/api/shared-research/${encodeURIComponent(id)}`)
      .then(setResult)
      .catch((err) => setError(err instanceof ApiError ? err.message : "This research link is unavailable."));
  }, [id]);

  if (error) {
    return (
      <Container className="max-w-4xl py-14">
        <PageHeader eyebrow="Shared research" title="This research link is unavailable." />
        <p className="mt-3 text-sm text-[color:var(--muted)]">{error}</p>
        <Link href="/account?mode=sign-up&next=%2Fresearch" className="btn btn-primary mt-6 inline-flex">Create a free account</Link>
      </Container>
    );
  }
  if (!result) return <Container className="max-w-4xl py-14"><Loading /></Container>;

  const validation = result.validation;
  return (
    <Container className="max-w-4xl py-10 lg:py-14">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <Pill value="Shared research" title="Read-only public link" />
        <Link href="/account?mode=sign-up&next=%2Fresearch" className="text-sm text-verified hover:underline">Create an account to run your own research →</Link>
      </div>
      <PageHeader eyebrow="Deal Intelligence · Research brief" title={result.question}>
        This is a read-only research brief shared by its creator. You do not need an account to review the answer, evidence or limitations.
      </PageHeader>

      <div className="mt-5 flex flex-wrap items-center gap-2 text-xs text-[color:var(--dim)]">
        <Pill value={result.mode === "llm" ? "LLM-written" : "deterministic"} title="Answer mode" />
        <span>{result.mode === "llm" ? `Written by ${result.model ?? "the LLM"} from the evidence below` : "Deterministic summary"}</span>
        {validation && <span>· {Math.round(validation.grounded_share * 100)}% of factual sentences have a citation, not a claim-accuracy score</span>}
      </div>

      {validation && (validation.uncited_sentences.length > 0 || validation.grounded_share < 1 || (validation.weakly_supported_sentences?.length ?? 0) > 0) && (
        <div className="mt-4 rounded-lg border border-amber-500/30 bg-amber-500/5 p-3 text-sm">
          <strong>Evidence review needed.</strong> Some factual statements are uncited or have low keyword overlap with cited sources. Citation presence does not prove correctness; verify material claims against the linked source documents.
        </div>
      )}

      <h2 className="eyebrow mt-8">Research answer</h2>
      <PublicAnswer text={result.answer} />

      {result.limitations?.length ? (
        <details className="mt-5 rounded-xl border hairline p-4" open>
          <summary className="cursor-pointer text-sm font-semibold">Research scope and limitations ({result.limitations.length})</summary>
          <ul className="mt-3 list-disc space-y-1 pl-5 text-xs text-[color:var(--muted)]">
            {result.limitations.map((note, index) => <li key={index}>{note}</li>)}
          </ul>
        </details>
      ) : null}

      {result.evidence_coverage?.length ? (
        <section className="mt-6 rounded-xl border hairline p-4" aria-label="Evidence coverage">
          <h2 className="text-sm font-semibold">Evidence retrieved</h2>
          <ul className="mt-3 flex flex-wrap gap-2">
            {result.evidence_coverage.map((item) => (
              <li key={item.kind} className="rounded-full border hairline px-3 py-1 text-xs text-[color:var(--muted)]">
                {words(item.kind)}: {item.items}{item.latest_source_date ? ` · latest ${item.latest_source_date}` : ""}{item.distinct_source_domains ? ` · ${item.distinct_source_domains} domains` : ""}
              </li>
            ))}
          </ul>
          <p className="mt-2 text-xs text-[color:var(--dim)]">Counts describe the evidence retrieved for this question, not all information available in the market.</p>
        </section>
      ) : null}

      <h2 className="eyebrow mt-10">Evidence ({result.evidence.length})</h2>
      <ol className="mt-3 space-y-3">
        {result.evidence.map((item) => (
          <li key={item.n} id={`ev-${item.n}`} className="border-b hairline pb-3 text-[0.8125rem]">
            <div className="flex flex-wrap items-baseline gap-2">
              <span className="kbd text-verified">[{item.n}]</span>
              <span className="text-xs text-[color:var(--dim)]">{words(item.kind)}{item.source ? ` · ${item.source}` : ""}{item.date ? ` · ${item.date}` : ""}{item.source_quality ? ` · ${item.source_quality}` : ""}{item.content_status === "snippet_only" ? " · snippet only" : ""}</span>
            </div>
            <p className="mt-1">{item.url ? <a href={item.url} target="_blank" rel="noreferrer noopener" className="hover:underline">{item.title}</a> : item.title}</p>
            {item.text !== item.title && <p className="mt-1 text-[color:var(--muted)]">{item.text}</p>}
            {item.source_quality_note && <p className="mt-1 text-xs text-[color:var(--dim)]">{item.source_quality_note}</p>}
          </li>
        ))}
      </ol>

      <div className="mt-10 rounded-2xl border hairline bg-[color:var(--panel)] p-5">
        <p className="text-sm font-semibold">Want to research another company or market?</p>
        <p className="mt-1 text-sm text-[color:var(--muted)]">Create a free Deal Intelligence account to run your own research briefs, save your work and explore the platform.</p>
        <Link href="/account?mode=sign-up&next=%2Fresearch" className="btn btn-primary mt-4 inline-flex">Create a free account</Link>
        <p className="mt-3 text-xs text-[color:var(--dim)]">Already have an account? <Link href="/account?next=%2Fresearch" className="underline hover:text-[color:var(--text)]">Sign in</Link>.</p>
      </div>
    </Container>
  );
}
