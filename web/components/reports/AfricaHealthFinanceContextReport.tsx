import type { ReactNode } from "react";
import { PublicPage } from "../PublicPage";
import { Container } from "../primitives";
import { CONTACT_EMAIL } from "../../lib/site";

export const REPORT_TITLE = "Public finance, trade and private capital context for health financing in Africa";
export const REPORT_DESCRIPTION =
  "Nigeria in depth and 54 African countries compared on external debt, debt service, trade concentration and structural risk, plus 32 screened private health funding rounds and the 15 records left out, every figure with its source and period.";

export type ReportBlock =
  | { t: "cover"; title: string; sub: string; byline: string; scope: string }
  | { t: "h"; l: 1 | 2; x: string }
  | { t: "p"; x: string; note: boolean }
  | { t: "ul"; items: string[] }
  | { t: "table"; rows: string[][]; right: number[]; header: boolean }
  | { t: "pb" };

const FILE_BASE = "/reports/africa-health-finance-";
const FILES: { href: string; label: string }[] = [
  { href: `${FILE_BASE}nigeria-v2.csv`, label: "Nigeria time series (CSV)" },
  { href: `${FILE_BASE}countries-v2.csv`, label: "54 country comparison (CSV)" },
  { href: `${FILE_BASE}latest-2026-v2.csv`, label: "Latest 2026 readings by country (CSV)" },
  { href: `${FILE_BASE}debt-service-v2.csv`, label: "External debt service by country and year (CSV)" },
  { href: `${FILE_BASE}funding-rounds-v2.csv`, label: "Screened funding rounds (CSV)" },
  { href: `${FILE_BASE}excluded-v2.csv`, label: "Records left out, with reasons (CSV)" },
];

/** The generated text carries only <b> emphasis. Render it as elements, never as raw HTML. */
function Rich({ text }: { text: string }) {
  const parts = text.split(/(<b>.*?<\/b>)/g).filter(Boolean);
  return (
    <>
      {parts.map((part, i) =>
        part.startsWith("<b>") ? (
          <strong key={i} className="font-semibold text-[color:var(--text)]">{part.slice(3, -4)}</strong>
        ) : (
          <span key={i}>{part}</span>
        ),
      )}
    </>
  );
}

function slug(text: string) {
  return text.toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, "");
}

