import type { ReactNode } from "react";
import { PublicPage } from "../PublicPage";
import { Container } from "../primitives";
import {
  EDU_COMPANIES,
  EDU_COMPANIES_SET_ASIDE,
  EDU_COUNTED_RAISES,
  operatorOf,
  EDU_DATABASE_FINDINGS,
  EDU_FINANCINGS,
  EDU_FINANCINGS_SET_ASIDE,
  EDU_READ_DATE,
  EDU_SIGNALS,
  EDU_SIGNALS_SET_ASIDE,
  EDU_TOTAL_COUNTED_M,
  SCHOOL_BENCHMARK,
} from "../../lib/nigeria-education-register-data";

export const REPORT_TITLE = "Nigeria's education sector: a register of companies, financings and expansion signals";
export const REPORT_DESCRIPTION =
  "A source-linked register of Nigerian education companies, financing transactions and expansion signals, kept as three separate datasets with source labels on every row and explicit exclusions.";

const csvPath = "/reports/nigeria-education-deals-v1.csv";
const pdfStandard = "/reports/nigeria-education-deals-2026-v2.pdf";
const pdfProposal = "/reports/nigeria-education-deals-opes-venit-v2.pdf";

function Part({ id, title, children }: { id: string; title: string; children: ReactNode }) {
  return (
    <section id={id} aria-labelledby={`${id}-title`} className="scroll-mt-24 border-t hairline py-10">
      <h2 id={`${id}-title`} className="h3 text-[1.375rem]">{title}</h2>
      <div className="mt-4 space-y-4 text-[0.9375rem] leading-relaxed text-[color:var(--muted)]">{children}</div>
    </section>
  );
}

function Src({ href, label }: { href: string; label: string }) {
  return <a className="text-verified hover:underline" href={href} target="_blank" rel="noopener noreferrer">{label}</a>;
}

function Table({ heads, children, min = 880 }: { heads: string[]; children: ReactNode; min?: number }) {
  return (
    <div className="overflow-x-auto rounded-xl border hairline">
      <table className="w-full border-collapse text-left text-sm" style={{ minWidth: min }}>
        <thead>
          <tr className="border-b hairline text-[0.68rem] uppercase tracking-[0.12em] text-[color:var(--dim)]">
            {heads.map((h) => <th key={h} className="px-4 py-3 font-medium">{h}</th>)}
          </tr>
        </thead>
        <tbody className="divide-y divide-[color:var(--line)]">{children}</tbody>
      </table>
    </div>
  );
}

function SetAside({ items }: { items: string[] }) {
  return (
    <>
      <p className="text-[color:var(--text)]"><b>Set aside, and why</b></p>
      <ul className="list-disc space-y-1.5 pl-5 text-sm">{items.map((i) => <li key={i}>{i}</li>)}</ul>
    </>
  );
}

