"use client";

import Link from "next/link";
import { use, useEffect, useState } from "react";
import { Container } from "../../../../components/primitives";
import { Loading, words } from "../../../../components/app/ui";
import { ApiError } from "../../../../lib/api";
import { get } from "../../../../lib/market";
import {
  answerBlocks, briefKind, briefTitle, inlineParts, researchedOn, type SharedResearch,
} from "../../../../lib/shared-research";

function Rich({ text }: { text: string }) {
  return (
    <>
      {inlineParts(text).map((part, i) => {
        if (part.kind === "bold") return <strong key={i}>{part.text}</strong>;
        if (part.kind === "text") return <span key={i}>{part.text}</span>;
        return (
          <sup key={i} className="ml-0.5 whitespace-nowrap text-[0.7rem] text-[color:var(--dim)]">
            [{part.refs.map((n, j) => (
              <span key={n}>{j > 0 && ", "}<a href={`#source-${n}`} className="text-verified hover:underline">{n}</a></span>
            ))}]
          </sup>
        );
      })}
    </>
  );
}

function Answer({ text }: { text: string }) {
  return (
    <div className="space-y-4 text-[1rem] leading-[1.75]">
      {answerBlocks(text).map((b, i) => {
        if (b.kind === "heading") return <h2 key={i} className="pt-3 font-display text-lg font-semibold">{b.text}</h2>;
        if (b.kind === "list") return <ul key={i} className="list-disc space-y-1.5 pl-5">{b.items.map((t, j) => <li key={j}><Rich text={t} /></li>)}</ul>;
        return <p key={i}><Rich text={b.text} /></p>;
      })}
    </div>
  );
}

function CopyLink() {
  const [copied, setCopied] = useState(false);
  return (
    <button type="button" className="btn btn-ghost h-9 px-3 text-sm" onClick={async () => {
      try { await navigator.clipboard.writeText(window.location.href); setCopied(true); window.setTimeout(() => setCopied(false), 2000); }
      catch { /* the address bar still has the link */ }
    }}>{copied ? "Link copied" : "Copy link"}</button>
  );
}

export default function SharedResearchPage(props: { params: Promise<{ id: string }> }) {
  const { id } = use(props.params);
  const [brief, setBrief] = useState<SharedResearch | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [open, setOpen] = useState<Set<number>>(new Set());

  useEffect(() => {
    get<SharedResearch>(`/api/shared-research/${encodeURIComponent(id)}`)
      .then(setBrief)
      .catch((err) => setError(err instanceof ApiError ? err.message : "This research link is unavailable."));
  }, [id]);

  if (error) {
    return (
      <Container className="max-w-3xl pb-16 pt-28">
        <p className="eyebrow">Shared research</p>
        <h1 className="h2 mt-2 text-[1.75rem]">This research link is unavailable.</h1>
        <p className="mt-3 text-sm text-[color:var(--muted)]">{error} Shared links last 180 days.</p>
        <Link href="/account?mode=sign-up&next=%2Fresearch" className="btn btn-primary mt-6 inline-flex">Create a free account</Link>
      </Container>
    );
  }
  if (!brief) return <Container className="max-w-3xl pb-16 pt-28"><Loading /></Container>;

  const date = researchedOn(brief.researched_at);
  const sources = brief.evidence.length;
  const grounded = brief.validation?.grounded_share;
  return (
    <Container className="max-w-3xl pb-16 pt-24 lg:pt-28">
      <p className="eyebrow">{briefKind(brief.question)}{date ? ` · ${date}` : ""}</p>
      <h1 className="h2 mt-2 text-[1.75rem] leading-tight sm:text-[2.25rem]">{briefTitle(brief.question)}</h1>
      <div className="mt-4 flex flex-wrap items-center justify-between gap-3 border-b hairline pb-5">
        <p className="text-sm text-[color:var(--muted)]">
          Shared from Deal Intelligence. Written from {sources} source{sources === 1 ? "" : "s"}, each numbered and linked below.
        </p>
        <CopyLink />
      </div>

      <article className="mt-6"><Answer text={brief.answer} /></article>

      <section className="mt-12" aria-labelledby="sources">
        <h2 id="sources" className="font-display text-lg font-semibold">Sources ({sources})</h2>
        <p className="mt-1 text-xs text-[color:var(--dim)]">
          Each source as found; publishers are not all independently rated. Check material figures against the source itself.
        </p>
        <ol className="mt-4 space-y-4">
          {brief.evidence.map((item) => {
            const expanded = open.has(item.n);
            const showText = item.text && item.text !== item.title;
            return (
              <li key={item.n} id={`source-${item.n}`} className="scroll-mt-24 border-b hairline pb-4 text-[0.875rem]">
                <div className="flex gap-3">
                  <span className="kbd w-7 shrink-0 pt-0.5 text-verified">{item.n}</span>
                  <div className="min-w-0">
                    <p className="font-medium">{item.url ? <a href={item.url} target="_blank" rel="noreferrer noopener" className="hover:underline">{item.title}</a> : item.title}</p>
                    <p className="mt-0.5 text-xs text-[color:var(--dim)]">
                      {[item.source, item.date, words(item.kind), item.content_status === "snippet_only" ? "excerpt only" : null].filter(Boolean).join(" · ")}
                    </p>
                    {showText && (
                      <>
                        <p className={`mt-1.5 text-[color:var(--muted)] ${expanded ? "" : "line-clamp-2"}`}>{item.text}</p>
                        {item.text.length > 160 && (
                          <button type="button" className="mt-1 text-xs text-verified hover:underline" onClick={() => setOpen((s) => {
                            const n = new Set(s); if (n.has(item.n)) n.delete(item.n); else n.add(item.n); return n;
                          })}>{expanded ? "Show less" : "Show more"}</button>
                        )}
                      </>
                    )}
                  </div>
                </div>
              </li>
            );
          })}
        </ol>
      </section>

      <details className="mt-10 rounded-xl border hairline p-4 text-sm">
        <summary className="cursor-pointer font-medium">How this brief was made</summary>
        <div className="mt-3 space-y-2 text-[color:var(--muted)]">
          <p>
            {brief.mode === "llm"
              ? "The answer was written by AI using only the numbered sources above; it was not allowed to add figures of its own."
              : "The answer was assembled by rules from the numbered sources above, without AI writing."}
            {grounded != null && ` ${Math.round(grounded * 100)}% of its factual sentences cite a source. A citation shows where a claim comes from; it does not prove the source is right.`}
          </p>
          {brief.validation?.needs_review && <p>Some statements cite a source only loosely or not at all; treat those as leads to check.</p>}
          {brief.limitations?.length ? (
            <ul className="list-disc space-y-1 pl-5 text-xs">{brief.limitations.map((note, i) => <li key={i}>{note}</li>)}</ul>
          ) : null}
        </div>
      </details>

      <div className="mt-10 rounded-2xl border hairline bg-[color:var(--panel)] p-5">
        <p className="font-medium">Research any African company or market the same way</p>
        <p className="mt-1 text-sm text-[color:var(--muted)]">A free account runs source-linked research briefs, saves your work, and covers deals, listed markets and companies across 54 countries.</p>
        <div className="mt-4 flex flex-wrap items-center gap-3">
          <Link href="/account?mode=sign-up&next=%2Fresearch" className="btn btn-primary inline-flex">Create a free account</Link>
          <Link href="/account?next=%2Fresearch" className="text-sm text-[color:var(--muted)] underline-offset-4 hover:underline">Sign in</Link>
        </div>
      </div>
    </Container>
  );
}
