import type { ReactNode } from "react";
import { PublicPage } from "../PublicPage";
import { Container } from "../primitives";
import {
  EDUCATION_ADJACENT_RECORD,
  EDUCATION_DATABASE_SNAPSHOT,
  EDUCATION_DEAL_RECORD,
} from "../../lib/nigeria-education-deals-data";

export const REPORT_TITLE = "Nigeria's education deal evidence: a one-record snapshot";
export const REPORT_DESCRIPTION =
  "An evidence-limited screen of education-related records in Deal Intelligence's frozen Nigeria financing database, with a proposal for a focused market-intelligence pilot.";

const csvPath = "/reports/nigeria-education-deals-v1.csv";

function Part({ id, title, children }: { id: string; title: string; children: ReactNode }) {
  return (
    <section id={id} aria-labelledby={`${id}-title`} className="scroll-mt-24 border-t hairline py-10">
      <h2 id={`${id}-title`} className="h3 text-[1.375rem]">{title}</h2>
      <div className="mt-4 space-y-4 text-[0.9375rem] leading-relaxed text-[color:var(--muted)]">{children}</div>
    </section>
  );
}

function RecordRow({
  row,
  decision,
}: {
  row: typeof EDUCATION_DEAL_RECORD;
  decision: string;
}) {
  const amount = row.reportedM ? `$${row.reportedM.toLocaleString("en-US")}M` : "Not reported";
  const counted = row.countedM ? `$${row.countedM.toLocaleString("en-US")}M` : "$0 counted";

  return (
    <tr>
      <td className="whitespace-nowrap px-4 py-3 font-mono text-xs">{row.announced}</td>
      <td className="px-4 py-3">
        <p className="font-medium text-[color:var(--text)]">{row.target}</p>
        <p className="mt-1 text-xs">{row.type} · {row.status}</p>
      </td>
      <td className="whitespace-nowrap px-4 py-3 font-mono text-xs">{amount}</td>
      <td className="whitespace-nowrap px-4 py-3 font-mono text-xs">{counted}</td>
      <td className="max-w-72 px-4 py-3 text-xs leading-5">
        {decision}
        <a className="mt-1 block text-verified hover:underline" href={row.article} target="_blank" rel="noopener noreferrer">
          Open source record
        </a>
      </td>
    </tr>
  );
}

function EvidenceRegister() {
  return (
    <div className="overflow-x-auto rounded-xl border hairline">
      <table className="w-full min-w-[880px] border-collapse text-left text-sm">
        <thead>
          <tr className="border-b hairline text-[0.68rem] uppercase tracking-[0.12em] text-[color:var(--dim)]">
            {["Announced", "Record", "Reported USD equivalent", "Database amount counted", "Decision and source"].map((heading) => (
              <th key={heading} className="px-4 py-3 font-medium">{heading}</th>
            ))}
          </tr>
        </thead>
        <tbody>
          <RecordRow
            row={EDUCATION_DEAL_RECORD}
            decision="Included as a reported closed equity financing; the database record lists investors as not named."
          />
          <RecordRow
            row={EDUCATION_ADJACENT_RECORD}
            decision="Excluded: a government student-loan disbursement, not financing to an enterprise."
          />
        </tbody>
      </table>
    </div>
  );
}

