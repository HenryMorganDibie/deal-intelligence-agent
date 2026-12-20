import type { ReactNode } from "react";
import { PublicPage } from "../PublicPage";
import { Container } from "../primitives";
import { PROMISE_EVIDENCE, PROMISE_SOURCES } from "../../lib/nigeria-2027-promises-data";

export const REPORT_TITLE = "Nigeria 2027: Promises, Price Tags & Proof";
export const REPORT_DESCRIPTION =
  "A first evidence audit of specific economic commitments reported in one 2027 presidential manifesto, with the source trail, disclosed costing and funding details, and limits made explicit.";

const csvPath = "/reports/nigeria-2027-economic-promises-v0.1.csv";
const inecUrl = PROMISE_SOURCES.find((s) => s.id === "inec")!.url;
const tvcUrl = PROMISE_SOURCES.find((s) => s.id === "tvc")!.url;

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
      <table className="w-full min-w-[1050px] border-collapse text-left text-sm">
        <thead>
          <tr className="border-b hairline text-[0.68rem] uppercase tracking-[0.12em] text-[color:var(--dim)]">
            {["ID", "Area", "Reported commitment", "Cost in source reviewed", "Funding in source reviewed", "What remains unknown"].map((heading) => (
              <th key={heading} className="px-4 py-3 font-medium">{heading}</th>
            ))}
          </tr>
        </thead>
        <tbody>
          {PROMISE_EVIDENCE.map((row, index) => (
            <tr key={row.id} className={index < PROMISE_EVIDENCE.length - 1 ? "border-b hairline" : ""}>
              <td className="whitespace-nowrap px-4 py-3 font-mono text-xs">{row.id}</td>
              <td className="px-4 py-3">{row.area}</td>
              <td className="max-w-72 px-4 py-3">
                <p className="font-medium text-[color:var(--text)]">{row.commitment}</p>
                <p className="mt-1 text-xs leading-5">{row.specifics}</p>
              </td>
              <td className="max-w-64 px-4 py-3 text-xs leading-5">{row.disclosedCost}</td>
              <td className="max-w-64 px-4 py-3 text-xs leading-5">{row.disclosedFunding}</td>
              <td className="max-w-72 px-4 py-3 text-xs leading-5">{row.evidenceLimit}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

export function Nigeria2027PromisesReport() {
  return (
    <PublicPage>
      <Container className="max-w-4xl pb-24 pt-16 sm:pt-24">
        <div role="note" className="rounded-xl border border-amber-500/40 bg-amber-500/5 p-5 text-sm leading-6">
          <b className="text-[color:var(--text)]">Working draft — not cleared for publication.</b>{" "}
          This first case study reviews one reported manifesto and is not a comparison of the presidential field.
          It is being built for a planned first-week-of-January release. The evidence cut-off and candidate coverage
          must be refreshed before publication.
        </div>

        <p className="eyebrow mt-10">Deal Intelligence research · Nigeria · Version 0.1</p>
        <h1 className="h2 mt-5 !text-[clamp(1.9rem,1.2rem+2.6vw,3rem)]">{REPORT_TITLE}</h1>
        <p className="lede mt-4 max-w-3xl">
          A first evidence audit of economic commitments in the 2027 campaign: what is specific, what is costed,
          and what the public record reviewed so far does not establish.
        </p>
        <dl className="mt-6 grid gap-x-8 gap-y-2 text-sm sm:grid-cols-2">
          <div className="flex gap-2"><dt className="text-[color:var(--dim)]">Prepared</dt><dd>20 December 2026</dd></div>
          <div className="flex gap-2"><dt className="text-[color:var(--dim)]">Evidence reviewed through</dt><dd>20 December 2026</dd></div>
          <div className="flex gap-2"><dt className="text-[color:var(--dim)]">Coverage</dt><dd>One secondary review of one presidential ticket&apos;s manifesto</dd></div>
          <div className="flex gap-2"><dt className="text-[color:var(--dim)]">Status</dt><dd>Working draft; not a full-field comparison</dd></div>
        </dl>
        <p className="mt-6 print:hidden">
          <a className="btn" href={csvPath} download>Download the five-claim evidence register (CSV)</a>
        </p>
        <p className="mt-2 text-xs text-[color:var(--dim)]">
          The register records what the cited article reports and separates it from information the article does not establish.
        </p>

        <p className="lede mt-8 max-w-3xl">
          The first case study is the African Action Congress (AAC) manifesto attributed to presidential candidate
          Omoyele Sowore. TVC News reports five relevant commitments: a ₦500,000 monthly minimum wage, restored
          petrol subsidy, round-the-clock electricity, one million homes, and a nationwide employment programme.
          The article also describes broad revenue and spending measures, but no quantified amount allocated to
          these individual pledges.
        </p>
        <p className="mt-4 max-w-3xl text-sm leading-6 text-[color:var(--muted)]">
          That is a traceability finding, not a verdict on feasibility. The underlying manifesto was not independently
          reviewed for this version, and one ticket&apos;s reported programme cannot represent the field. The article says
          the party intends to publish its budget assumptions and affordability projections; that transparency
          commitment is concrete, but the reviewed article does not provide those assumptions.
        </p>
        <div className="mt-8 grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
          <Stat value="18" label="Named presidential tickets in the INEC list reviewed; one separate row is blank and marked Court Order" />
          <Stat value="1" label="Ticket with a detailed, readable manifesto review included in this first case study" />
          <Stat value="5" label="Economic commitment clusters captured in the register" />
          <Stat value="0" label="Candidate scores, rankings or election forecasts" />
        </div>

        <Part id="question" title="The question: can a voter follow a promise to its price tag?">
          <p>
            Campaign promises are easy to repeat and hard to compare. A useful comparison needs more than a slogan:
            it needs the action, target, responsible institution, timetable, cost basis and a funding route that can
            be checked. This first version tests those fields against one publicly reviewed account of a candidate
            manifesto. It does not claim that the article is the full manifesto or that the selected ticket is
            representative.
          </p>
          <p>
            The comparison rule is deliberately nonpartisan: an omitted detail is “not stated in the source reviewed,”
            not proof that no plan exists. A funding source named at manifesto level is not treated as funding for a
            specific pledge unless the source makes that connection.
          </p>
        </Part>

        <Part id="findings" title="What the reported commitments specify — and leave open">
          <Register />
          <p>
            Two claims have measurable headline values: ₦500,000 per month and one million homes. A number is not
            a costing. The article does not provide the underlying population or beneficiary count, unit costs,
            annual delivery schedule, or budget envelope needed to translate either target into a fiscal estimate.
          </p>
          <p>
            The electricity pledge describes infrastructure types but supplies no coverage baseline, megawatt or
            reliability target, staged timetable or project financing total in the article. The subsidy pledge
            includes audit and disclosure ideas, but no expenditure ceiling, price assumptions or beneficiary
            incidence analysis. These are precisely the details a later evidence review should seek in the original
            manifesto and supporting documents.
          </p>
        </Part>

        <Part id="funding" title="Funding: a route is named, not a funded plan">
          <p>
            TVC reports that the manifesto proposes recovering outstanding government revenue, tackling oil theft
            and illegal mining, reducing unnecessary public spending, reviewing tax exemptions and introducing
            progressive taxation. It also reports a commitment to publish budget assumptions and affordability
            projections, with independent monitoring of recovered funds.
          </p>
          <p>
            Those are proposed revenue and governance measures, not quantified proceeds. The reviewed article does
            not show an estimate, collection timetable, legal authority, administrative cost, or allocation connecting
            these measures to the five registered commitments. This report therefore does not add the measures up,
            assume they would yield a particular amount, or describe the promises as funded.
          </p>
          <p>
            As broad context only, World Bank World Development Indicators report Nigeria&apos;s 2025 annual CPI inflation
            at 23.0% and real GDP growth at 4.0% (dataset updated 16 December 2026). These are lagging annual
            observations, not current prices, campaign baselines or 2027 forecasts. They show why cost-of-living
            pledges and growth targets need clearly dated baselines and measurable endpoints.
          </p>
        </Part>

        <Part id="scope" title="Who is covered — and who is not">
          <p>
            INEC&apos;s 31 October 2026 updated presidential candidate list contains 18 named tickets; it also contains
            one additional row marked “Court Order” without a named ticket. The list is the population reference for
            the planned full-field review, not evidence that every ticket has been assessed here.
          </p>
          <p>
            This draft covers only the AAC ticket because the research located and reviewed a detailed, accessible
            manifesto account for it. It makes no claim that AAC is the only ticket with a manifesto, that other
            tickets lack economic commitments, or that its commitments are more or less detailed than those of any
            other candidate. The full-field comparison is not complete and must be completed before this report is
            presented as comparative research.
          </p>
        </Part>

        <Part id="method" title="Method, source status and limitations">
          <ul className="list-disc space-y-2 pl-5">
            <li><b className="text-[color:var(--text)]">Source cut-off.</b> Sources checked through 20 December 2026. A final edition needs a new, declared cut-off in January.</li>
            <li><b className="text-[color:var(--text)]">Candidate population.</b> The official INEC list is used for the population count and ticket identity; campaign claims are not inferred from the election-news tagging database.</li>
            <li><b className="text-[color:var(--text)]">Secondary source.</b> The claim-level register is based on TVC News&apos; review of the AAC manifesto, not an original manifesto PDF. Until the original is retrieved and checked, wording and omissions describe that article only.</li>
            <li><b className="text-[color:var(--text)]">Evidence language.</b> “Not stated” means not stated in the cited article; it does not mean absent from the source manifesto or from other materials.</li>
            <li><b className="text-[color:var(--text)]">Macro context.</b> World Bank 2025 annual observations are dated, lagging context. No causal link to a campaign promise is inferred.</li>
            <li><b className="text-[color:var(--text)]">Not assessed.</b> Legal authority, implementation capacity, independent costing, distributional impacts, and the relationship between the manifesto&apos;s general funding proposals and individual pledges remain unassessed.</li>
            <li><b className="text-[color:var(--text)]">No score or forecast.</b> This report does not rank candidates, judge policy desirability or predict election results.</li>
          </ul>
        </Part>

        <Part id="sources" title="Sources reviewed">
          <ol className="list-decimal space-y-3 pl-5">
            {PROMISE_SOURCES.map((source) => (
              <li key={source.id}>
                <a className="text-verified hover:underline" href={source.url} target="_blank" rel="noopener noreferrer">
                  {source.publisher}: {source.title}
                </a>
                <span> · {source.date}. {source.note}</span>
              </li>
            ))}
          </ol>
          <p className="text-xs text-[color:var(--dim)]">
            Official election dates are published on the <a className="text-verified hover:underline" href="https://www.inecnigeria.org/elections/calendar" target="_blank" rel="noopener noreferrer">INEC election calendar</a>.
            The calendar lists 16 January 2027 for presidential/National Assembly elections and 6 February 2027 for governorship/state assembly elections; recheck it before publication.
          </p>
        </Part>

        <section className="border-t hairline pt-8">
          <p className="text-xs leading-5 text-[color:var(--dim)]">
            Draft citation: Deal Intelligence (2026). {REPORT_TITLE}, Version 0.1, working draft prepared 20 December 2026.
            {" "}Not for publication as a full-field comparison.
            {" "}
            <a className="text-verified hover:underline" href={tvcUrl} target="_blank" rel="noopener noreferrer">TVC News source reviewed</a>
            {" · "}
            <a className="text-verified hover:underline" href={inecUrl} target="_blank" rel="noopener noreferrer">INEC candidate list</a>.
          </p>
        </section>
      </Container>
    </PublicPage>
  );
}
