import type { ReactNode } from "react";
import { PublicPage } from "../PublicPage";
import { Container } from "../primitives";
import {
  NAMED_FINANCINGS,
  OTHER_TICKETS,
  PROMISE_ROWS,
  PROMISE_SOURCES,
  TICKETS,
  type PromiseRow,
  type Ticket,
} from "../../lib/nigeria-2027-promises-data";

export const REPORT_TITLE = "Nigeria 2027: Promises, Price Tags & Proof";
export const REPORT_DESCRIPTION =
  "What each reviewed 2027 presidential ticket says about the cost and funding of its economic commitments, in the same fields for every ticket, with the source trail and the limits made explicit.";

const csvPath = "/reports/nigeria-2027-economic-promises-v1.csv";
const NAMED_TICKETS = 18;
const reviewed = TICKETS.filter((t) => t.grade !== "No document found");
const official = TICKETS.filter((t) => t.grade === "Official document" || t.grade === "Document read, copy unconfirmed");
const press = TICKETS.filter((t) => t.grade === "Press account only");
const costStated = PROMISE_ROWS.filter((r) => r.costStated);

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

function sourceLinks(ticket: Ticket) {
  return ticket.sourceIds.map((id) => PROMISE_SOURCES.find((s) => s.id === id)).filter(Boolean);
}

function TicketCoverage() {
  return (
    <div className="overflow-x-auto rounded-xl border hairline print:overflow-visible">
      <table className="w-full min-w-[760px] border-collapse text-left text-sm print:!min-w-0 print:text-[9px]">
        <thead>
          <tr className="border-b hairline text-[0.68rem] uppercase tracking-[0.12em] text-[color:var(--dim)]">
            {["Party", "Ticket", "Source reviewed", "What was and was not read"].map((h) => (
              <th key={h} className="px-4 py-3 font-medium">{h}</th>
            ))}
          </tr>
        </thead>
        <tbody>
          {[...TICKETS]
            .sort((a, b) => a.party.localeCompare(b.party))
            .map((t, i, arr) => (
              <tr key={t.id} className={i < arr.length - 1 ? "border-b hairline align-top" : "align-top"}>
                <td className="whitespace-nowrap px-4 py-3 font-mono text-xs">{t.party}</td>
                <td className="px-4 py-3">{t.names}</td>
                <td className="px-4 py-3">{t.grade}</td>
                <td className="px-4 py-3 text-xs leading-5">{t.note}</td>
              </tr>
            ))}
        </tbody>
      </table>
    </div>
  );
}

