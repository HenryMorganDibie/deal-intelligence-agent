import type { ReactNode } from "react";
import { PublicPage } from "../PublicPage";
import { Container } from "../primitives";
import {
  AMOUNT_WITH_LENDER_PAGE_USD_M,
  COMPARISON_ROWS,
  COMPARISON_TOTAL_USD_M,
  DEPTH_COUNTS,
  DEPTH_LABELS,
  EXCLUDED_CANDIDATES,
  FACILITY_COUNT,
  GUARANTEE_USD_M,
  INCLUSION_CAPITAL_ROWS,
  INCLUSION_CAPITAL_TOTAL_USD_M,
  NIGERIA_ROWS,
  NIGERIA_TOTAL_USD_M,
  type InclusionCapitalRow,
  type TraceDepth,
} from "../../lib/financial-inclusion-capital-data";
import { CONTACT_EMAIL } from "../../lib/site";

export const REPORT_TITLE = "The last-mile proof gap: Following disclosed SME-credit facilities";
export const REPORT_DESCRIPTION =
  "A trace-depth review of ten disclosed SME and business financing commitments, seven in Nigeria, comparing what the press, the lenders and the borrowers publish and where the public evidence stops short of drawdown and borrower reach.";

const CFI_FUNDING_URL =
  "https://www.centerforfinancialinclusion.org/article/financial-inclusion-in-2026-progress-funding-shifts-and-the-next-phase-of-the-sector/";
const ACCION_IMPACT_URL = "https://www.accion.org/our-impact/";
const CONTACT_HREF = "/contact?topic=data#form";
const csvPath = "/reports/financial-inclusion-capital-trace-v2.csv";

function Part({ id, title, children }: { id: string; title: string; children: ReactNode }) {
  return (
    <section id={id} aria-labelledby={`${id}-title`} className="scroll-mt-24 border-t hairline py-10">
      <h2 id={`${id}-title`} className="h3 text-[1.375rem]">{title}</h2>
      <div className="mt-4 space-y-4 text-[0.9375rem] leading-relaxed text-[color:var(--muted)]">{children}</div>
    </section>
  );
}

function Stat({ value, label }: { value: string; label: string }) {
  return (
    <div className="rounded-xl border hairline bg-[color:var(--panel)] p-4">
      <p className="font-mono text-2xl font-semibold text-[color:var(--text)]">{value}</p>
      <p className="mt-1 text-xs leading-5 text-[color:var(--muted)]">{label}</p>
    </div>
  );
}

function DepthChip({ depth }: { depth: TraceDepth }) {
  return (
    <span
      className="inline-flex h-6 min-w-6 items-center justify-center rounded-full border border-[color:var(--line-strong)] px-2 font-mono text-xs font-semibold text-[color:var(--text)]"
      title={DEPTH_LABELS[depth]}
    >
      {depth}
    </span>
  );
}

function dateLabel(iso: string) {
  const [y, m, d] = iso.split("-").map(Number);
  return new Date(Date.UTC(y, m - 1, d)).toLocaleDateString("en-GB", { day: "numeric", month: "short", year: "numeric", timeZone: "UTC" });
}

function usd(row: InclusionCapitalRow) {
  return `$${Number.isInteger(row.usdM) ? row.usdM : row.usdM.toFixed(1)}M`;
}

function RegisterRows({ rows }: { rows: InclusionCapitalRow[] }) {
  return (
    <>
      {rows.map((row) => (
        <tr key={row.id} className="border-b hairline align-top">
          <td className="whitespace-nowrap px-4 py-3 font-mono text-xs">{dateLabel(row.reported)}</td>
          <td className="px-4 py-3">
            <p className="font-medium text-[color:var(--text)]">{row.borrower}</p>
            <p className="text-xs leading-5">{row.capitalProvider}</p>
            <p className="mt-1 font-mono text-xs text-[color:var(--text)]">{usd(row)}</p>
            {row.amountNote && <p className="mt-1 max-w-56 text-[0.7rem] leading-4 text-[color:var(--dim)]">{row.amountNote}</p>}
          </td>
          <td className="max-w-72 px-4 py-3 text-xs leading-5">
            {row.useOfProceeds}
            <span className="mt-2 block text-[color:var(--text)]">Status: <span className="text-[color:var(--muted)]">{row.status}</span></span>
          </td>
          <td className="px-4 py-3"><DepthChip depth={row.depth} /></td>
          <td className="max-w-72 px-4 py-3 text-xs leading-5">
            {row.trailStops}
            <span className="mt-2 block space-y-0.5">
              {row.lender && (
                <a className="block text-verified hover:underline" href={row.lender.url} target="_blank" rel="noopener noreferrer">{row.lender.label}</a>
              )}
              {(!row.lender || row.lender.url !== row.press.url) && (
                <a className="block text-verified hover:underline" href={row.press.url} target="_blank" rel="noopener noreferrer">{row.press.label}</a>
              )}
            </span>
          </td>
        </tr>
      ))}
    </>
  );
}

