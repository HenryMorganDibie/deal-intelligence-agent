import type { Metadata } from "next";
import Link from "next/link";
import { EditionChart } from "../../../../components/EditionChart";
import { CopyLink } from "../../../../components/CopyLink";
import { DownloadReport } from "../../../../components/DownloadReport";
import { ShareEdition } from "../../../../components/ShareEdition";
import { TransactionRegister, type TransactionRow } from "../../../../components/TransactionRegister";
import { Container } from "../../../../components/primitives";
import { apiHeaders, apiUrl } from "../../../../lib/api-base";
import {
  briefKind, briefTitle, inlineParts, researchedOn, type SharedResearch,
} from "../../../../lib/shared-research";
import type { EvidenceItem } from "../../../../lib/market";

export const revalidate = 300;

/** A draft edition is read through a signed preview link and never cached; a published one is cached for five minutes. */
async function loadBrief(id: string, preview?: string): Promise<SharedResearch | null> {
  try {
    const url = preview
      ? apiUrl(`/api/monitor-editions/${encodeURIComponent(id)}/preview?sig=${encodeURIComponent(preview)}`)
      : apiUrl(`/api/shared-research/${encodeURIComponent(id)}`);
    const response = await fetch(url, preview ? { headers: apiHeaders(), cache: "no-store" } : {
      headers: apiHeaders(),
      next: { revalidate: 300 },
    });
    if (!response.ok) return null;
    return (await response.json()) as SharedResearch;
  } catch {
    return null;
  }
}

type ReportBlock =
  | { kind: "heading"; text: string; id: string }
  | { kind: "paragraph"; text: string }
  | { kind: "list"; items: string[] }
  | { kind: "table"; rows: string[][] };

function slug(text: string): string {
  return text.toLowerCase().normalize("NFKD").replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, "").slice(0, 64);
}

function reportBlocks(answer: string): ReportBlock[] {
  const out: ReportBlock[] = [];
  const chunks = (answer || "").replace(/\r\n/g, "\n").split(/\n\s*\n/);
  for (const raw of chunks) {
    const part = raw.trim();
    if (!part) continue;
    const lines = part.split("\n").map((line) => line.trim()).filter(Boolean);
    const isTable = lines.length >= 2 && lines.every((line) => line.startsWith("|") && line.endsWith("|"));
    if (isTable) {
      const rows = lines.map((line) => line.slice(1, -1).split("|").map((cell) => cell.trim()));
      const body = rows.filter((row) => !row.every((cell) => /^:?-{3,}:?$/.test(cell)));
      if (body.length) out.push({ kind: "table", rows: body });
      continue;
    }
    if (lines.every((line) => /^[-*•]\s+/.test(line))) {
      out.push({ kind: "list", items: lines.map((line) => line.replace(/^[-*•]\s+/, "")) });
      continue;
    }
    const md = /^#{1,4}\s+(.+)$/.exec(part);
    const bold = /^\*\*([^*]+)\*\*:?$/.exec(part);
    if (md || bold) {
      const text = (md?.[1] || bold?.[1] || "").replace(/\*\*/g, "").trim();
      out.push({ kind: "heading", text, id: slug(text) || `section-${out.length + 1}` });
      continue;
    }
    if (lines.length === 1 && part.split(/\s+/).length <= 8 && part.length <= 70 && !/\[\d{1,3}\]/.test(part) && !/[.:;!?,]$/.test(part)) {
      out.push({ kind: "heading", text: part, id: slug(part) || `section-${out.length + 1}` });
      continue;
    }
    out.push({ kind: "paragraph", text: part });
  }
  return out;
}

function Rich({ text }: { text: string }) {
  return (
    <>
      {inlineParts(text).map((part, i) => {
        if (part.kind === "bold") return <strong key={i} className="font-semibold text-[color:var(--text)]">{part.text}</strong>;
        if (part.kind === "text") return <span key={i}>{part.text}</span>;
        return (
          <sup key={i} className="ml-1 whitespace-nowrap text-[0.7rem] text-[color:var(--dim)]">
            {part.refs.map((n, j) => (
              <span key={n}>{j > 0 ? ", " : ""}<a href={`#source-${n}`} className="font-medium text-verified hover:underline">[{n}]</a></span>
            ))}
          </sup>
        );
      })}
    </>
  );
}