export function NigeriaEducationDealsReport({
  variant,
}: {
  variant: "proposal" | "standard";
}) {
  const proposal = variant === "proposal";

  return (
    <PublicPage>
      <Container className="max-w-4xl pb-24 pt-16 sm:pt-24">
        {proposal && (
          <div className="rounded-2xl border hairline bg-[color:var(--panel)] p-6 sm:p-8">
            <p className="eyebrow">Proposed research collaboration with Opes Venit</p>
            <p className="h2 mt-4 !text-[clamp(1.6rem,1.1rem+2vw,2.5rem)]">A clearer view of Nigeria&apos;s education investment pipeline</p>
            <p className="lede mt-4 max-w-2xl">
              A focused pilot to expand Deal Intelligence&apos;s source-linked coverage of education companies,
              financing and expansion signals for investors making long-term decisions in the sector.
            </p>
            <p role="note" className="mt-6 rounded-lg border border-[color:var(--line-strong)] px-4 py-3 text-xs leading-5 text-[color:var(--muted)]">
              <b className="text-[color:var(--text)]">Status: proposal for discussion.</b> Prepared by Deal Intelligence.
              Opes Venit has not reviewed, endorsed or approved this proposal; no partnership exists. The underlying
              findings below come from Deal Intelligence&apos;s frozen Nigeria financing database snapshot.
            </p>
          </div>
        )}

        <p className={proposal ? "eyebrow mt-14" : "eyebrow"}>Deal Intelligence research · Nigeria · Version 1</p>
        <h1 className="h2 mt-5 !text-[clamp(1.9rem,1.2rem+2.6vw,3rem)]">{REPORT_TITLE}</h1>
        <p className="lede mt-4 max-w-3xl">
          What the Deal Intelligence database currently lets us trace about education-related financing in Nigeria —
          and why this small, public-source sample should be treated as a starting point, not a market estimate.
        </p>
        <dl className="mt-6 grid gap-x-8 gap-y-2 text-sm sm:grid-cols-2">
          <div className="flex gap-2"><dt className="text-[color:var(--dim)]">Prepared</dt><dd>21 December 2026</dd></div>
          <div className="flex gap-2"><dt className="text-[color:var(--dim)]">Database snapshot</dt><dd>{EDUCATION_DATABASE_SNAPSHOT.frozenAt}</dd></div>
          <div className="flex gap-2"><dt className="text-[color:var(--dim)]">Coverage window</dt><dd>{EDUCATION_DATABASE_SNAPSHOT.coverageStart}–{EDUCATION_DATABASE_SNAPSHOT.coverageEnd}</dd></div>
          {proposal && <div className="flex gap-2"><dt className="text-[color:var(--dim)]">Status</dt><dd>Discussion proposal; not endorsed</dd></div>}
        </dl>

        <p className="mt-6 flex flex-wrap items-center gap-x-5 gap-y-2 text-sm print:hidden">
          <a className="btn" href={csvPath} download>Download the database evidence register (CSV)</a>
        </p>
        <p className="mt-2 text-xs text-[color:var(--dim)]">
          The register is a fixed extract from the Deal Intelligence Nigeria evidence snapshot. Amounts are reported database values, not independently audited disbursements.
        </p>

        <Part id="question" title="The question: how much education investment is visible in the deal record?">
          <p>
            A screen of the frozen Nigeria financing snapshot identified one company-financing record whose source
            describes an education use case, plus one education-related public disbursement that the database
            correctly excludes from company-financing totals. The included record is a reported $1.5 million equity
            round for education-technology company Codar.
          </p>
          <p>
            This is not a census of education activity. It shows what was visible, classified and source-linked in
            one dated database snapshot. An empty result for a school operator or service provider would not prove
            that no financing, expansion or investment activity occurred.
          </p>
        </Part>

        <Part id="findings" title="Two records; only one is a company financing">
          <EvidenceRegister />
          <ul className="list-disc space-y-2 pl-5">
            <li><b className="text-[color:var(--text)]">The included signal is narrow.</b> The Codar row records a reported equity financing and an AI-education expansion purpose. It does not disclose named investors in the frozen report extract.</li>
            <li><b className="text-[color:var(--text)]">Not every education-related amount is a deal.</b> The NELFUND record concerns student-loan money disbursed to UNILAG for eligible students. It is retained as contextual evidence but excluded from enterprise-financing totals.</li>
            <li><b className="text-[color:var(--text)]">No market-size inference is justified.</b> One included record cannot describe total education investment, private-school financing, school capacity or learner outcomes.</li>
          </ul>
        </Part>

        {proposal ? (
          <Part id="proposal" title="A proposed Opes Venit–Deal Intelligence pilot">
            <p>
              A family office active in education needs more than an isolated funding headline: it needs a consistent
              view of relevant companies, disclosed capital, expansion signals and the limits of each claim. The
              current database extract makes a useful pilot question visible: can Deal Intelligence build a stronger,
              repeatable education-sector evidence layer?
            </p>
            <ol className="list-decimal space-y-2 pl-5">
              <li><b className="text-[color:var(--text)]">Define the coverage.</b> Agree which segments matter: school operators, learning technology, education services, and school infrastructure.</li>
              <li><b className="text-[color:var(--text)]">Build a source-linked register.</b> Track reported transactions and material expansion signals with dates, amounts, parties, source links, status and explicit inclusion/exclusion reasons.</li>
              <li><b className="text-[color:var(--text)]">Add investor-useful views.</b> Summarise activity by segment, instrument and stage, while separating company financing from student loans, grants, public budgets and unverified announcements.</li>
              <li><b className="text-[color:var(--text)]">Review a pilot edition together.</b> Opes Venit can help prioritise questions and check whether the resulting view is useful; no confidential portfolio data is needed for an initial public-source pilot.</li>
            </ol>
            <p>
              <b className="text-[color:var(--text)]">Suggested first step:</b> a short scoping discussion to choose one
              education segment, the decision the research should inform, and a time-bounded public-source pilot.
              The output would be a dated standard report and downloadable evidence register, plus an Opes-specific
              proposal copy if useful. No funding commitment, endorsement or partnership is assumed.
            </p>
          </Part>
        ) : (
          <Part id="next-step" title="A practical next step">
            <p>
              A more decision-useful education-investment view would require a repeatable segment definition,
              systematic source discovery, full source links for each record, and clear separation between company
              financing and public or student-level funding. This snapshot is a baseline for that work, not its
              completed output.
            </p>
          </Part>
        )}

        <Part id="method" title="Method and limitations">
          <ul className="list-disc space-y-2 pl-5">
            <li>The analysis uses the fixed Nigeria financing snapshot dated {EDUCATION_DATABASE_SNAPSHOT.frozenAt}, covering announcements from {EDUCATION_DATABASE_SNAPSHOT.coverageStart} through {EDUCATION_DATABASE_SNAPSHOT.coverageEnd}.</li>
            <li>Records were selected for this report because their stored target/source identifies an education use case: Codar&apos;s AI-education financing and NELFUND&apos;s student-loan disbursement to UNILAG.</li>
            <li>The Codar record is included as reported closed company equity. The database shows an amount of $1.5 million, investors as not named, and two publishers; this report links the primary source retained in the snapshot and does not treat the publisher count as independent verification.</li>
            <li>The NELFUND entry remains excluded from the company-financing total, consistent with the database decision that a student-loan disbursement is not enterprise financing.</li>
            <li>This is a small, manually scoped extract, not a comprehensive education-sector query or an estimate of all public, private, philanthropic or household education spending.</li>
          </ul>
        </Part>

        <Part id="sources" title="Database records and source links">
          <ol className="list-decimal space-y-3 pl-5">
            {[EDUCATION_DEAL_RECORD, EDUCATION_ADJACENT_RECORD].map((row) => (
              <li key={row.id}>
                <a className="text-verified hover:underline" href={row.article} target="_blank" rel="noopener noreferrer">
                  {row.target} · {row.announced}
                </a>
                <span> · Deal Intelligence record {row.id}; {row.note || row.status}.</span>
              </li>
            ))}
          </ol>
          <p className="text-xs text-[color:var(--dim)]">
            Snapshot source file: <code>{EDUCATION_DATABASE_SNAPSHOT.sourceFile}</code>. The CSV preserves the database IDs and source URLs for reuse.
          </p>
        </Part>

        <section className="border-t hairline pt-8">
          <p className="text-xs leading-5 text-[color:var(--dim)]">
            Citation: Deal Intelligence (2026). {REPORT_TITLE}, Version 1, prepared 21 December 2026.
            {proposal && " Proposal status: for discussion only; not reviewed or endorsed by Opes Venit."}
          </p>
        </section>
      </Container>
    </PublicPage>
  );
}