function OtherTicketCoverage() {
  return (
    <div className="overflow-x-auto rounded-xl border hairline print:overflow-visible">
      <table className="w-full min-w-[760px] border-collapse text-left text-sm print:!min-w-0 print:text-[9px]">
        <thead>
          <tr className="border-b hairline text-[0.68rem] uppercase tracking-[0.12em] text-[color:var(--dim)]">
            {["Party", "Ticket as printed by INEC", "Status", "What was found"].map((h) => (
              <th key={h} className="px-4 py-3 font-medium">{h}</th>
            ))}
          </tr>
        </thead>
        <tbody>
          {OTHER_TICKETS.map((t, i) => (
            <tr key={t.party} className={i < OTHER_TICKETS.length - 1 ? "border-b hairline align-top" : "align-top"}>
              <td className="whitespace-nowrap px-4 py-3 font-mono text-xs">{t.party}</td>
              <td className="px-4 py-3">{t.names}</td>
              <td className="px-4 py-3">{t.status}</td>
              <td className="px-4 py-3 text-xs leading-5">
                {t.note}
                {t.press ? (
                  <>
                    {" "}
                    <a className="text-verified hover:underline" href={t.press.url} target="_blank" rel="noopener noreferrer">{t.press.label}</a>
                  </>
                ) : null}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function Register({ ticket, rows }: { ticket: Ticket; rows: PromiseRow[] }) {
  const links = sourceLinks(ticket);
  return (
    <div className="space-y-3">
      <h3 className="text-base font-medium text-[color:var(--text)]">
        {ticket.party}: {ticket.names}
        <span className="ml-2 text-xs font-normal text-[color:var(--dim)]">{ticket.grade}</span>
      </h3>
      <p className="text-xs leading-5">
        {links.map((s, i) => (
          <span key={s!.id}>
            {i > 0 ? " and " : "Source: "}
            <a className="text-verified hover:underline" href={s!.url} target="_blank" rel="noopener noreferrer">{s!.publisher}</a>
          </span>
        ))}
      </p>
      <div className="overflow-x-auto rounded-xl border hairline print:overflow-visible">
        <table className="w-full min-w-[1150px] border-collapse text-left text-sm print:!min-w-0 print:text-[9px]">
          <thead>
            <tr className="border-b hairline text-[0.68rem] uppercase tracking-[0.12em] text-[color:var(--dim)]">
              {["ID", "Area", "Commitment as reported", "Page", "Baseline stated", "Cost stated", "Funding stated", "What remains unknown"].map((h) => (
                <th key={h} className="px-3 py-3 print:px-1.5 print:py-1.5 font-medium">{h}</th>
              ))}
            </tr>
          </thead>
          <tbody>
            {rows.map((row, i) => (
              <tr key={row.id} className={i < rows.length - 1 ? "border-b hairline align-top" : "align-top"}>
                <td className="whitespace-nowrap px-3 py-3 print:px-1.5 print:py-1.5 font-mono text-xs">{row.id}</td>
                <td className="px-3 py-3 print:px-1.5 print:py-1.5 text-xs leading-5">{row.area}</td>
                <td className="max-w-72 px-3 py-3 print:px-1.5 print:py-1.5 text-xs leading-5 text-[color:var(--text)]">{row.commitment}</td>
                <td className="whitespace-nowrap px-3 py-3 print:px-1.5 print:py-1.5 text-xs">{row.page}</td>
                <td className="max-w-48 px-3 py-3 print:px-1.5 print:py-1.5 text-xs leading-5">{row.baseline}</td>
                <td className="max-w-56 px-3 py-3 print:px-1.5 print:py-1.5 text-xs leading-5">{row.cost}</td>
                <td className="max-w-56 px-3 py-3 print:px-1.5 print:py-1.5 text-xs leading-5">{row.funding}</td>
                <td className="max-w-64 px-3 py-3 print:px-1.5 print:py-1.5 text-xs leading-5">{row.unknown}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}

function Financings() {
  return (
    <div className="overflow-x-auto rounded-xl border hairline print:overflow-visible">
      <table className="w-full min-w-[1000px] border-collapse text-left text-sm print:!min-w-0 print:text-[9px]">
        <thead>
          <tr className="border-b hairline text-[0.68rem] uppercase tracking-[0.12em] text-[color:var(--dim)]">
            {["Item", "Amount named", "What the document says", "Page", "Checked against other sources"].map((h) => (
              <th key={h} className="px-4 py-3 font-medium">{h}</th>
            ))}
          </tr>
        </thead>
        <tbody>
          {NAMED_FINANCINGS.map((f, i) => (
            <tr key={f.item} className={i < NAMED_FINANCINGS.length - 1 ? "border-b hairline align-top" : "align-top"}>
              <td className="px-4 py-3">{f.item}</td>
              <td className="whitespace-nowrap px-4 py-3 font-mono text-xs">{f.amount}</td>
              <td className="px-4 py-3 text-xs leading-5">{f.detail}</td>
              <td className="whitespace-nowrap px-4 py-3 text-xs">{f.page}</td>
              <td className="max-w-80 px-4 py-3 text-xs leading-5">{f.check}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

export function Nigeria2027PromisesReport() {
  const byTicket = (id: string) => PROMISE_ROWS.filter((r) => r.ticketId === id);
  const order = ["APC", "APM", "ADC", "NDC", "AAC"];
  const sorted = order
    .map((id) => TICKETS.find((t) => t.id === id)!)
    .sort((a, b) => a.party.localeCompare(b.party));

  return (
    <PublicPage>
      <Container className="max-w-4xl pb-24 pt-16 sm:pt-24">
        <div role="note" className="rounded-xl border border-amber-500/40 bg-amber-500/5 p-5 text-sm leading-6">
          <b className="text-[color:var(--text)]">Scope note.</b>{" "}
          The ADC rows describe press accounts, because the party&apos;s own document could not be retrieved
          when this version was prepared. They will be replaced with rows from the document when it can be read.
        </div>

        <p className="eyebrow mt-10">Deal Intelligence research · Nigeria · Version 1</p>
        <h1 className="h2 mt-5 !text-[clamp(1.9rem,1.2rem+2.6vw,3rem)]">{REPORT_TITLE}</h1>
        <p className="lede mt-4 max-w-3xl">
          Campaign promises are easy to repeat and hard to price. This report records, in the same fields for every
          ticket reviewed, what each source says about baseline, cost and funding, and what it leaves unstated.
        </p>
        <dl className="mt-6 grid gap-x-8 gap-y-2 text-sm sm:grid-cols-2">
          <div className="flex gap-2"><dt className="text-[color:var(--dim)]">Prepared</dt><dd>31 December 2026</dd></div>
          <div className="flex gap-2"><dt className="text-[color:var(--dim)]">Evidence reviewed through</dt><dd>31 December 2026</dd></div>
          <div className="flex gap-2"><dt className="text-[color:var(--dim)]">Election</dt><dd>16 January 2027 (presidential)</dd></div>
          <div className="flex gap-2"><dt className="text-[color:var(--dim)]">Status</dt><dd>Version 1; no scores or rankings</dd></div>
        </dl>
        <p className="mt-6 print:hidden">
          <a className="btn" href={csvPath} download>Download the full register (CSV)</a>
        </p>

        <div className="mt-8 grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
          <Stat value={`${reviewed.length} of ${NAMED_TICKETS}`} label="Named presidential tickets reviewed; the other tickets were not reviewed and no conclusion is drawn about them" />
          <Stat value={`${official.length} + ${press.length}`} label="Tickets read from a party document, plus tickets described only by press accounts" />
          <Stat value={String(PROMISE_ROWS.length)} label="Commitments recorded, each in the same fields" />
          <Stat value="0" label="Candidate scores, rankings or election forecasts" />
        </div>

        <Part id="rule" title="The rule used for every ticket">
          <p>
            Each commitment is recorded with the same fields: what was promised, where it appears, the baseline it
            starts from, any cost stated, any funding stated, and what remains unknown. A detail that is absent is
            recorded as not stated in the source reviewed. That is not proof that no plan exists, and it is not a
            judgement of whether a commitment is good policy.
          </p>
          <p>
            A funding route named for a whole programme is not treated as funding for a specific pledge unless the
            source makes that connection. A capitalisation target is not treated as a cost.
          </p>
        </Part>

        <Part id="coverage" title="Who is covered, and from what source">
          <TicketCoverage />
          <p>
            Where the party&apos;s own document was read, rows cite its page numbers. Where only press accounts were
            available, rows describe the article, in the article&apos;s wording, and cannot be taken as the
            manifesto&apos;s own text. The INEC list names {NAMED_TICKETS} tickets, and one further row is marked Court
            Order without a named ticket. The remaining {NAMED_TICKETS - TICKETS.length} named tickets were not
            reviewed. The table below states what was found for each, so a missing register is not mistaken for a
            missing party. A ticket described by a press account is not scored, and no conclusion is drawn about
            any of them.
          </p>
          <h3 className="mt-6 text-base font-medium text-[color:var(--text)]">Tickets not reviewed</h3>
          <OtherTicketCoverage />
        </Part>

        <Part id="registers" title="The registers, in alphabetical order by party">
          <div className="space-y-10">
            {sorted.map((ticket) => (
              <Register key={ticket.id} ticket={ticket} rows={byTicket(ticket.id)} />
            ))}
          </div>
        </Part>

        <Part id="funding" title="What the party documents say about funding in general">
          <p>
            The APC document says commitments are to be funded first from what is already lost, so that progress rests
            less on new taxes and new borrowing, and that each commitment will carry a cost in a public delivery
            tracker (APC-16). The APM document says the first task is to redirect existing expenditure and that every
            major commitment will state whether it is funded by reprioritised expenditure, ordinary revenue, borrowing,
            a time bound fiscal credit or private investment (APM-11). In both, the amounts are deferred to a document
            published after the election.
          </p>
          <p>
            The NDC document takes a different form: it states baselines and end of term goals for its fiscal measures
            (deficit, debt interest, tax revenue, waivers) and a general rule to borrow only for projects that earn or
            save money (NDC-02 to NDC-06). In the passages reviewed it states no cost for its programmes.
          </p>
          <p>
            This report therefore cannot say what any programme would cost in total, and it does not estimate one.
          </p>
        </Part>

        <Part id="findings" title="What the register shows in aggregate">
          <p>
            Across the {PROMISE_ROWS.length} commitments recorded, {costStated.length} states a programme cost in the
            source reviewed: the US$1 billion HOPE-SP programme in the APC document (APC-03). Documents differ in
            what they state: the NDC document gives a baseline and an end of term goal for most headline measures, the
            APM document defers several baselines to a first year or 100 day publication, and the APC document gives
            targets with baselines but few costs. Where a document defers a baseline or costing, the row says so.
          </p>
          <p>
            This count describes the sources reviewed, which differ in kind: {official.length} are party documents and{" "}
            {press.length} are press accounts that would not be expected to carry every figure. It must not be read as a comparison of
            candidates, and the report offers none.
          </p>
          <p>
            One internal inconsistency was found and is recorded as written: the APM document caps its initial value
            chain groups at five in the text (page 19) and at four in its year one delivery table (page 25). One
            reporting conflict is also recorded: two accounts of the ADC launch differ on whether the oil subsidy
            would be removed or reintroduced (ADC-08).
          </p>
        </Part>

        <Part id="financings" title="Financings the APC document names as part of its record">
          <p>
            The APC document reports the transactions below as part of its record in office. They are party claims.
            Each was checked against other sources for this version, and the last column shows what was found. Only
            a claim that a lender, issuer or ministry confirms can appear as a deal record on the platform.
          </p>
          <Financings />
        </Part>

        <Part id="method" title="Method, source status and limitations">
          <ul className="list-disc space-y-2 pl-5">
            <li><b className="text-[color:var(--text)]">Source cut-off.</b> Sources checked through 31 December 2026.</li>
            <li><b className="text-[color:var(--text)]">Party documents.</b> The APC PDF is a text document. The APM PDF is a scan; its text was produced by OCR, and each figure quoted in the register was checked against the page image.</li>
            <li><b className="text-[color:var(--text)]">Press accounts.</b> For ADC, NDC and AAC the register records what an article reports. Quoted detail is limited to what the article states.</li>
            <li><b className="text-[color:var(--text)]">Not assessed.</b> Feasibility, legal authority, implementation capacity, independent costing and distributional effects.</li>
            <li><b className="text-[color:var(--text)]">No score or forecast.</b> The report does not rank candidates, judge policy desirability or predict results.</li>
            <li><b className="text-[color:var(--text)]">Corrections.</b> If a ticket believes a row misstates its document, the row will be checked against the document and corrected.</li>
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
            Official election dates are published on the{" "}
            <a className="text-verified hover:underline" href="https://www.inecnigeria.org/elections/calendar" target="_blank" rel="noopener noreferrer">INEC election calendar</a>.
          </p>
        </Part>

        <section className="border-t hairline pt-8">
          <p className="text-xs leading-5 text-[color:var(--dim)]">
            Citation: Deal Intelligence (2026). {REPORT_TITLE}, Version 1, prepared 31 December 2026.
          </p>
        </section>
      </Container>
    </PublicPage>
  );
}
