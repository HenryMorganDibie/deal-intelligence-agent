import Link from "next/link";
import type { Metadata } from "next";
import { CopyLink } from "../../../../components/CopyLink";
import { Container } from "../../../../components/primitives";
import { apiHeaders, apiUrl } from "../../../../lib/api-base";
import {
  answerBlocks, briefKind, briefTitle, briefSummary, inlineParts, researchedOn, type SharedResearch,
} from "../../../../lib/shared-research";

// Shared briefs must be present in the initial HTML. Client-only loading left crawlers,
// link unfurlers and no-JS readers with an empty "Loading..." shell.
export const revalidate = 300;

export async function generateMetadata({ params }: { params: Promise<{ id: string }> }): Promise<Metadata> {
  const { id } = await params;
  const brief = await loadBrief(id);
  if (!brief) return { title: "Shared research unavailable | Deal Intelligence", robots: { index: false, follow: false } };
  const title = briefTitle(brief.question);
  const description = briefSummary(brief.answer, 240) || "Source-linked African market and investment research.";
  const url = `https://deal-intelligence.app/shared/research/${encodeURIComponent(id)}`;
  return {
    title: `${title} | Deal Intelligence`,
    description,
    alternates: { canonical: url, types: { "text/plain": `${url}/readable.txt` } },
    robots: { index: true, follow: true, "max-image-preview": "large", "max-snippet": -1 },
    openGraph: { type: "article", title, description, url, siteName: "Deal Intelligence" },
    twitter: { card: "summary", title, description },
  };
}

async function loadBrief(id: string): Promise<SharedResearch | null> {
  try {
    const response = await fetch(apiUrl(`/api/shared-research/${encodeURIComponent(id)}`), {
      headers: apiHeaders(),
      next: { revalidate: 300 },
    });
    if (!response.ok) return null;
    return (await response.json()) as SharedResearch;
  } catch {
    return null;
  }
}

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
      {answerBlocks(text).map((block, i) => {
        if (block.kind === "heading") return <h2 key={i} className="pt-3 font-display text-lg font-semibold">{block.text}</h2>;
        if (block.kind === "list") return <ul key={i} className="list-disc space-y-1.5 pl-5">{block.items.map((item, j) => <li key={j}><Rich text={item} /></li>)}</ul>;
        if (block.kind === "table") return (
          <div key={i} className="my-5 overflow-x-auto rounded-xl border hairline">
            <table className="w-full min-w-[720px] border-collapse text-left text-sm">
              <thead className="bg-[color:var(--panel)]">
                <tr>{block.headers.map((cell, j) => <th key={j} scope="col" className="border-b hairline px-4 py-3 font-semibold">{cell}</th>)}</tr>
              </thead>
              <tbody>{block.rows.map((row, ri) => <tr key={ri} className="align-top odd:bg-[color:var(--panel)]/40">
                {block.headers.map((_, ci) => <td key={ci} className="border-b hairline px-4 py-3 leading-relaxed">{row[ci] ? <Rich text={row[ci]} /> : "—"}</td>)}
              </tr>)}</tbody>
            </table>
          </div>
        );
        return <p key={i}><Rich text={block.text} /></p>;
      })}
    </div>
  );
}

export default async function SharedResearchPage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  const brief = await loadBrief(id);

  if (!brief) {
    return (
      <Container className="max-w-3xl pb-16 pt-28">
        <p className="eyebrow">Shared research</p>
        <h1 className="h2 mt-2 text-[1.75rem]">This research link is unavailable.</h1>
        <p className="mt-3 text-sm text-[color:var(--muted)]">The brief may have expired or the research service may be temporarily unavailable. Shared links last 180 days.</p>
        <Link href="/account?mode=sign-up&next=%2Fresearch" className="btn btn-primary mt-6 inline-flex">Create a free account</Link>
      </Container>
    );
  }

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
        <div className="flex items-center gap-3"><a href="#sources" className="text-sm text-verified underline-offset-4 hover:underline">View sources</a><a href={`/shared/research/${id}/readable.txt`} className="text-sm text-verified underline-offset-4 hover:underline">Plain text</a><CopyLink /></div>
      </div>

      <article className="mt-6"><Answer text={brief.answer} /></article>

      <section className="mt-12" aria-labelledby="sources">
        <h2 id="sources" className="font-display text-lg font-semibold">Sources ({sources})</h2>
        <p className="mt-1 text-xs text-[color:var(--dim)]">
          Each source as found; publishers are not all independently rated. Check material figures against the source itself.
        </p>
        <ol className="mt-4 space-y-4">
          {brief.evidence.map((item) => (
            <li key={item.n} id={`source-${item.n}`} className="scroll-mt-24 border-b hairline pb-4 text-[0.875rem]">
              <div className="flex gap-3">
                <span className="kbd w-7 shrink-0 pt-0.5 text-verified">{item.n}</span>
                <div className="min-w-0">
                  <p className="font-medium">
                    {item.url ? <a href={item.url} target="_blank" rel="noreferrer noopener" className="hover:underline">{item.title}</a> : item.title}
                  </p>
                  <p className="mt-0.5 text-xs text-[color:var(--dim)]">
                    {[item.source, item.date, item.kind?.replace(/_/g, " "), item.content_status === "snippet_only" ? "excerpt only" : null].filter(Boolean).join(" · ")}
                  </p>
                  {item.text && item.text !== item.title && (
                    item.text.length > 160 ? (
                      <details className="mt-1.5">
                        <summary className="cursor-pointer text-xs text-verified">Read source excerpt</summary>
                        <p className="mt-1 whitespace-pre-wrap text-[color:var(--muted)]">{item.text}</p>
                      </details>
                    ) : (
                      <p className="mt-1.5 whitespace-pre-wrap text-[color:var(--muted)]">{item.text}</p>
                    )
                  )}
                </div>
              </div>
            </li>
          ))}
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
