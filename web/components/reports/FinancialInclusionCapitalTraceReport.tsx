import type { ReactNode } from "react";
import { PublicPage } from "../PublicPage";
import { Container } from "../primitives";
import {
  GUARANTEE_USD_M,
  INCLUSION_CAPITAL_ROWS,
  INCLUSION_CAPITAL_TOTAL_USD_M,
  SME_TARGETED_ANNOUNCEMENT_USD_M,
  WOMEN_YOUTH_RESERVED_USD_M,
} from "../../lib/financial-inclusion-capital-data";
import { CONTACT_EMAIL } from "../../lib/site";

export const REPORT_TITLE = "The last-mile proof gap: Following Nigeria's disclosed SME-credit facilities";
export const REPORT_DESCRIPTION =
  "A transaction-level pilot tracing four disclosed Nigerian business and SME financing announcements, their capital providers and what public reporting does not establish about downstream lending.";

const CFI_FUNDING_URL =
  "https://www.centerforfinancialinclusion.org/article/financial-inclusion-in-2026-progress-funding-shifts-and-the-next-phase-of-the-sector/";
const ACCION_IMPACT_URL = "https://www.accion.org/our-impact/";
const CONTACT_HREF = "/contact?topic=data#form";
const csvPath = "/reports/financial-inclusion-capital-trace-v1.csv";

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