function Answer({ blocks, transactionRows }: { blocks: ReportBlock[]; transactionRows: TransactionRow[] }) {
  return (
    <div className="report-prose">
      {blocks.map((block, i) => {
        if (block.kind === "heading") return (<div key={i}><h2 id={block.id} className="scroll-mt-28 pt-8 font-display text-[1.35rem] font-semibold tracking-tight sm:text-2xl">{block.text}</h2>{block.text.toLowerCase().includes("transaction and development status register") && transactionRows.length > 0 ? <TransactionRegister rows={transactionRows} /> : null}</div>);
        if (block.kind === "list") return <ul key={i} className="my-5 space-y-3 pl-5 text-[0.98rem] leading-7 marker:text-verified">{block.items.map((item, j) => <li key={j} className="pl-1"><Rich text={item} /></li>)}</ul>;
        if (block.kind === "table") return (
          <div key={i} className="my-7 overflow-x-auto rounded-xl border hairline">
            <table className="w-full min-w-[620px] border-collapse text-left text-sm">
              <thead className="bg-[color:var(--panel)]"><tr>{block.rows[0].map((cell, j) => <th key={j} className="border-b hairline px-4 py-3 font-semibold text-[color:var(--text)]">{cell}</th>)}</tr></thead>
              <tbody>{block.rows.slice(1).map((row, ri) => <tr key={ri} className="align-top">{row.map((cell, ci) => <td key={ci} className="border-b hairline px-4 py-3 leading-6 text-[color:var(--muted)]"><Rich text={cell} /></td>)}</tr>)}</tbody>
            </table>
          </div>
        );
        return <p key={i} className="my-5 text-[0.98rem] leading-[1.85] text-[color:var(--muted)]"><Rich text={block.text} /></p>;
      })}
    </div>
  );
}

function sourceQuality(item: EvidenceItem): string {
  if (item.source_quality) return item.source_quality;
  if (item.content_status === "article_text_retrieved") return "Article text retrieved";
  if (item.content_status === "snippet_only" || item.content_status === "injected_search_snippet") return "Search excerpt only";
  if (!item.url) return "No direct source link";
  return "Publisher not independently rated";
}

function SourceCard({ item }: { item: EvidenceItem }) {
  return (
    <li id={`source-${item.n}`} className="scroll-mt-28 border-b hairline py-5 first:pt-0">
      <div className="flex gap-4">
        <span className="mt-0.5 flex h-8 w-8 shrink-0 items-center justify-center rounded-lg border hairline font-mono text-xs text-verified">{String(item.n).padStart(2, "0")}</span>
        <div className="min-w-0 flex-1">
          <div className="flex flex-wrap items-center gap-x-3 gap-y-1 text-[0.68rem] uppercase tracking-[0.12em] text-[color:var(--dim)]">
            <span>{item.source || "Source publisher unavailable"}</span>
            {item.date && <span>{item.date}</span>}
            <span>{sourceQuality(item)}</span>
          </div>
          <h3 className="mt-2 text-[0.98rem] font-semibold leading-6">
            {item.url ? <a href={item.url} target="_blank" rel="noreferrer noopener" className="decoration-verified/50 underline-offset-4 hover:text-verified hover:underline">{item.title}</a> : item.title}
          </h3>
          {item.text && item.text !== item.title && <p className="mt-2 whitespace-pre-wrap text-sm leading-6 text-[color:var(--muted)]">{item.text}</p>}
          {item.source_quality_note && <p className="mt-2 text-xs leading-5 text-[color:var(--dim)]">{item.source_quality_note}</p>}
          {item.url && <a href={item.url} target="_blank" rel="noreferrer noopener" className="mt-3 inline-flex text-xs font-medium text-verified hover:underline">Open original source ↗</a>}
        </div>
      </div>
    </li>
  );
}

type PageProps = { params: Promise<{ id: string }>; searchParams: Promise<{ preview?: string | string[] }> };

const previewOf = (value: string | string[] | undefined) => (typeof value === "string" && /^[a-f0-9]{64}$/.test(value) ? value : undefined);

/** A draft preview is for the owner only: search engines are told to leave it alone. */
export async function generateMetadata({ searchParams }: Pick<PageProps, "searchParams">): Promise<Metadata> {
  return previewOf((await searchParams).preview) ? { robots: { index: false, follow: false } } : {};
}