function Table({ rows, right, header }: { rows: string[][]; right: number[]; header: boolean }) {
  const head: string[] | null = header ? (rows[0] ?? null) : null;
  const body = header ? rows.slice(1) : rows;
  const cols = rows[0]?.length ?? 0;
  const wide = cols >= 6;
  return (
    <div className="overflow-x-auto rounded-xl border hairline">
      <table className={`w-full border-collapse text-left text-[0.8125rem] tabular-nums ${wide ? "min-w-[760px]" : cols >= 4 ? "min-w-[520px]" : ""}`}>
        {head && (
          <thead>
            <tr className="border-b hairline text-[0.68rem] uppercase tracking-[0.1em] text-[color:var(--dim)]">
              {head.map((cell, j) => (
                <th key={j} scope="col" className={`px-3 py-2.5 font-medium ${right.includes(j) ? "text-right" : ""}`}>{cell}</th>
              ))}
            </tr>
          </thead>
        )}
        <tbody>
          {body.map((row, i) => (
            <tr key={i} className="border-b hairline align-top last:border-b-0">
              {row.map((cell, j) => (
                <td key={j} className={`px-3 py-2 leading-5 ${right.includes(j) ? "text-right" : ""} ${j === 0 ? "text-[color:var(--text)]" : ""}`}>
                  <Rich text={cell} />
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function renderBlocks(blocks: ReportBlock[]): ReactNode[] {
  const out: ReactNode[] = [];
  blocks.forEach((b, i) => {
    if (b.t === "cover" || b.t === "pb") return;
    if (b.t === "h") {
      if (b.l === 1) {
        out.push(
          <h2 key={i} id={slug(b.x)} className="h3 mt-14 scroll-mt-24 border-t hairline pt-10 text-[1.375rem]">{b.x}</h2>,
        );
      } else {
        out.push(<h3 key={i} id={slug(b.x)} className="mt-8 scroll-mt-24 text-lg font-medium text-[color:var(--text)]">{b.x}</h3>);
      }
      return;
    }
    if (b.t === "p") {
      out.push(
        <p key={i} className={b.note ? "mt-3 text-xs leading-5 text-[color:var(--dim)]" : "mt-4 max-w-3xl text-[0.9375rem] leading-relaxed text-[color:var(--muted)]"}>
          <Rich text={b.x} />
        </p>,
      );
      return;
    }
    if (b.t === "ul") {
      out.push(
        <ul key={i} className="mt-4 max-w-3xl list-disc space-y-2 pl-5 text-[0.9375rem] leading-relaxed text-[color:var(--muted)] marker:text-[color:var(--dim)]">
          {b.items.map((it, j) => (
            <li key={j}><Rich text={it} /></li>
          ))}
        </ul>,
      );
      return;
    }
    out.push(<div key={i} className="mt-4"><Table rows={b.rows} right={b.right} header={b.header} /></div>);
  });
  return out;
}

/**
 * The same research is published twice: a standard report, and a version written for a named counterparty.
 * Both are generated from one script, so the figures cannot drift apart. The blocks arrive as props so each
 * page ships only its own text.
 */
export function AfricaHealthFinanceContextReport({
  variant,
  blocks,
  pdf,
}: {
  variant: "proposal" | "standard";
  blocks: ReportBlock[];
  pdf: string;
}) {
  const proposal = variant === "proposal";
  const cover = blocks.find((b): b is Extract<ReportBlock, { t: "cover" }> => b.t === "cover");
  const body = blocks.filter((b) => b.t !== "cover");
  return (
    <PublicPage>
      <Container className="max-w-4xl pb-24 pt-16 sm:pt-24">
        {proposal && (
          <div className="rounded-2xl border hairline bg-[color:var(--panel)] p-6 sm:p-8">
            <p className="eyebrow">Evidence report prepared for BroadImpact</p>
            <p className="h2 mt-4 !text-[clamp(1.6rem,1.1rem+2vw,2.5rem)]">Context evidence for health and social protection assignments</p>
            <p role="note" className="mt-6 rounded-lg border border-[color:var(--line-strong)] px-4 py-3 text-xs leading-5 text-[color:var(--muted)]">
              <b className="text-[color:var(--text)]">Status: draft for discussion.</b> Prepared by Deal Intelligence. BroadImpact has not reviewed, endorsed or approved this report, and no partnership or agreement exists.
            </p>
          </div>
        )}

        <p className={proposal ? "eyebrow mt-14" : "eyebrow"}>{proposal ? "Deal Intelligence research brief" : "Deal Intelligence research report"}</p>
        <h1 className="h2 mt-5 !text-[clamp(1.9rem,1.2rem+2.6vw,3rem)]">{REPORT_TITLE}</h1>
        {cover && <p className="lede mt-4 max-w-2xl">{cover.sub}</p>}
        <dl className="mt-6 grid gap-x-8 gap-y-2 text-sm sm:grid-cols-2">
          <div className="flex gap-2"><dt className="text-[color:var(--dim)]">Author</dt><dd>Deal Intelligence research</dd></div>
          <div className="flex gap-2"><dt className="text-[color:var(--dim)]">Published</dt><dd>23 December 2026, version 2</dd></div>
          <div className="flex gap-2"><dt className="text-[color:var(--dim)]">Coverage</dt><dd>{proposal ? "Nigeria in depth and 32 African assignment countries" : "Nigeria in depth and 54 African countries"}</dd></div>
          <div className="flex gap-2"><dt className="text-[color:var(--dim)]">Access</dt><dd>Free to read, no account needed</dd></div>
        </dl>
        {cover && <p className="mt-6 max-w-3xl text-sm leading-6 text-[color:var(--muted)]">{cover.scope}</p>}

        <p className="mt-6 flex flex-wrap items-center gap-x-5 gap-y-2 text-sm print:hidden">
          <a className="btn" href={pdf} download>Download PDF, version 2</a>
        </p>
        <ul className="mt-3 flex flex-wrap gap-x-5 gap-y-1 text-sm print:hidden">
          {FILES.map((f) => (
            <li key={f.href}><a className="text-verified hover:underline" href={f.href} download>{f.label}</a></li>
          ))}
        </ul>

        <div>{renderBlocks(body)}</div>

        {proposal && (
          <div className="mt-10 flex flex-wrap items-center gap-4 print:hidden">
            <a href="/contact?topic=data#form" className="btn btn-primary">Discuss a pilot</a>
            <a href={`mailto:${CONTACT_EMAIL}?subject=${encodeURIComponent("Evidence packs for health and social protection work")}`} className="text-sm text-verified hover:underline">{CONTACT_EMAIL}</a>
          </div>
        )}

        <p className="mt-12 border-t hairline pt-6 text-xs leading-5 text-[color:var(--dim)]">
          Deal Intelligence research, version 2, 23 December 2026. This report describes published public finance and trade data and reviewed private funding records. It is not investment advice, a credit rating or a statement about health outcomes.
        </p>
      </Container>
    </PublicPage>
  );
}