function Register() {
  return (
    <div className="overflow-x-auto rounded-xl border hairline">
      <table className="w-full min-w-[980px] border-collapse text-left text-sm">
        <thead>
          <tr className="border-b hairline text-left text-[0.68rem] uppercase tracking-[0.12em] text-[color:var(--dim)]">
            {["First reported", "Borrower, provider and amount", "Use described and status", "Depth", "Where the trail stops, and sources"].map((item) => (
              <th key={item} className="px-4 py-3 font-medium">{item}</th>
            ))}
          </tr>
        </thead>
        <tbody>
          <tr className="border-b hairline bg-[color:var(--panel)]">
            <th colSpan={5} scope="colgroup" className="px-4 py-2 text-xs font-medium text-[color:var(--text)]">
              Nigeria: {NIGERIA_ROWS.length} commitments, about ${NIGERIA_TOTAL_USD_M}M
            </th>
          </tr>
          <RegisterRows rows={NIGERIA_ROWS} />
          <tr className="border-b hairline bg-[color:var(--panel)]">
            <th colSpan={5} scope="colgroup" className="px-4 py-2 text-xs font-medium text-[color:var(--text)]">
              Comparison cases elsewhere in Africa: {COMPARISON_ROWS.length} commitments, about ${COMPARISON_TOTAL_USD_M}M
            </th>
          </tr>
          <RegisterRows rows={COMPARISON_ROWS} />
        </tbody>
      </table>
    </div>
  );
}

/**
 * The proposal adds a CFI-specific collaboration concept; the underlying evidence
 * and findings are identical in the standard report.
 */
