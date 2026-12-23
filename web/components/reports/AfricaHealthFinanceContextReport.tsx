import { renderBlocks, type ReportBlock } from "./ReportBlocks";
import { PublicPage } from "../PublicPage";
import { Container } from "../primitives";
import { CONTACT_EMAIL } from "../../lib/site";

export const REPORT_TITLE = "Public finance, trade and private capital context for health financing in Africa";
export const REPORT_DESCRIPTION =
  "Nigeria in depth and 54 African countries compared on external debt, debt service, trade concentration and structural risk, plus 32 screened private health funding rounds and the 15 records left out, every figure with its source and period.";

export type { ReportBlock } from "./ReportBlocks";

const FILE_BASE = "/reports/africa-health-finance-";
const FILES: { href: string; label: string }[] = [
  { href: `${FILE_BASE}nigeria-v2.csv`, label: "Nigeria time series (CSV)" },
  { href: `${FILE_BASE}countries-v2.csv`, label: "54 country comparison (CSV)" },
  { href: `${FILE_BASE}latest-2026-v2.csv`, label: "Latest 2026 readings by country (CSV)" },
  { href: `${FILE_BASE}debt-service-v2.csv`, label: "External debt service by country and year (CSV)" },
  { href: `${FILE_BASE}funding-rounds-v2.csv`, label: "Screened funding rounds (CSV)" },
  { href: `${FILE_BASE}excluded-v2.csv`, label: "Records left out, with reasons (CSV)" },
];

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