function Register() {
  return (
    <div className="overflow-x-auto rounded-xl border hairline">
      <table className="w-full min-w-[860px] border-collapse text-left text-sm">
        <thead>
          <tr className="border-b hairline text-left text-[0.68rem] uppercase tracking-[0.12em] text-[color:var(--dim)]">
            {["Date", "Intermediary", "Capital provider", "Use described", "Reported $M", "Evidence"].map((item) => (
              <th key={item} className={`px-4 py-3 font-medium ${item === "Reported $M" ? "text-right" : ""}`}>{item}</th>
            ))}
          </tr>
        </thead>
        <tbody>
          {INCLUSION_CAPITAL_ROWS.map((row, index) => (
            <tr key={row.id} className={index < INCLUSION_CAPITAL_ROWS.length - 1 ? "border-b hairline" : ""}>
              <td className="whitespace-nowrap px-4 py-3 font-mono text-xs">{row.announced}</td>
              <td className="px-4 py-3">
                <a className="text-verified hover:underline" href={`/deals/${row.id}`}>{row.channel}</a>
              </td>
              <td className="px-4 py-3">{row.capitalProvider}</td>
              <td className="max-w-64 px-4 py-3 text-xs leading-5">{row.useOfProceeds}</td>
              <td className="whitespace-nowrap px-4 py-3 text-right font-mono text-xs">${row.usdM}M</td>
              <td className="max-w-64 px-4 py-3 text-xs leading-5">
                {row.evidence}
                <a className="mt-1 block text-verified hover:underline" href={row.article} target="_blank" rel="noopener noreferrer">
                  Source article ({row.outlets} outlets)
                </a>
              </td>
            </tr>
          ))}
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
          <div className="flex gap-2"><dt className="text-[color:var(--dim)]">Published</dt><dd>19 December 2026, corrected 21 December 2026, version 1</dd></div>
          <div className="flex gap-2"><dt className="text-[color:var(--dim)]">Coverage</dt><dd>Nigeria announcements, 18 December 2025 to 17 December 2026</dd></div>
          <div className="flex gap-2"><dt className="text-[color:var(--dim)]">Access</dt><dd>Free to read, no account needed</dd></div>
          {proposal && <div className="flex gap-2"><dt className="text-[color:var(--dim)]">Status</dt><dd>Proposal for discussion, not endorsed by a third party</dd></div>}
        </dl>

        <p className="mt-6 flex flex-wrap items-center gap-x-5 gap-y-2 text-sm print:hidden">
          <a className="btn" href={pdf} download>Download PDF, version 1</a>
          <a className="text-verified hover:underline" href={csvPath} download>Download the four-record register as CSV</a>
        </p>
        <p className="mt-2 text-xs text-[color:var(--dim)]">The PDF and CSV are fixed at version 1, corrected 21 December 2026. Snapshot frozen 18 December 2026; reported facility amounts are not evidence of disbursement or lending to end clients.</p>

        <p className="lede mt-8 max-w-3xl">
          Four announcements in the sample total ${INCLUSION_CAPITAL_TOTAL_USD_M} million. Three describe SME lending as the target (${SME_TARGETED_ANNOUNCEMENT_USD_M} million). The fourth, $60 million from AFD Group, is split evenly: $30 million to the Bank of Industry for cultural and creative industries and $30 million to Sterling Bank for renewable energy and agricultural SMEs, among other areas. ${GUARANTEE_USD_M} million of the total is a guarantee and not funding.
        </p>
        <p className="mt-4 max-w-3xl text-sm leading-6 text-[color:var(--muted)]">
          This is a traceability finding, not an impact claim. The announcements identify capital providers, intermediary institutions and intended uses; the public evidence we reviewed does not establish what was disbursed, who ultimately borrowed, or what changed for those borrowers.
        </p>
        <div className="mt-8 grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
          <Stat value="$267M" label="Reported across four announcements: two signed, one approved, one secured" />
          <Stat value={`$${SME_TARGETED_ANNOUNCEMENT_USD_M}M`} label="In three announcements that describe SMEs as the target" />
          <Stat value={`$${WOMEN_YOUTH_RESERVED_USD_M}M`} label="The only reported reservation by customer group: women and youth-owned firms, within the AfDB line" />
          <Stat value="0 / 4" label="Announcements reporting drawdown or end-borrower outcomes" />
        </div>

        <Part id="question" title="The question: what can we follow beyond the announcement?">
          <p>
            Existing sector-level analysis has described a funding reconfiguration and the risk that support for last-mile work becomes harder to sustain. This report does not repeat that macro analysis. It tests a narrower, practical question: can public deal signals be connected to the intermediaries and, with partner consent, to verified onward lending?
          </p>
          <p>
            The pilot starts where public evidence is strongest: dated, named debt facilities with an announced business or SME lending purpose. It then identifies where the evidence chain stops. A stated purpose is not proof of disbursement, eligibility, affordability or consumer outcomes.
          </p>
          <p>
            A published <a className="text-verified hover:underline" href={CFI_FUNDING_URL} target="_blank" rel="noopener noreferrer">2026 sector outlook</a> provides context for this funding shift. The proposed transaction-level analysis is designed to complement, not reproduce, that kind of macro view.
          </p>
        </Part>

        <Part id="sample" title="What the Nigerian pilot sample shows">
          <Register />
          <ul className="list-disc space-y-2 pl-5">
            <li><b className="text-[color:var(--text)]">The public trail is wholesale-first.</b> The four announcements name development finance providers and intermediary institutions. They do not disclose the final borrowers. Only one reports an onward channel: DBN says it will route its facility through partner financial institutions, without amounts per institution.</li>
            <li><b className="text-[color:var(--text)]">The intended use is not equally specific.</b> The AfDB package to Sterling Bank is the most detailed: a $50 million line of credit with at least 30 percent, about $15 million, reserved for women-owned, women-led and youth-owned enterprises, plus a $20 million sustainable loan, a $2 million concessional agricultural loan and a $30 million trade finance guarantee. The AFD Group announcement splits $30 million to each bank, and only the Sterling half names SMEs. Intended use is not a count of clients reached.</li>
            <li><b className="text-[color:var(--text)]">Status differs.</b> The AFD Group and NEXIM facilities are reported as signed. The AfDB package is reported as approved and not yet operational, and the DBN facility as secured, with no signing details.</li>
            <li><b className="text-[color:var(--text)]">A facility is not an outcome.</b> A signed amount is not a disbursement, an outstanding loan balance or a count of clients reached. These figures should not be read as additional capital mobilized for end borrowers.</li>
          </ul>
        </Part>

        <Part id="method" title="Scope, method and limits">
          <p>
            We selected four Nigeria records in Deal Intelligence&apos;s frozen 18 December 2026 evidence snapshot: financing announcements dated 18 December 2025 through 17 December 2026, recorded as debt and describing SME, export-SME or broader business lending. The register includes the stated amount, capital provider, intermediary, article reviewed and the specific evidence gap for each record. On 21 December 2026 we re-read each article in full and corrected the register, as described in the version note below.
          </p>
          <p>
            The $207 million figure is the sum of the three announcements whose descriptions name SMEs as the target. It is an announcement total and not an SME lending amount: the AfDB package includes a $30 million guarantee and a $20 million green and social loan. The AFD Group announcement is $60 million, split $30 million to each bank. The four announcement amounts sum to $267 million, of which $30 million is a guarantee. No amount is treated as disbursed or counted twice.
          </p>
          <p>
            This small, single-country, public-announcement sample is illustrative, not representative of Nigeria&apos;s total SME finance market or Africa&apos;s inclusive-finance flows. Press articles can repeat a single announcement; outlet counts indicate source coverage, not independent verification. Missing client or disbursement data here means it was not present in the sources reviewed, not that institutions lack it.
          </p>
        </Part>

        <Part id="proposal" title={proposal ? "A pilot we would propose to CFI" : "A practical next step"}>
          {proposal ? (
            <p>
              CFI&apos;s public work already spans research, convening and partner learning. A transaction-level capital trail would complement that work by showing which announced financing channels can be followed to deployment.
            </p>
          ) : (
            <p>
              A transaction-level capital trail can complement financial-inclusion research and partner learning by showing which announced financing channels can be followed to deployment.
            </p>
          )}
          <ol className="list-decimal space-y-2 pl-5">
            <li><b className="text-[color:var(--text)]">Build the upstream ledger.</b> Deal Intelligence maintains a dated register of disclosed facilities, instruments, capital providers, intermediaries, intended use and status, with source links and confidence notes.</li>
            <li><b className="text-[color:var(--text)]">Validate the hand-off.</b> Invite participating lenders and funders to confirm whether facilities were drawn and onward-lent, with amount ranges, timing and eligibility rules. Keep unconfirmed steps visibly unconfirmed.</li>
            <li><b className="text-[color:var(--text)]">Join only safe, aggregated evidence.</b> If partner institutions opt in, compare reported deployment with aggregated borrower reach and segments such as women-led or rural businesses. No personally identifiable client data is needed or proposed.</li>
            <li><b className="text-[color:var(--text)]">Publish a decision-useful gap map.</b> Show where public capital signals cluster, where flows are hard to verify, and which countries, market segments or institution types merit further partner research, not claims of impact or causality.</li>
          </ol>
          {proposal ? (
            <>
              <p>
                A first pilot could use the Nigerian register as a proof of method, with CFI selecting the priority markets and partner institutions. Possible contributors include the capital providers and banks named in the records. They are suggestions only. None has been approached, and no partnership or agreement exists.
              </p>
              <p>
                The proposed division of work is complementary: Deal Intelligence contributes deal discovery, source reconciliation and public monitoring; CFI shapes the inclusion questions, partner safeguards and interpretation. Accion&apos;s public description of its impact measurement approach is <a className="text-verified hover:underline" href={ACCION_IMPACT_URL} target="_blank" rel="noopener noreferrer">here</a>.
              </p>
            </>
          ) : (
            <>
              <p>
                A first pilot could use the Nigerian register as a proof of method. Participating financial service providers and capital providers would be invited to confirm deployment and share only agreed, aggregated evidence; none has been approached or committed.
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
          Version note, 21 December 2026: the first version of 19 December described all four facilities as signed, the AfDB figure as an on-lending line for SMEs and the AFD figure as having no allocation by bank. The articles show an approved package that includes a guarantee, a secured facility and a split of $30 million to each bank. The register and figures above are corrected.
        </p>
        <p className="pt-3 text-xs leading-5 text-[color:var(--dim)]">
          Deal Intelligence research, version 1. This report describes disclosed financing and evidence gaps; it is not investment advice and does not assess borrower creditworthiness or the social impact of any institution.
        </p>
      </Container>
    </PublicPage>
  );
}
