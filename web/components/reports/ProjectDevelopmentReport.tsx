import { renderBlocks, type ReportBlock } from "./ReportBlocks";
import { PublicPage } from "../PublicPage";
import { Container } from "../primitives";

export const REPORT_TITLE =
  "Where infrastructure projects get financed, and where they wait: project preparation and development evidence for Africa";
export const REPORT_DESCRIPTION =
  "A hand screened register of 51 disclosed infrastructure financings over the twelve months to 17 December 2026 and 24 open investment calls from 18 October to 17 December 2026, with financier, timing and evidence grades, set against official and multilateral sources on project preparation and the PPP frameworks of six countries. Sources that could not be read in full are listed.";

export type { ReportBlock } from "./ReportBlocks";

const FILE_BASE = "/reports/africa-infrastructure-project-development-";
const FILES: { href: string; label: string }[] = [
  { href: `${FILE_BASE}financed-v2.csv`, label: "Financing register (CSV)" },
  { href: `${FILE_BASE}calls-v2.csv`, label: "Open calls for investors (CSV)" },
  { href: `${FILE_BASE}excluded-v2.csv`, label: "Records left out, with reasons (CSV)" },
  { href: `${FILE_BASE}evidence-v2.csv`, label: "External figures and sources (CSV)" },
];

/** A standard report only: it names no counterparty. The blocks come from one generator so the PDF and page cannot drift. */
export function ProjectDevelopmentReport({ blocks, pdf }: { blocks: ReportBlock[]; pdf: string }) {
  const cover = blocks.find((b): b is Extract<ReportBlock, { t: "cover" }> => b.t === "cover");
  const body = blocks.filter((b) => b.t !== "cover");
  return (
    <PublicPage>
      <Container className="max-w-4xl pb-24 pt-16 sm:pt-24">
        <p className="eyebrow">Deal Intelligence research report</p>
        <h1 className="h2 mt-5 !text-[clamp(1.9rem,1.2rem+2.6vw,3rem)]">{REPORT_TITLE}</h1>
        {cover && <p className="lede mt-4 max-w-2xl">{cover.sub}</p>}
        <dl className="mt-6 grid gap-x-8 gap-y-2 text-sm sm:grid-cols-2">
          <div className="flex gap-2"><dt className="text-[color:var(--dim)]">Author</dt><dd>Deal Intelligence research</dd></div>
          <div className="flex gap-2"><dt className="text-[color:var(--dim)]">Published</dt><dd>24 December 2026, version 2, corrected 24 December 2026</dd></div>
          <div className="flex gap-2"><dt className="text-[color:var(--dim)]">Coverage</dt><dd>Africa, twelve months to 17 December 2026, and six PPP frameworks</dd></div>
          <div className="flex gap-2"><dt className="text-[color:var(--dim)]">Access</dt><dd>Free to read, no account needed</dd></div>
        </dl>
        {cover && <p className="mt-6 max-w-3xl text-sm leading-6 text-[color:var(--muted)]">{cover.scope}</p>}

        <p className="mt-6 flex flex-wrap items-center gap-x-5 gap-y-2 text-sm print:hidden">
          <a className="btn" href={pdf} download>Download PDF, version 2 (corrected)</a>
        </p>
        <ul className="mt-3 flex flex-wrap gap-x-5 gap-y-1 text-sm print:hidden">
          {FILES.map((f) => (
            <li key={f.href}><a className="text-verified hover:underline" href={f.href} download>{f.label}</a></li>
          ))}
        </ul>

        <div>{renderBlocks(body)}</div>

        <p className="mt-12 border-t hairline pt-6 text-xs leading-5 text-[color:var(--dim)]">
          Deal Intelligence research, version 2, corrected 24 December 2026. This report describes disclosed financing announcements and published official material as read on that date. It is not investment advice, a ranking of countries or an assessment of any named project. Sources that could not be read in full are listed in section 20.
        </p>
      </Container>
    </PublicPage>
  );
}