export default async function SharedResearchPage({ params, searchParams }: PageProps) {
  const { id } = await params;
  const preview = previewOf((await searchParams).preview);
  const brief = await loadBrief(id, preview);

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

  const blocks = reportBlocks(brief.answer);
  const headings = blocks.filter((block): block is Extract<ReportBlock, { kind: "heading" }> => block.kind === "heading");
  const registerIndex = blocks.findIndex((block, index) => {
    const previous = blocks[index - 1];
    return block.kind === "table"
      && previous?.kind === "heading"
      && previous.text.toLowerCase().includes("transaction and development status register");
  });
  // Main sections only (Executive summary, At a glance, and the numbered markets) for the phone menu.
  const jumpLinks = blocks
    .filter((block): block is Extract<ReportBlock, { kind: "heading" }> => block.kind === "heading")
    .filter((heading) => /^(\d+\.\s|executive summary|at a glance)/i.test(heading.text));
  const register = registerIndex >= 0 ? blocks[registerIndex] as Extract<ReportBlock, { kind: "table" }> : null;
  const transactionRows: TransactionRow[] = register?.rows.slice(1).map((row) => ({ market: row[0] || "Unspecified", transaction: row[1] || "Unnamed transaction", value: row[2] || "Not disclosed", status: row[3] || "Status not stated", qualification: row[4] || "No additional qualification supplied" })) || [];
  const sources = brief.evidence || [];
  const publishers = new Set(sources.map((item) => item.source).filter(Boolean));
  const directText = sources.filter((item) => item.content_status === "article_text_retrieved").length;
  const excerptOnly = sources.filter((item) => item.content_status === "snippet_only" || item.content_status === "injected_search_snippet").length;
  const grounded = brief.validation?.grounded_share;
  const date = researchedOn(brief.researched_at);
  const title = briefTitle(brief.question);
  const executiveSummaryIndex = blocks.findIndex((block) => block.kind === "heading" && block.text.toLowerCase().includes("executive summary"));
  const summary = (executiveSummaryIndex >= 0 ? blocks.slice(executiveSummaryIndex + 1).find((block) => block.kind === "paragraph") : blocks.find((block) => block.kind === "paragraph")) as Extract<ReportBlock, { kind: "paragraph" }> | undefined;

  return (
    <div className="pb-20">
      {preview && (
        <div role="note" className="border-b hairline bg-[color:var(--panel)] pt-20 text-center text-sm text-[color:var(--muted)]">
          <p className="mx-auto max-w-3xl px-4 py-3"><strong className="text-[color:var(--text)]">Draft preview, not published.</strong> This edition was built automatically and is visible only through this link until it is approved.</p>
        </div>
      )}
      <div className="border-b hairline bg-[color:var(--panel)]">
        <Container className="max-w-7xl pb-10 pt-24 sm:pb-14 lg:pt-28">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <p className="eyebrow">Deal Intelligence <span className="mx-2 text-[color:var(--dim)]">/</span> Research publication</p>
            <div className="flex items-center gap-3 text-xs text-[color:var(--muted)]">
              <span>{date || "Research note"}</span><span className="h-1 w-1 rounded-full bg-verified" /><span>{preview ? "Draft preview" : "Public edition"}</span>
            </div>
          </div>
          <div className="mt-12 grid gap-10 lg:grid-cols-[minmax(0,1fr)_260px] lg:items-end">
            <div className="max-w-4xl">
              <p className="eyebrow text-verified">{briefKind(brief.question)}</p>
              <h1 className="mt-5 max-w-4xl font-display text-[2.5rem] font-semibold leading-[1.04] tracking-[-0.045em] sm:text-5xl lg:text-[4.25rem]">{title}</h1>
              {summary && <p className="mt-7 max-w-3xl text-lg leading-8 text-[color:var(--muted)]">{summary.text.replace(/\s*\[\d{1,3}\]/g, "")}</p>}
              <div className="mt-8 flex flex-wrap items-center gap-3">
                <CopyLink />
                <DownloadReport />
                <a href="#report" className="btn btn-ghost print-hide">Read the analysis <span aria-hidden>↓</span></a>
              </div>
              <div className="mt-4"><ShareEdition title={title} /></div>
            </div>
            <aside className="border-l hairline pl-5">
              <p className="eyebrow">Research record</p>
              <dl className="mt-4 space-y-4">
                <div><dt className="text-xs text-[color:var(--dim)]">Evidence items</dt><dd className="mt-1 font-display text-3xl">{sources.length}</dd></div>
                <div><dt className="text-xs text-[color:var(--dim)]">Distinct publishers</dt><dd className="mt-1 font-display text-3xl">{publishers.size}</dd></div>
                <div><dt className="text-xs text-[color:var(--dim)]">Research method</dt><dd className="mt-1 text-sm">{brief.mode === "llm" ? "AI-assisted, source-grounded" : "Deterministic synthesis"}</dd></div>
              </dl>
            </aside>
          </div>
          <div className={`mt-12 grid gap-px overflow-hidden rounded-xl border hairline bg-[color:var(--line)] ${grounded == null ? "grid-cols-3" : "grid-cols-2 sm:grid-cols-4"}`}>
            <div className="bg-[color:var(--bg)] p-4 sm:p-5"><p className="text-xs text-[color:var(--dim)]">Source text retrieved</p><p className="mt-2 font-display text-2xl">{directText}</p></div>
            <div className="bg-[color:var(--bg)] p-4 sm:p-5"><p className="text-xs text-[color:var(--dim)]">Excerpt-only sources</p><p className="mt-2 font-display text-2xl">{excerptOnly}</p></div>
            {grounded != null && <div className="bg-[color:var(--bg)] p-4 sm:p-5"><p className="text-xs text-[color:var(--dim)]">Grounded sentences</p><p className="mt-2 font-display text-2xl">{`${Math.round(grounded * 100)}%`}</p></div>}
            <div className="bg-[color:var(--bg)] p-4 sm:p-5"><p className="text-xs text-[color:var(--dim)]">Sections</p><p className="mt-2 font-display text-2xl">{headings.length || "—"}</p></div>
          </div>
          <p className="mt-3 text-xs leading-5 text-[color:var(--dim)]">Evidence counts describe the material attached to this brief. They do not represent independent verification of every claim.</p>
        </Container>
      </div>

      <Container className="max-w-7xl pt-10 lg:pt-14">
        <div className="grid gap-12 lg:grid-cols-[220px_minmax(0,1fr)] xl:grid-cols-[240px_minmax(0,780px)_220px] xl:gap-14">
          <aside className="hidden lg:block print-hide">
            <div className="sticky top-28">
              <p className="eyebrow">In this report</p>
              <nav aria-label="Report contents" className="mt-5 border-l hairline">
                {headings.map((heading, i) => <a key={heading.id} href={`#${heading.id}`} className="block border-l border-transparent py-2 pl-4 text-sm leading-5 text-[color:var(--muted)] transition hover:border-verified hover:text-[color:var(--text)]">{String(i + 1).padStart(2, "0")} <span className="ml-2">{heading.text}</span></a>)}
                <a href="#sources" className="block border-l border-transparent py-2 pl-4 text-sm text-[color:var(--muted)] transition hover:border-verified hover:text-[color:var(--text)]">Evidence register</a>
                <a href="#methodology" className="block border-l border-transparent py-2 pl-4 text-sm text-[color:var(--muted)] transition hover:border-verified hover:text-[color:var(--text)]">Methodology & limits</a>
              </nav>
            </div>
          </aside>

          <main id="report" className="min-w-0">
            <div className="mb-8 flex flex-wrap items-center justify-between gap-3 border-b hairline pb-5">
              <div><p className="eyebrow">The analysis</p><p className="mt-1 text-xs text-[color:var(--dim)]">Citations link directly to the evidence register</p></div>
              <span className="tag">{brief.mode === "llm" ? "AI-assisted synthesis" : "Rules-based synthesis"}</span>
            </div>
            {jumpLinks.length > 2 && (
              <details className="group mb-8 rounded-xl border hairline bg-[color:var(--panel)] lg:hidden print-hide">
                <summary className="flex cursor-pointer list-none items-center justify-between px-4 py-3 text-sm font-medium">
                  Jump to a section <span aria-hidden className="text-[color:var(--dim)] transition group-open:rotate-180">⌄</span>
                </summary>
                <nav aria-label="Jump to a section" className="border-t hairline px-4 py-2">
                  {jumpLinks.map((item) => <a key={item.id} href={`#${item.id}`} className="block py-2.5 text-sm text-[color:var(--muted)] hover:text-[color:var(--text)]">{item.text}</a>)}
                  <a href="#sources" className="block py-2.5 text-sm text-[color:var(--muted)] hover:text-[color:var(--text)]">Evidence register</a>
                  <a href="#methodology" className="block py-2.5 text-sm text-[color:var(--muted)] hover:text-[color:var(--text)]">Methodology and limits</a>
                </nav>
              </details>
            )}
            {brief.visual ? <EditionChart visual={brief.visual} /> : null}
            <article><Answer blocks={blocks.filter((_, index) => index !== registerIndex)} transactionRows={transactionRows} /></article>

            <section id="sources" className="mt-20 scroll-mt-28 border-t hairline pt-10">
              <div className="flex flex-wrap items-end justify-between gap-4">
                <div><p className="eyebrow">Evidence register</p><h2 className="mt-3 font-display text-3xl font-semibold tracking-tight">Sources & supporting material</h2></div>
                <p className="text-sm text-[color:var(--muted)]">{sources.length} numbered items</p>
              </div>
              <p className="mt-4 max-w-2xl text-sm leading-6 text-[color:var(--muted)]">Follow each citation to its original publisher. Source labels describe the material available to the research process; they are not a guarantee that a publisher or individual claim is correct.</p>
              <ol className="mt-9">{sources.map((item) => <SourceCard key={item.n} item={item} />)}</ol>
            </section>

            <section id="methodology" className="mt-16 scroll-mt-28 border-t hairline pt-10">
              <p className="eyebrow">Research integrity</p>
              <h2 className="mt-3 font-display text-3xl font-semibold tracking-tight">Methodology, confidence & limitations</h2>
              <div className="mt-6 space-y-4 text-sm leading-7 text-[color:var(--muted)]">
                <p>{brief.mode === "llm" ? "This analysis was generated with an AI-assisted research workflow using the numbered evidence items shown in this publication. The model was instructed to ground factual statements in those sources; citations indicate provenance, not proof." : "This analysis was assembled using a deterministic workflow from the numbered evidence items shown in this publication."}</p>
                {grounded != null && <p><strong className="text-[color:var(--text)]">{Math.round(grounded * 100)}% grounded sentence coverage.</strong> This is a citation-coverage measure, not a probability that the report is correct.</p>}
                {brief.validation?.needs_review && <p className="border-l-2 border-[color:var(--risk)] pl-4">Review flag: some statements are uncited or only loosely supported. Treat them as research leads and verify against the underlying source before relying on them.</p>}
                {brief.limitations?.length ? <ul className="list-disc space-y-2 pl-5">{brief.limitations.map((note, i) => <li key={i}>{note}</li>)}</ul> : <p>No additional limitations were attached to this shared result. The absence of a note should not be read as proof of complete coverage.</p>}
              </div>
            </section>
          </main>

          <aside className="hidden xl:block print-hide">
            <div className="sticky top-28 space-y-5">
              <div className="rounded-xl border hairline p-4">
                <p className="eyebrow">Evidence quality</p>
                <p className="mt-3 text-sm leading-6 text-[color:var(--muted)]">{directText} source items contain retrieved article text; {excerptOnly} rely on short search excerpts. Read the original source before relying on a material claim.</p>
                {grounded != null && <div className="mt-4"><div className="flex justify-between text-xs"><span className="text-[color:var(--dim)]">Citation coverage</span><span>{Math.round(grounded * 100)}%</span></div><div className="mt-2 h-1.5 overflow-hidden rounded-full bg-[color:var(--line-strong)]"><div className="h-full rounded-full bg-verified" style={{ width: `${Math.max(0, Math.min(100, grounded * 100))}%` }} /></div></div>}
              </div>
              <div className="rounded-xl border hairline p-4">
                <p className="eyebrow">About Deal Intelligence</p>
                <p className="mt-3 text-sm leading-6 text-[color:var(--muted)]">Source-backed intelligence on African companies, investors, transactions and capital markets.</p>
                <Link href="/about" className="mt-4 inline-flex text-sm text-verified hover:underline">About the platform ↗</Link>
              </div>
            </div>
          </aside>
        </div>
      </Container>

      <Container className="max-w-7xl mt-20 print-hide">
        <div className="flex flex-col gap-6 border-t hairline pt-8 sm:flex-row sm:items-center sm:justify-between">
          <div><p className="eyebrow">Continue the research</p><h2 className="mt-2 font-display text-2xl font-semibold">Go beyond this publication.</h2><p className="mt-2 max-w-xl text-sm leading-6 text-[color:var(--muted)]">Investigate companies, compare transactions, monitor investors and explore African markets with source-linked research tools.</p></div>
          <div className="flex flex-wrap gap-3"><Link href="/account?mode=sign-up&next=%2Fresearch" className="btn btn-primary">Create a free account</Link><Link href="/research" className="btn btn-ghost">Explore research</Link></div>
        </div>
      </Container>
    </div>
  );
}
