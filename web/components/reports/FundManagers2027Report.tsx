import type { ReactNode } from "react";
import { PublicPage } from "../PublicPage";
import { Container } from "../primitives";
import {
  FUND_MANAGER_DATABASE_SCREEN,
  FUND_MANAGER_DEAL_SOURCES,
  FUND_MANAGER_EXAMPLES,
  FUND_MANAGER_EXTERNAL_SOURCES,
} from "../../lib/fund-managers-2027-data";

export const REPORT_TITLE = "The capital is back. The easy money isn't: Africa's fund managers in 2027";
export const REPORT_DESCRIPTION =
  "An evidence-led 2027 outlook for African venture, private-equity, private-credit and impact fund managers, using the Deal Intelligence fund-raise database and AVCA research.";

const PATH = "/reports/africa-fund-managers-2027";
const CONTACT_HREF = "/contact?topic=data#form";
const SCREEN = FUND_MANAGER_DATABASE_SCREEN;

const money = (usdM: number) => `$${usdM.toLocaleString("en-US", { maximumFractionDigits: 1 })}m`;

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

function Table({ head, rows }: { head: string[]; rows: ReactNode[][] }) {
  return (
    <div className="overflow-x-auto rounded-xl border hairline">
      <table className="block w-full border-collapse text-left text-sm md:table md:min-w-[820px] md:table-fixed print:table print:w-full print:min-w-0 print:table-fixed print:text-[8pt]">
        <colgroup className="hidden md:table-column-group print:table-column-group">
          <col className="w-[19%]" />
          <col className="w-[14%]" />
          <col className="w-[18%]" />
          <col className="w-[28%]" />
          <col className="w-[21%]" />
        </colgroup>
        <thead className="hidden md:table-header-group print:table-header-group">
          <tr className="border-b hairline text-[0.68rem] uppercase tracking-[0.12em] text-[color:var(--dim)]">
            {head.map((h) => <th key={h} className="px-4 py-3 font-medium">{h}</th>)}
          </tr>
        </thead>
        <tbody className="block md:table-row-group print:table-row-group">
          {rows.map((row, i) => (
            <tr key={i} className="mb-3 block rounded-lg border hairline p-3 last:mb-0 md:mb-0 md:table-row md:rounded-none md:border-0 md:p-0 print:mb-0 print:table-row print:rounded-none print:border-0 print:p-0 print:break-inside-avoid">
              {row.map((cell, j) => (
                <td key={j} className={`grid grid-cols-[7rem_minmax(0,1fr)] gap-3 border-b hairline py-2 last:border-b-0 md:table-cell md:border-b md:px-3 md:py-3 print:table-cell print:px-2 print:py-2 ${i === rows.length - 1 ? "md:border-b-0" : ""}`}>
                  <span className="text-[0.68rem] font-medium uppercase tracking-wide text-[color:var(--dim)] md:hidden print:hidden">{head[j]}</span>
                  <span className="min-w-0 break-words [overflow-wrap:anywhere] print:block">{cell}</span>
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

const STRATEGIES = [
  "Venture / growth",
  "Private equity / growth",
  "Private credit",
  "Climate / impact",
  "Impact / specialist",
] as const;

export function FundManagers2027Report() {
  return (
    <PublicPage>
      <Container className="max-w-4xl pb-24 pt-16 sm:pt-24">
        <p className="eyebrow">Deal Intelligence research report</p>
        <h1 className="h2 mt-5 !text-[clamp(1.9rem,1.2rem+2.6vw,3rem)]">{REPORT_TITLE}</h1>
        <dl className="mt-6 grid gap-x-8 gap-y-2 text-sm sm:grid-cols-2">
          <div className="flex gap-2"><dt className="text-[color:var(--dim)]">Author</dt><dd>Deal Intelligence research</dd></div>
          <div className="flex gap-2"><dt className="text-[color:var(--dim)]">Publication history</dt><dd>19 December 2026, version 1; revised 19 December 2026, version 2; revised 20 December 2026, version 3</dd></div>
          <div className="flex gap-2"><dt className="text-[color:var(--dim)]">Coverage</dt><dd>Africa-focused fund managers; 2026 evidence and 2027 outlook</dd></div>
          <div className="flex gap-2"><dt className="text-[color:var(--dim)]">Access</dt><dd>Free to read, no account needed</dd></div>
        </dl>

        <p className="mt-6 flex flex-wrap items-center gap-x-5 gap-y-2 text-sm print:hidden">
          <a className="btn" href="/reports/africa-fund-managers-2027-v3.pdf" download>Download the revised report PDF</a>
          <a className="btn" href="/reports/africa-fund-managers-2027-v3.csv" download>Download the revised 22-record register</a>
        </p>
        <p className="mt-2 text-xs text-[color:var(--dim)]">
          Version 3 aligns dates and currency presentation to linked evidence and clarifies source depth. <a className="text-verified hover:underline" href="/reports/africa-fund-managers-2027-v2.pdf">Version 2 PDF</a> and <a className="text-verified hover:underline" href="/reports/africa-fund-managers-2027-v2.csv">register</a>, plus the <a className="text-verified hover:underline" href="/reports/africa-fund-managers-2027-v1.pdf">Version 1 PDF</a> and <a className="text-verified hover:underline" href="/reports/africa-fund-managers-2027-v1.csv">register</a>, remain available.
        </p>

        <p className="lede mt-8 max-w-3xl">
          Africa’s fund managers enter 2027 with a better fundraising tape than the deployment headlines suggest. The strongest signal is not a broad return to easy capital: it is that LP appetite is reopening selectively, while manager credibility, liquidity and fund size still separate vehicles that close from those that keep fundraising.
        </p>
        <p className="mt-4 max-w-3xl text-sm leading-6 text-[color:var(--muted)]">
          AVCA reported $2.1bn of final-close fundraising across 16 funds in Q1–Q3 2026, up 40% year on year; funds sized $100m–$250m accounted for 56% of the value. At the same time, AVCA’s Q3 venture update described the weakest YTD deal volume since 2020, with four large transactions driving about two-thirds of venture funding. Fundraising strength is real, but it is not evidence that capital is being deployed broadly or that every strategy is back in favour.
        </p>
        <div className="mt-8 grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
          <Stat value="$2.1bn" label="Q1–Q3 2026 final closes; AVCA, all private-capital strategies" />
          <Stat value="16" label="fund closes in that period, a record in AVCA's series" />
          <Stat value="88" label="raw 2026 fund-raise records in our database screen; not unique funds" />
          <Stat value="87%" label="of surveyed LPs expect to maintain or raise allocations over three years" />
        </div>
        <ul className="mt-6 list-disc space-y-2 pl-5 text-sm leading-6">
          <li><b className="text-[color:var(--text)]">The market is two-speed.</b> Capital raising rebounded, but the deal count did not. LPs are underwriting manager execution and distribution paths, not just the size of the opportunity.</li>
          <li><b className="text-[color:var(--text)]">The middle is investable.</b> AVCA’s 2026 fundraise data points to more $100m–$250m funds and faster closes, a useful lane between small first-time vehicles and very large pan-African targets.</li>
          <li><b className="text-[color:var(--text)]">Strategies are diverging.</b> Private credit, climate and infrastructure have specific capital needs and revenue models. A label alone is not a thesis: managers still need to demonstrate risk pricing, investable pipelines and credible exits or repayment.</li>
        </ul>
        <p className="mt-4 text-xs text-[color:var(--dim)]">
          This is a market outlook, not an investment recommendation, forecast of returns, or ranking of managers.
        </p>

        <nav aria-label="Report contents" className="mt-8 rounded-xl border hairline p-5 text-sm">
          <p className="font-medium text-[color:var(--text)]">In this report</p>
          <ul className="mt-3 flex flex-wrap gap-x-5 gap-y-2">
            {[
              ["signal", "What changed"],
              ["managers", "2026 manager examples"],
              ["outlook", "2027 outlook"],
              ["lp", "The LP test"],
              ["method", "Evidence and limits"],
              ["sources", "External sources"],
            ].map(([id, label]) => <li key={id}><a className="text-verified hover:underline" href={`#${id}`}>{label}</a></li>)}
          </ul>
        </nav>

        <Part id="signal" title="What changed: fundraising improved faster than deployment">
          <p>
            The full-year 2025 baseline was a difficult fundraising year. AVCA recorded $2.7bn raised across 16 funds, a 34% decline in value; development finance institutions anchored 64% of commitments and African investors accounted for 21%. Its separate 2025 venture report found six venture funds closed $107m, with first-time managers reaching a record share.
          </p>
          <p>
            The 2026 picture improved. Across private capital, Q1–Q3 final-close fundraising reached $2.1bn, up 40% year on year. In venture, AVCA said H1 final and interim closes totalled $558m, compared with $107m in 2025 full-year final closes. These are not like-for-like periods or close types, so the comparison is directional only. AVCA’s Q3 venture update reported 271 deals YTD and $2.6bn invested, but four megadeals represented roughly two-thirds of the value. The different figures cover different periods and asset-class definitions; they should not be combined.
          </p>
          <div className="rounded-xl border hairline border-l-2 bg-[color:var(--panel)] p-4">
            <p className="font-medium text-[color:var(--text)]">Read-through for 2027</p>
            <p className="mt-2">More money reached closes, but a small number of large deals still drove deployment. Expect the LP conversation to focus on fund-level track record, portfolio cash flows and how a manager will deploy without relying on a few mega-rounds.</p>
          </div>
        </Part>

        <Part id="managers" title="2026 manager examples from the deal database">
          <p>
            The table is a cross-section of reported 2026 closes across venture, growth, buyout, credit and climate strategies. It highlights the variety of fund propositions, not the market’s largest managers. Amounts are reported fund-size, close or available-capital figures; where commitments, co-investment or guarantees differ, the distinction is stated. None should be read as cash already received or capital deployed.
          </p>
          <p className="text-xs text-[color:var(--dim)]">
            “Listed source entries” is the count attached to the database record, not a count of independent confirmations. Open each record for the underlying coverage. LP names are included only where identified in the linked record or the manager/investor announcement.
          </p>
          {STRATEGIES.map((strategy) => {
            const rows = FUND_MANAGER_EXAMPLES.filter((example) => example.strategy === strategy);
            return (
              <div key={strategy} className="space-y-3">
                <h3 className="h3 pt-3 text-[color:var(--text)]">{strategy}</h3>
                <Table
                  head={["Manager / vehicle", "Reported event", "Reported size", "LP / structure notes", "Evidence"]}
                  rows={rows.map((example) => [
                    <span key={example.id}><b className="text-[color:var(--text)]">{example.manager}</b><br />{example.fund}</span>,
                    `${example.event} · ${example.announced}`,
                    <span key={`${example.id}-amount`}>
                      {example.amountLabel ?? (example.originalAmount ? (
                        <>
                          <b className="text-[color:var(--text)]">{example.originalAmount}</b>
                          <span className="mt-1 block text-xs text-[color:var(--dim)]">≈ {money(example.usdM)} database USD equivalent</span>
                        </>
                      ) : money(example.usdM))}
                      {example.recordNote && <span className="mt-1 block text-xs text-[color:var(--dim)]">{example.recordNote}</span>}
                    </span>,
                    example.lpDisclosure,
                    <a key={`${example.id}-link`} className="text-verified hover:underline" href={`https://deal-intelligence.app/deals/${example.id}`} target="_blank" rel="noopener noreferrer">
                      Open record · {example.outletCount} listed source {example.outletCount === 1 ? "entry" : "entries"}
                    </a>,
                  ])}
                />
              </div>
            );
          })}
          <p>
            This list is intentionally not totalled. A fund can appear more than once in the raw feed, a record’s amount may describe a commitment or a fund target rather than money raised, and a close can be reported in multiple outlets carrying the same release. The evidence register preserves the deal-record link so readers can inspect and challenge each classification.
          </p>
        </Part>

        <Part id="outlook" title="2027 outlook: four manager propositions with a case to make">
          <ol className="list-decimal space-y-3 pl-5">
            <li><b className="text-[color:var(--text)]">Mid-market managers with a clear deployment lane.</b> The $100m–$250m close band performed strongly in AVCA’s 2026 Q1–Q3 data. Managers targeting it should show a narrow, repeatable sourcing edge and a pace that fits the fund’s life, rather than a continent-wide mandate without a pipeline.</li>
            <li><b className="text-[color:var(--text)]">Credit managers that price repayment, not just demand.</b> Venture debt made up 74 African deals and $1.8bn in 2025, and AVCA recorded a 2026 YTD high in venture-debt transactions. The opportunity is meaningful, but currency mismatch, borrower cash flows, security and collections need to be explicit in the underwriting case.</li>
            <li><b className="text-[color:var(--text)]">Climate and real-economy specialists with patient capital.</b> Climate-related ventures received $1.5bn, or 40% of African venture deal value, in 2025. Energy, agriculture and infrastructure strategies may fit longer-duration capital better than a conventional venture structure; managers should distinguish committed capital from project pipeline and deployed capital.</li>
            <li><b className="text-[color:var(--text)]">New managers that convert promise into LP-grade evidence.</b> AVCA’s 2025 venture report noted record first-time-manager share, but small initial funds are not proof of durable follow-on fundraising. A first-time GP needs a verifiable team track record, clear attribution, institutional controls and an achievable first-close plan.</li>
          </ol>
          <p>
            These are hypotheses informed by the latest available data, not predictions. Liquidity is still a constraint: in AVCA’s 2026 investor survey, 27% of LPs expected to slow commitments in that year, while 87% expected to maintain or increase allocations over the following three years. The medium-term allocation intention is positive; near-term commitment pace is not guaranteed.
          </p>
        </Part>

        <Part id="lp" title="The LP test: capital is local, but not yet deep enough">
          <p>
            Africa-origin commitments matter. AVCA found African investors represented 21% of 2025 private-capital fundraising and one-third of active venture participants for a second consecutive year. DPI’s Nclude close is a reported $112m example, but we have not independently verified its LP-origin breakdown. Nclude’s mandate also spans Africa and the Middle East, so it is not an Africa-only vehicle.
          </p>
          <p>
            Domestic institutional capital remains a development opportunity, not an already solved funding gap. AVCA’s Ghana pension study put 2024 private pension assets at GHS86.4bn ($5.9bn), with just 0.5% of AUM in private-capital classes. It found 33% of pension funds were seeking their first private-capital allocation. These are Ghana-specific findings and should not be generalized to all African LPs.
          </p>
          <p>
            For managers, local LP participation can improve market insight and alignment, but often requires local-currency vehicles, regulatory clarity, trustee education and reporting that fits domestic mandates. International DFI anchor capital remains important; the strongest 2027 fundraises are likely to show how it mobilizes, rather than substitutes for, commercial and African institutional LPs.
          </p>
          <p>
            Governance and team composition are also part of a manager’s product. AVCA’s gender study found women were 38% of investment teams and 33% of investment committees, but only 7% of portfolio companies were female-founded. LP diligence should examine who has investment authority and how stated diversity goals translate into allocations.
          </p>
        </Part>

        <Part id="method" title="What the database shows — and what it does not">
          <div className="grid gap-3 sm:grid-cols-2">
            <Stat value={`${SCREEN.records}`} label={`raw records tagged fund_raise, announced ${SCREEN.since} to ${SCREEN.until}`} />
            <Stat value={`${SCREEN.completedStage} / ${SCREEN.announcedStage} / ${SCREEN.rumouredStage}`} label="database stage marked completed / announced / rumoured" />
            <Stat value={`${SCREEN.withAmount}`} label="records with a reported USD amount" />
            <Stat value={`${SCREEN.singleSource} / ${SCREEN.multipleSources}`} label="single-source / multi-outlet labels; outlet independence not assessed" />
          </div>
          <ul className="list-disc space-y-2 pl-5">
            <li><b className="text-[color:var(--text)]">Raw screen, not a census.</b> The 88 rows are the database’s 2026 records tagged as fund raises on the snapshot date. They are not 88 unique managers or funds, and 2025 versus 2026 record counts are not a market-growth comparison.</li>
            <li><b className="text-[color:var(--text)]">No aggregate of raw amounts.</b> Duplicate names, repeated close stages, commitments, targets, non-African activity and company financing misclassified as fund raising appear in the raw feed. Adding those amounts would produce a misleading total.</li>
            <li><b className="text-[color:var(--text)]">Selected register.</b> The 22 examples above were selected for an African mandate and a named fund or vehicle with a reported fundraising event. They are illustrative, not exhaustive. One of the database’s two $80m GenEm records is shown; the record does not establish that each source is independent.</li>
            <li><b className="text-[color:var(--text)]">Version 2 row-level corrections.</b> Close stage, vehicle names, amount composition and investor attribution were reconciled against the linked record coverage and cited manager/investor announcements. The AHL row now uses the database’s separate second-close record. The raw 88-record screen and its stage counts remain the original snapshot; the Nclude LP-origin percentage is omitted pending source and denominator verification.</li>
            <li><b className="text-[color:var(--text)]">Currency conversion.</b> Saviu is shown at its reported €40m, with the database’s $43.6m equivalent secondary; Edge Growth is shown at its reported R350m, with the database’s $21.9m equivalent secondary. The conversion dates and rates were not retained, so these USD equivalents should not be treated as independently recalculated. Aqua-Spark Africa is shown in its reported €42.3m currency; its USD equivalent is likewise omitted because the conversion basis was not retained.</li>
            <li><b className="text-[color:var(--text)]">Uneven source depth.</b> AHL’s $45.5m second-close figure has one listed source entry in its linked database record and is not independently corroborated. The source-entry count is not a measure of independence; First Circle Capital’s 35 entries also may include repeated coverage rather than 35 independent confirmations.</li>
            <li><b className="text-[color:var(--text)]">“Completed” is a database tag.</b> It describes the record’s extracted stage, not a legal review of fund documents. A reported close does not prove that all capital is committed, called, received or invested.</li>
            <li><b className="text-[color:var(--text)]">Amounts are not comparable fund performance.</b> First, interim and final closes are shown as reported. The report does not standardize target sizes, currencies, fund vintages, AUM, capital called, DPI, TVPI or net IRR.</li>
            <li><b className="text-[color:var(--text)]">External figures use each publisher’s definitions.</b> AVCA’s annual private-capital, venture and quarterly data series have different asset-class scope and reporting windows. We quote them separately and do not add them together.</li>
            <li><b className="text-[color:var(--text)]">Coverage is public disclosure.</b> Private or unannounced closes, undisclosed LPs and quiet commitments are absent. Better public visibility does not mean greater underlying activity.</li>
          </ul>
          <p>
            The broader extraction and source methodology is described in the <a className="text-verified hover:underline" href="/methodology">platform methodology</a>. The CSV contains each selected record’s live record link.
          </p>
        </Part>

        <Part id="sources" title="External sources">
          <h3 className="h3 pt-2 text-[color:var(--text)]">Market research</h3>
          <ul className="space-y-3">
            {FUND_MANAGER_EXTERNAL_SOURCES.map((source) => (
              <li key={source.url}>
                <a className="text-verified hover:underline" href={source.url} target="_blank" rel="noopener noreferrer">
                  {source.publisher}: {source.title}
                </a>
                <span className="block text-xs text-[color:var(--dim)]">{source.note}</span>
              </li>
            ))}
          </ul>
          <h3 className="h3 pt-4 text-[color:var(--text)]">Fund-level announcements and coverage</h3>
          <p className="text-sm">
            These are non-AVCA sources attached to the cited Deal Intelligence records. Each link opens the evidence record, where the source entry links onward to its publisher. They include manager, investor and specialist-finance reporting; outlet counts are not treated as independent confirmations.
          </p>
          <ul className="space-y-3">
            {FUND_MANAGER_DEAL_SOURCES.map((source) => (
              <li key={source.id}>
                <a className="text-verified hover:underline" href={`https://deal-intelligence.app/deals/${source.id}`} target="_blank" rel="noopener noreferrer">
                  {source.publisher}: {source.title}
                </a>
                <span className="block text-xs text-[color:var(--dim)]">{source.note}</span>
              </li>
            ))}
          </ul>
          <p className="text-xs text-[color:var(--dim)]">Accessed 19 December 2026. Findings are summarized in our own words; see each publisher for its definitions and full methodology.</p>
        </Part>

        <section className="border-t hairline pt-10">
          <h2 className="h3 text-[1.375rem]">Corrections and follow-up</h2>
          <p className="mt-4 max-w-2xl text-[0.9375rem] leading-relaxed text-[color:var(--muted)]">
            If you manage a fund or allocate to African private capital and spot a missing close, incorrect LP attribution or a duplicate, send us the record and source. Corrections can change the live database; the published register remains a dated snapshot.
          </p>
          <div className="mt-6">
            <a href={CONTACT_HREF} className="btn btn-primary">Send a data correction</a>
          </div>
          <p className="mt-8 text-xs leading-5 text-[color:var(--dim)]">
            Suggested citation: Deal Intelligence (2026). {REPORT_TITLE}. Research report, version 2 (revised 19 December 2026; first published 19 December 2026). deal-intelligence.app{PATH}
          </p>
        </section>
      </Container>
    </PublicPage>
  );
}