export function NigeriaEducationDealsReport({ variant }: { variant: "proposal" | "standard" }) {
  const proposal = variant === "proposal";
  const direct = EDU_COMPANIES.filter((c) => c.grade === "Direct").length;
  const nameCell = (a: string, b: string) => (
    <td className="px-4 py-3"><p className="font-medium text-[color:var(--text)]">{a}</p><p className="mt-1 text-xs">{b}</p></td>
  );

  return (
    <PublicPage>
      <Container className="max-w-5xl pb-24 pt-16 sm:pt-24">
        {proposal && (
          <div className="rounded-2xl border hairline bg-[color:var(--panel)] p-6 sm:p-8">
            <p className="eyebrow">Proposed research collaboration with Opes Venit</p>
            <p className="h2 mt-4 !text-[clamp(1.6rem,1.1rem+2vw,2.5rem)]">A clearer view of Nigeria&apos;s education investment pipeline</p>
            <p className="lede mt-4 max-w-2xl">
              A focused pilot to extend this register: more companies, more verified transactions and expansion
              signals, and investor mapping where the public record allows it.
            </p>
            <p role="note" className="mt-6 rounded-lg border border-[color:var(--line-strong)] px-4 py-3 text-xs leading-5 text-[color:var(--muted)]">
              <b className="text-[color:var(--text)]">Status: proposal for discussion.</b> Prepared by Deal Intelligence.
              Opes Venit has not reviewed, endorsed or approved this proposal, and no partnership exists.
            </p>
          </div>
        )}

        <p className={proposal ? "eyebrow mt-14" : "eyebrow"}>Deal Intelligence research · Nigeria · Version 2</p>
        <h1 className="h2 mt-5 !text-[clamp(1.9rem,1.2rem+2.6vw,3rem)]">{REPORT_TITLE}</h1>
        <p className="lede mt-4 max-w-3xl">
          Education investment in Nigeria shows up as expansion, consolidation and operating growth as often as in
          announced rounds. This register keeps three different data points apart: who operates, who was financed,
          and who is expanding. Every row links to a page read in full on {EDU_READ_DATE}.
        </p>
        <dl className="mt-6 grid gap-x-8 gap-y-2 text-sm sm:grid-cols-2">
          <div className="flex gap-2"><dt className="text-[color:var(--dim)]">Prepared</dt><dd>21 December 2026, version 2 (replaces the one-record snapshot)</dd></div>
          <div className="flex gap-2"><dt className="text-[color:var(--dim)]">Window</dt><dd>Financings and signals from 1 January 2025 to 21 December 2026</dd></div>
          {proposal && <div className="flex gap-2"><dt className="text-[color:var(--dim)]">Status</dt><dd>Discussion proposal; not endorsed</dd></div>}
        </dl>

        <div className="mt-8 grid gap-3 sm:grid-cols-3">
          {[
            [String(EDU_COMPANIES.length), `companies with Nigerian operations; ${direct} stated directly in the source`],
            [String(EDU_FINANCINGS.length), `financing records: ${EDU_COUNTED_RAISES} disclosed raises worth $${EDU_TOTAL_COUNTED_M.toFixed(1)}M counted; ${EDU_FINANCINGS.length - EDU_COUNTED_RAISES} not counted (a raise with no stated Nigerian location, a pre-seed with no amount, two grants and a housing programme with no amount)`],
            [String(EDU_SIGNALS.length), "expansion signals, none of them financings"],
          ].map(([n, l]) => (
            <div key={l} className="rounded-xl border hairline p-4">
              <p className="h3 text-[1.75rem] tabular-nums">{n}</p>
              <p className="mt-1 text-xs leading-5 text-[color:var(--muted)]">{l}</p>
            </div>
          ))}
        </div>

        <p className="mt-6 flex flex-wrap items-center gap-x-5 gap-y-2 text-sm print:hidden">
          <a className="btn" href={proposal ? pdfProposal : pdfStandard} download>Download the report (PDF)</a>
          <a className="btn" href={csvPath} download>Download the register (CSV)</a>
        </p>

        <Part id="finding" title="What the evidence supports">
          <ul className="list-disc space-y-2 pl-5">
            <li><b className="text-[color:var(--text)]">Operators are easier to evidence than deals.</b> {EDU_COMPANIES.length} companies are listed with a source; only {EDU_FINANCINGS.length} funding records survived reading, and {EDU_FINANCINGS.filter((f) => f.grade === "Two sources").length} of them have two sources.</li>
            <li><b className="text-[color:var(--text)]">Disclosed capital is small.</b> The {EDU_COUNTED_RAISES} counted raises total ${EDU_TOTAL_COUNTED_M.toFixed(1)}M. A raise is counted only when the source states a USD figure and places the company in Nigeria. Tuteria ($2.6M) is shown but not counted, because no source read states a Nigerian location. A grant ceiling or a naira total is not converted or counted.</li>
            <li><b className="text-[color:var(--text)]">Expansion is mostly partnerships and accreditation,</b> not new campuses. {EDU_SIGNALS.length} signals were found, and several are self-published or rest on one outlet.</li>
            <li><b className="text-[color:var(--text)]">No target was forced.</b> The brief suggested 10 to 20 financings and 10 to 15 expansion signals. The public record supports fewer, so the counts above are what was found.</li>
          </ul>
        </Part>

        <Part id="companies" title={`Register 1: companies with Nigerian operations (${EDU_COMPANIES.length})`}>
          <p>A profile row says an organisation operates in Nigeria and where the source says so. It says nothing about financing. &quot;Direct&quot; means the source states Nigerian operations; &quot;Listed&quot; means it appears in a Nigerian roundup but the operating detail is thin. Several rows rely on reference sites or roundups, marked in the source column. The operator type separates venture-backed companies from non-profit school trusts, church-owned universities and publishers, which are not investable in the same way.</p>
          <Table heads={["Company", "Operator type", "Base", "Nigerian operations, as stated", "Source support", "Source"]} min={980}>
            {EDU_COMPANIES.map((c) => (
              <tr key={c.name}>
                {nameCell(c.name, c.what)}
                <td className="px-4 py-3 text-xs">{operatorOf(c)}</td>
                <td className="px-4 py-3 text-xs">{c.base}</td>
                <td className="max-w-72 px-4 py-3 text-xs leading-5">{c.evidence}</td>
                <td className="whitespace-nowrap px-4 py-3 text-xs">{c.grade}</td>
                <td className="px-4 py-3 text-xs"><Src href={c.source} label={c.publisher} /><p className="mt-1 text-[color:var(--dim)]">{c.kind}</p></td>
              </tr>
            ))}
          </Table>
          <SetAside items={EDU_COMPANIES_SET_ASIDE} />
          <p className="text-xs">Segments with no entries: vocational and technical providers, and large school groups outside Lagos. This is a gap in what was found, not evidence that none exist.</p>
        </Part>

        <Part id="financings" title={`Register 2: financing transactions (${EDU_FINANCINGS.length})`}>
          <p>A financing is a company receiving capital, stated in a published source. Grants are shown but never added to equity totals. &quot;Weak&quot; means one roundup or organiser source with gaps in the facts.</p>
          <Table heads={["Date", "Company", "Type", "As reported", "Counted", "Funders", "Evidence", "Source"]} min={1040}>
            {EDU_FINANCINGS.map((f) => (
              <tr key={f.company}>
                <td className="whitespace-nowrap px-4 py-3 font-mono text-xs">{f.date}</td>
                {nameCell(f.company, f.funds)}
                <td className="px-4 py-3 text-xs">{f.type}</td>
                <td className="px-4 py-3 text-xs">{f.reported}</td>
                <td className="whitespace-nowrap px-4 py-3 font-mono text-xs">{f.countedM ? `$${f.countedM}M` : "Not counted"}</td>
                <td className="px-4 py-3 text-xs">{f.investors}</td>
                <td className="max-w-56 px-4 py-3 text-xs leading-5"><b className="text-[color:var(--text)]">{f.grade}.</b> {f.note}</td>
                <td className="px-4 py-3 text-xs"><Src href={f.source} label={f.publisher} />{f.second && <><br /><Src href={f.second} label="Second source" /></>}</td>
              </tr>
            ))}
          </Table>
          <SetAside items={EDU_FINANCINGS_SET_ASIDE} />
          <p className="text-xs">These searches found no qualifying DFI investment, debt facility or acquisition of a Nigerian education company in the window. That is a search result, not proof that none exists. Investor and capital-provider mapping is limited to the names above.</p>
        </Part>

        <Part id="signals" title={`Register 3: expansion signals (${EDU_SIGNALS.length})`}>
          <p>A signal is a dated event that is not itself a financing: a partnership, a market entry, a programme launch or a regulatory approval. An MOU is a statement of intent, not a delivered result.</p>
          <Table heads={["Date (event or publication)", "Organisation", "Type", "Event", "Counterparty and place", "Source"]} min={980}>
            {EDU_SIGNALS.map((s, i) => (
              <tr key={`${s.org}-${i}`}>
                <td className="whitespace-nowrap px-4 py-3 font-mono text-xs">{s.date}</td>
                {nameCell(s.org, s.note)}
                <td className="px-4 py-3 text-xs">{s.type}</td>
                <td className="max-w-72 px-4 py-3 text-xs leading-5">{s.what}</td>
                <td className="px-4 py-3 text-xs">{s.counterparty}<p className="mt-1 text-[color:var(--dim)]">{s.where}</p></td>
                <td className="px-4 py-3 text-xs"><Src href={s.source} label={s.publisher} /><p className="mt-1 text-[color:var(--dim)]">{s.kind}</p></td>
              </tr>
            ))}
          </Table>
          <SetAside items={EDU_SIGNALS_SET_ASIDE} />
        </Part>

        <Part id="schools" title={`Who owns and runs Lagos private schools (${SCHOOL_BENCHMARK.length} operators)`}>
          <p>
            Ownership form decides who can put capital into a school operator. This table compares the private school operators in the
            register by the ownership and governance form their pages state, how far a second page confirms it, and the fees reported.
            Ten operators come from one Nairametrics article on the most expensive private secondary schools in Lagos (29 May 2025);
            one more comes from its own site. It is a sample of well-known schools, not Lagos as a whole.
          </p>
          <ul className="list-disc space-y-2 pl-5">
            {(["Non-profit trust or association", "Family or individual owner", "Founder-led company, ownership form not stated", "Investor-owned group"] as const).map((form) => (
              <li key={form}><b className="text-[color:var(--text)]">{SCHOOL_BENCHMARK.filter((s) => s.form === form).length} of {SCHOOL_BENCHMARK.length}:</b> {form.toLowerCase().replace(", ownership form not stated", " (ownership form not stated)")}.</li>
            ))}
            <li>Governance is confirmed on the school&apos;s own site for {SCHOOL_BENCHMARK.filter((s) => s.support === "Confirmed on own site").length} operator and partly confirmed for {SCHOOL_BENCHMARK.filter((s) => s.support === "Partly confirmed").length} more; the rest rely on one source.</li>
            <li>A company limited by guarantee without share capital, as one school is described, has no shares to sell, and trusts and associations may offer no equity route either. We give no legal view; this is what the pages say.</li>
          </ul>
          <Table heads={["School", "Ownership as described", "Governance as stated", "Established and campuses", "Reported fees (naira)", "Source support", "Source"]} min={1180}>
            {SCHOOL_BENCHMARK.map((s) => (
              <tr key={s.school}>
                {nameCell(s.school, s.note)}
                <td className="px-4 py-3 text-xs">{s.form}</td>
                <td className="max-w-72 px-4 py-3 text-xs leading-5">{s.governance}</td>
                <td className="max-w-56 px-4 py-3 text-xs leading-5">{s.established}</td>
                <td className="max-w-48 px-4 py-3 text-xs leading-5">{s.fees}</td>
                <td className="px-4 py-3 text-xs">{s.support}</td>
                <td className="px-4 py-3 text-xs"><Src href={s.source} label={s.publisher} /></td>
              </tr>
            ))}
          </Table>
          <p className="text-xs">Fees are quoted as published, per session or per year and for different grades, so they are not directly comparable. Schools whose pages state no ownership form, including Lekki-area schools such as Whitesands and Day Waterman, were left out rather than guessed.</p>
        </Part>

        <Part id="database" title="What the Deal Intelligence database held">
          <p>{EDU_DATABASE_FINDINGS.text}</p>
          <p className="text-xs">Database snapshot: {EDU_DATABASE_FINDINGS.snapshot}. The prior version of this report covered only the Codar record and one excluded student-loan payout.</p>
        </Part>

        {proposal ? (
          <Part id="proposal" title="A proposed Opes Venit and Deal Intelligence pilot">
            <ol className="list-decimal space-y-2 pl-5">
              <li><b className="text-[color:var(--text)]">Agree the segments.</b> Choose the parts of education that matter: school operators, learning technology, skills training, education finance.</li>
              <li><b className="text-[color:var(--text)]">Deepen the register.</b> Target 25 to 40 verified companies, every qualifying financing, and expansion signals, each with source, date, source label and exclusion reason.</li>
              <li><b className="text-[color:var(--text)]">Map capital providers</b> where the public record names them, and say where it does not.</li>
              <li><b className="text-[color:var(--text)]">Review a pilot edition together,</b> using public sources only. No confidential portfolio data is needed.</li>
            </ol>
            <p>No funding commitment, endorsement or partnership is assumed.</p>
          </Part>
        ) : (
          <Part id="next-step" title="A practical next step">
            <p>A fuller register needs primary sources for the weakest rows, the pages that could not be read in this review checked by hand, and a second source for every financing.</p>
          </Part>
        )}

        <Part id="method" title="Method and limitations">
          <ul className="list-disc space-y-2 pl-5">
            <li>Sources were found by web search and each cited page was read in full on {EDU_READ_DATE}. Pages that could not be read in full were not used as evidence, and no mirror copies were used.</li>
            <li>Most sources are press, roundups or reference sites. Few are company or investor releases, and the source-support column says which. A second, independent read of the key rows on 21 December 2026 corrected several entries (Tuteria, Codar, JADA, SchoolTry, Decagon, Educare). Every company, financing and signal row was then re-read against its cited page. The re-reads narrowed many claims to what the page states (for example bases that were inferred, not stated), changed Codar&apos;s instrument to a mix of equity and debt, relabelled signal dates as publication dates where the event date is not given, and showed that JADA&apos;s raise predates the window, so it is no longer counted.</li>
            <li>A company profile, a financing and an expansion signal are never added together. Only raises with a stated USD figure and a stated Nigerian location are counted; the instrument is not always stated or is mixed, which the type column shows, so the counted total is funding of all kinds, not equity alone.</li>
            <li>This is a sample of public information, not a census or an estimate of education spending or investment in Nigeria.</li>
          </ul>
        </Part>

        <section className="border-t hairline pt-8">
          <p className="text-xs leading-5 text-[color:var(--dim)]">
            Citation: Deal Intelligence (2026). {REPORT_TITLE}, Version 2, prepared 21 December 2026.
            {proposal && " Proposal status: for discussion only; not reviewed or endorsed by Opes Venit."}
          </p>
        </section>
      </Container>
    </PublicPage>
  );
}