export function FinancialInclusionCapitalTraceReport({
  variant,
  pdf,
}: {
  variant: "proposal" | "standard";
  pdf: string;
}) {
  const proposal = variant === "proposal";
  return (
    <PublicPage>
      <Container className="max-w-4xl pb-24 pt-16 sm:pt-24">
        {proposal && (
          <div className="rounded-2xl border hairline bg-[color:var(--panel)] p-6 sm:p-8">
            <p className="eyebrow">Proposed research collaboration with the Center for Financial Inclusion at Accion</p>
            <p className="h2 mt-4 !text-[clamp(1.6rem,1.1rem+2vw,2.5rem)]">From capital commitments to credit at the last mile</p>
            <p className="lede mt-4 max-w-2xl">
              A proposed evidence partnership linking public financing announcements to verified deployment and, where partners choose to share it, aggregated client reach.
            </p>
            <p role="note" className="mt-6 rounded-lg border border-[color:var(--line-strong)] px-4 py-3 text-xs leading-5 text-[color:var(--muted)]">
              <b className="text-[color:var(--text)]">Status: proposal for discussion.</b> Prepared by Deal Intelligence for CFI. CFI and Accion have not reviewed, endorsed or approved this proposal; no partnership or agreement exists.
            </p>
          </div>
        )}

        <p className={proposal ? "eyebrow mt-14" : "eyebrow"}>{proposal ? "Deal Intelligence research brief" : "Deal Intelligence research report"}</p>
        <h1 className="h2 mt-5 !text-[clamp(1.9rem,1.2rem+2.6vw,3rem)]">{REPORT_TITLE}</h1>
        <dl className="mt-6 grid gap-x-8 gap-y-2 text-sm sm:grid-cols-2">
          <div className="flex gap-2"><dt className="text-[color:var(--dim)]">Author</dt><dd>Deal Intelligence research</dd></div>
          <div className="flex gap-2"><dt className="text-[color:var(--dim)]">Published</dt><dd>19 December 2026, revised 23 December 2026, version 2</dd></div>
          <div className="flex gap-2"><dt className="text-[color:var(--dim)]">Coverage</dt><dd>Ten commitments reported between 8 April and 17 November 2026: seven in Nigeria, three elsewhere in Africa</dd></div>
          <div className="flex gap-2"><dt className="text-[color:var(--dim)]">Access</dt><dd>Free to read, no account needed</dd></div>
          {proposal && <div className="flex gap-2"><dt className="text-[color:var(--dim)]">Status</dt><dd>Proposal for discussion, not endorsed by a third party</dd></div>}
        </dl>

        <p className="mt-6 flex flex-wrap items-center gap-x-5 gap-y-2 text-sm print:hidden">
          <a className="btn" href={pdf} download>Download PDF, version 2</a>
          <a className="text-verified hover:underline" href={csvPath} download>Download the ten-record register as CSV</a>
          <a className="text-verified hover:underline" href="/reports/financial-inclusion-capital-trace-register-v2.pdf" download>Download the one-page register (PDF)</a>
        </p>
        <p className="mt-2 text-xs text-[color:var(--dim)]">The PDF and CSV are fixed at version 2, revised 23 December 2026. Reported amounts are commitments. They are not evidence of disbursement or of lending to end clients.</p>

        <p className="lede mt-8 max-w-3xl">
          We traced {FACILITY_COUNT} disclosed SME and business financing commitments, worth about ${INCLUSION_CAPITAL_TOTAL_USD_M} million, from the press report to the lender, and where it exists, to the borrower. None of them reports how much has been drawn, how much has been lent on, or to whom. Two reach a lender project page that states amounts, status and intended results. One has no lender or borrower statement we could read.
        </p>
        <p className="mt-4 max-w-3xl text-sm leading-6 text-[color:var(--muted)]">
          This is a traceability finding, not an impact claim. The trail ends at the same place almost everywhere: terms and intentions are public, results are not. The one end-borrower figure in the sample describes an earlier facility and comes from the parties themselves.
        </p>
        <div className="mt-8 grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
          <Stat value={`$${INCLUSION_CAPITAL_TOTAL_USD_M}M`} label={`Reported across ${FACILITY_COUNT} commitments, $${NIGERIA_TOTAL_USD_M}M of it in seven Nigerian ones`} />
          <Stat value={`0 / ${FACILITY_COUNT}`} label="Commitments that publish drawdown, onward lending or borrower counts for the facility itself" />
          <Stat value={`${DEPTH_COUNTS[2]} / ${FACILITY_COUNT}`} label={`Reach a lender project page with status and intended results ($${Math.round(AMOUNT_WITH_LENDER_PAGE_USD_M)}M)`} />
          <Stat value="2" label="Lender records that put the signing months before the press reports it" />
        </div>

        <Part id="question" title="The question: how far can public evidence follow a facility?">
          <p>
            Sector-level analysis has described a funding reconfiguration and the risk that support for last-mile work becomes harder to sustain. This report does not repeat that macro analysis. It tests a narrower, practical question: for a disclosed facility, how far down the chain from lender to borrower to end client can an outsider follow it using only public documents?
          </p>
          <p>
            We read each facility at four layers: what the press reported, what the lender itself publishes, what the borrowing institution publishes, and whether any figure reaches the end client. A stated purpose is not proof of disbursement, eligibility, affordability or client outcomes, so each layer is recorded separately.
          </p>
          <p>
            A published <a className="text-verified hover:underline" href={CFI_FUNDING_URL} target="_blank" rel="noopener noreferrer">2026 sector outlook</a> provides context for this funding shift. The transaction-level view here is designed to complement, not reproduce, that kind of macro analysis.
          </p>
        </Part>

        <Part id="scale" title="The trace-depth scale">
          <p>Each commitment receives one depth, based only on documents we were able to read.</p>
          <ol className="space-y-2">
            {([0, 1, 2, 3, 4] as TraceDepth[]).map((d) => (
              <li key={d} className="flex items-start gap-3">
                <DepthChip depth={d} />
                <span><b className="text-[color:var(--text)]">{DEPTH_LABELS[d]}.</b> {DEPTH_COUNTS[d]} of {FACILITY_COUNT} commitments.</span>
              </li>
            ))}
          </ol>
          <p>Depths 3 and 4 are empty because no commitment in the sample publishes a figure of that kind for the facility itself.</p>
        </Part>

        <Part id="sample" title="The evidence register">
          <Register />
          <p className="text-xs leading-5 text-[color:var(--dim)]">
            Amounts are as reported. Two euro amounts are converted to US dollars at the rate used in the Deal Intelligence database. ${GUARANTEE_USD_M} million of the Sterling Bank package is a guarantee, not funding. IFC&apos;s Bank of Industry package is up to $100 million; only its $50 million senior loan is counted here. The Standard Bank amount is an investment in a bank-issued security.
          </p>
        </Part>

        <Part id="findings" title="What the evidence shows">
          <ul className="list-disc space-y-3 pl-5">
            <li><b className="text-[color:var(--text)]">The trail ends before deployment, every time.</b> Seven commitments stop at a lender or borrower statement of terms, two at a lender project page, and one at the press report. For none could we find an amount drawn, an amount lent on, or a count of end borrowers for that facility.</li>
            <li><b className="text-[color:var(--text)]">Lender pages state intentions, not results.</b> IFC earmarks at least 25 percent of its Bank of Industry loan for women-owned or women-led MSMEs and expects to mobilise up to $383 million of private capital. The EIB sets at least 50 percent of its Wema Bank line for women-focused businesses and at least 50 percent for youth. The AfDB expects its Sterling Bank package to support at least 200 businesses and up to 6,000 jobs. Each is a target. None is an outcome.</li>
            <li><b className="text-[color:var(--text)]">Press dates and lender dates differ.</b> IFC&apos;s disclosure portal records the Bank of Industry loan as signed on 14 September 2026, while the press reported a signing at a November summit and quoted the bank as still completing the definitive documentation. The EIB project page records Wema Bank&apos;s loan as signed on 16 October 2025, eight months before the EIB&apos;s own press release of 22 June 2026. A register built from press dates alone can misstate when a facility was agreed.</li>
            <li><b className="text-[color:var(--text)]">The only end-borrower figure belongs to an earlier facility.</b> Standard Bank and the AfDB both state that a 2024 predecessor facility was fully used by December 2025, supporting 5,425 SMEs against a target of 4,000. It shows that borrower-level reporting is possible when the parties choose to publish it. It is the parties&apos; own claim and we did not verify it independently, and it says nothing about the 2026 issue.</li>
            <li><b className="text-[color:var(--text)]">Borrower-side reporting exists, in aggregate.</b> The Development Bank of Nigeria reports about N1.4 trillion disbursed through 84 participating financial institutions as of December 2025. The Bank of Industry&apos;s chief executive has said the bank disbursed N644.9 billion in 2025, N120.9 billion of it to women-owned businesses. Neither figure is broken down by funder or facility, and both describe a period before these commitments, so neither can confirm where a given line went.</li>
          </ul>
        </Part>

        <Part id="method" title="Scope, method and limits">
          <p>
            Candidates came from Deal Intelligence&apos;s database of disclosed financing: debt-type records reported between 18 December 2025 and 17 December 2026 whose headlines describe SME, MSME, export-SME or business lending by a development-finance institution or similar lender to a bank or on-lender. We then read each press report in full and looked for the lender&apos;s own release or project page and the borrower&apos;s own disclosures. Pages that could not be read in full in this review are marked as such, and where that applies the depth reflects only what we could read.
          </p>
          <p>
            Version 1 of this report covered four Nigerian facilities. A fuller pass found three more Nigerian facilities that meet the same test and were not in that sample: the AfDB&apos;s facility for the Bank of Industry, IFC&apos;s loan to the Bank of Industry and the EIB&apos;s line to Wema Bank. They are included here, together with three comparison cases outside Nigeria chosen to show what fuller disclosure looks like.
          </p>
          <p>Candidates considered and left out:</p>
          <ul className="list-disc space-y-1 pl-5">
            {EXCLUDED_CANDIDATES.map((item) => (
              <li key={item.name}><b className="text-[color:var(--text)]">{item.name}.</b> {item.reason}</li>
            ))}
          </ul>
          <p>
            This is a small sample drawn from one database. It is illustrative, not representative of Nigeria&apos;s SME finance market or of Africa&apos;s inclusive-finance flows, and it is not a census of facilities. The depth scale is ours. Press articles can repeat a single announcement, and no lender, borrower or other institution named here has reviewed these findings. A finding of no published drawdown means none was found in the documents we could read. It does not show that none exists in a filing we did not see.
          </p>
        </Part>

        <Part id="proposal" title={proposal ? "A pilot we would propose to CFI" : "A practical next step"}>
          {proposal ? (
            <p>
              CFI&apos;s public work already spans research, convening and partner learning. A transaction-level capital trail would complement that work by showing which announced financing channels can be followed to deployment, and by how much a lender&apos;s willingness to answer three questions moves each commitment up the scale.
            </p>
          ) : (
            <p>
              A transaction-level capital trail can complement financial-inclusion research and partner learning by showing which announced financing channels can be followed to deployment, and how far a lender&apos;s willingness to answer a few questions moves each commitment up the scale.
            </p>
          )}
          <ol className="list-decimal space-y-2 pl-5">
            <li><b className="text-[color:var(--text)]">Maintain the upstream ledger.</b> Deal Intelligence keeps the dated, source-linked register of disclosed facilities, with a trace depth and an evidence note for each, using lender dates where the lender publishes them.</li>
            <li><b className="text-[color:var(--text)]">Ask three questions per facility.</b> Invite participating lenders and funders to confirm the amount drawn to date, the amount lent on, and, if they choose, an aggregated count of borrowers by segment. The IFC and EIB commitments already have project pages with status, and the Development Bank of Nigeria already publishes aggregate lending, so they are natural first partners.</li>
            <li><b className="text-[color:var(--text)]">Join only safe, aggregated evidence.</b> If partner institutions opt in, compare reported deployment with aggregated borrower reach and segments such as women-led or rural businesses. No personally identifiable client data would be collected, held or published.</li>
            <li><b className="text-[color:var(--text)]">Publish a gap map that moves.</b> Show each commitment&apos;s depth over time, where the trail stops by institution type, and which countries and segments merit further partner research, with confirmed, reported and unverified steps kept visibly separate.</li>
          </ol>
          {proposal ? (
            <>
              <p>
                A first pilot could use the Nigerian register as a proof of method, with CFI selecting the priority markets and partner institutions. The lenders and banks named in the register are suggestions only; none has been approached.
              </p>
              <p>
                The proposed division of work is complementary: Deal Intelligence contributes deal discovery, source reconciliation and public monitoring; CFI shapes the inclusion questions, partner safeguards and interpretation. Accion&apos;s public description of its <a className="text-verified hover:underline" href={ACCION_IMPACT_URL} target="_blank" rel="noopener noreferrer">impact reporting</a> is context only.
              </p>
            </>
          ) : (
            <>
              <p>
                A first pilot could use the Nigerian register as a proof of method. Participating financial service providers and capital providers would be invited to confirm deployment and share only agreed, aggregated evidence; none has been approached or has confirmed anything here.
              </p>
              <p>
                The proposed division of work pairs deal discovery, source reconciliation and public monitoring with an inclusion research partner&apos;s expertise in safeguards and interpretation.
              </p>
            </>
          )}
          {proposal && (
            <div className="mt-6 flex flex-wrap items-center gap-4 print:hidden">
              <a href={CONTACT_HREF} className="btn btn-primary">Discuss a research pilot</a>
              <a href={`mailto:${CONTACT_EMAIL}?subject=${encodeURIComponent("Proposed CFI capital-to-client evidence pilot")}`} className="text-sm text-verified hover:underline">{CONTACT_EMAIL}</a>
            </div>
          )}
        </Part>

        <p className="border-t hairline pt-6 text-xs leading-5 text-[color:var(--dim)]">
          Version note, 23 December 2026: version 2 adds the lender and borrower layer and the trace-depth scale, widens the register from four Nigerian facilities to ten commitments, and restates the headline finding around how far each can be traced. It corrects earlier descriptions: the AFD Group announcement is two signed loans of $30 million each, the AfDB package for Sterling Bank is approved and not yet operational, and the Development Bank of Nigeria commitment followed a ceremonial signing. Version 1 of 19 December, corrected 21 December, remains archived.
        </p>
        <p className="pt-3 text-xs leading-5 text-[color:var(--dim)]">
          Deal Intelligence research, version 2. This report describes disclosed financing and evidence gaps; it is not investment advice and does not assess borrower creditworthiness or the social impact of any institution.
        </p>
      </Container>
    </PublicPage>
  );
}
