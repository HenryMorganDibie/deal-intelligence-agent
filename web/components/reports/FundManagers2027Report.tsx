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
  "An evidence-led 2027 outlook for African fund managers, including fundraising sequences tailored to different manager types and a map of documented capital channels, not confirmed open calls.";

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
          <div className="flex gap-2"><dt className="text-[color:var(--dim)]">Publication history</dt><dd>19 December 2026, version 1; revised 19 December 2026, version 2; revised 20 December 2026, versions 3–5</dd></div>
          <div className="flex gap-2"><dt className="text-[color:var(--dim)]">Coverage</dt><dd>Africa-focused fund managers; 2026 evidence and 2027 outlook</dd></div>
          <div className="flex gap-2"><dt className="text-[color:var(--dim)]">Access</dt><dd>Free to read, no account needed</dd></div>
        </dl>

        <p className="mt-6 flex flex-wrap items-center gap-x-5 gap-y-2 text-sm print:hidden">
          <a className="btn" href="/reports/africa-fund-managers-2027-v5.pdf" download>Download the revised report PDF</a>
          <a className="btn" href="/reports/africa-fund-managers-2027-v5.csv" download>Download the revised 22-record register</a>
        </p>
        <p className="mt-2 text-xs text-[color:var(--dim)]">
          Version 5 clarifies DGGF and EIB eligibility and distinguishes documented capital channels from verified open calls. Versions <a className="text-verified hover:underline" href="/reports/africa-fund-managers-2027-v4.pdf">4 PDF</a> and <a className="text-verified hover:underline" href="/reports/africa-fund-managers-2027-v4.csv">register</a>, <a className="text-verified hover:underline" href="/reports/africa-fund-managers-2027-v3.pdf">3 PDF</a> and <a className="text-verified hover:underline" href="/reports/africa-fund-managers-2027-v3.csv">register</a>, <a className="text-verified hover:underline" href="/reports/africa-fund-managers-2027-v2.pdf">2 PDF</a> and <a className="text-verified hover:underline" href="/reports/africa-fund-managers-2027-v2.csv">register</a>, plus <a className="text-verified hover:underline" href="/reports/africa-fund-managers-2027-v1.pdf">Version 1 PDF</a> and <a className="text-verified hover:underline" href="/reports/africa-fund-managers-2027-v1.csv">register</a>, remain available.
        </p>
        <p className="mt-3 max-w-3xl rounded-lg border hairline p-3 text-sm text-[color:var(--muted)]">
          This report maps documented capital channels and historical LP participation. It is not a verified list of institutions currently accepting 2027 applications or fund proposals; confirm any live opportunity directly with the institution.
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
              ["capital-map", "Where to raise in 2027"],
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

        <Part id="capital-map" title="Where an African fund manager can actually raise in 2027">
          <p>
            There is no single “Africa LP market” and no public list of commitments any manager can simply apply for. A realistic raise is built by matching a particular fund, geography, ticket size, return profile and impact mandate to investors that have previously backed comparable vehicles. The routes below are evidenced by disclosed fundraising or published investor criteria; they are not claims that any named institution has an open 2027 allocation.
          </p>
          <div className="rounded-xl border hairline border-l-2 bg-[color:var(--panel)] p-4">
            <p className="font-medium text-[color:var(--text)]">The short answer</p>
            <p className="mt-2">
              Start with a credible anchor from a development finance institution or specialist fund investor; build a local institutional tranche where regulation and mandate allow; then use that proof point to approach larger commercial and international LPs. For climate, agriculture, credit and other impact strategies, add only the catalytic or concessional capital the structure genuinely needs. This is a sequencing strategy, not a guarantee of capital.
            </p>
          </div>
          <p>
            The market evidence supports that order. DFIs supplied 64% of 2025 African private-capital commitments, while African investors represented 21%. In Q1–Q3 2026, AVCA recorded $2.1bn of final closes across 16 funds; $100m–$250m funds accounted for 56% of the value. Yet the 2026 investor survey found 27% expected to slow commitments that year, even as 87% expected to maintain or increase allocations over three years. The opportunity is real but selective: allocation intentions are not signed commitments, and a market-wide rebound does not make an individual fund fundable.
          </p>

          <h3 className="h3 pt-3 text-[color:var(--text)]">1. Development finance institutions: the most evidenced anchor route</h3>
          <p>
            For a fund with a clear African mandate, development finance institutions (DFIs) and bilateral investment institutions are the first institutional map to build. Disclosed examples in this report name IFC, EIB, EBRD, AfDB, Proparco, British International Investment, Norfund, Swedfund, COFIDES, FSD Africa, KfW, DEG, Bpifrance and the Dutch Good Growth Fund across venture, growth, private credit, climate and agriculture vehicles. These are examples of prior participation, not a list of open calls or a promise that every institution backs every strategy.
          </p>
          <p>
            The <a className="text-verified hover:underline" href="https://www.eib.org/en/products/equity/investment-funds" target="_blank" rel="noopener noreferrer">EIB’s published fund criteria</a> make the route more concrete: its SME and mid-cap products include growth, venture, microfinance, social-impact and selective debt funds; the EIB will not hold the largest commitment in a fund and does not invest in open-ended SME and mid-cap funds. Its published typical fund-investment range is €5m–€100m for those products; it describes commitments of 10%–20% of fund size, capped at 25%. For infrastructure, the published typical range is €25m–€60m and can reach €200m under conditions; open-ended infrastructure vehicles require a predetermined EIB exit route.
          </p>
          <p>
            These figures are product parameters, not automatic eligibility for every African-domiciled fund. Before treating the EIB as a prospective LP, confirm the applicable product’s <a className="text-verified hover:underline" href="https://www.eib.org/en/products/pricing-and-other-terms.htm" target="_blank" rel="noopener noreferrer">geographic eligibility and terms</a>, including eligible country, fund and manager domicile, investment mandate, currency, fund structure and tenor. The EIB’s published criteria refer to regions where it operates; a fund’s African focus alone does not establish that it qualifies.
          </p>
          <p>
            The raise should say exactly what the DFI anchor unlocks: a first close, a country or sector risk-sharing role, additional LP confidence, or a separately documented guarantee or technical-assistance package. Build a tailored case around development impact, commercial discipline, additionality, governance, environmental and social safeguards, AML/KYC, tax and fund terms. A DFI may require lengthy diligence and may not move quickly enough to be the only first-close plan. Approach the relevant fund-investment team with the strategy, target and minimum close, pipeline, attributable track record, proposed structure and a clear co-investor plan—not a generic “Africa opportunity” deck.
          </p>
          <p>
            For a GP seeking an LP commitment, start with DGGF Track 2’s <a className="text-verified hover:underline" href="https://english.dggf.nl/finance-opportunities/financing-local-smes/quickscan/quickscan-investment-fund-local-smes" target="_blank" rel="noopener noreferrer">intermediary investment-fund pathway and Quickscan</a>. DGGF invests in eligible intermediary funds—which then finance local SMEs in DGGF countries—not directly in the SMEs. Check the programme’s country and fund criteria before treating it as a fit.
          </p>
          <p>
            Keep the other Track 2 facilities separate. <a className="text-verified hover:underline" href="https://www.dggf.nl/financieringsmogelijkheden/financieren-lokaal-mkb/seed-capital--business-development" target="_blank" rel="noopener noreferrer">Seed Capital &amp; Business Development</a> supports early-stage SME-finance initiatives that may be too young, small or risky for the DGGF investment portfolio, as well as specific ecosystem-development activity; it is not the ordinary intermediary-fund LP route. Technical assistance and business-development support are for DGGF investment clients to strengthen capacity, operations or SME ecosystems and require an existing or developing DGGF investment relationship. They are not standalone GP fundraising capital or a general-purpose TA grant. Check the applicable facility’s current eligibility directly.
          </p>

          <h3 className="h3 pt-3 text-[color:var(--text)]">2. African pensions, insurers and other domestic institutions: build a local tranche</h3>
          <p>
            Local pension schemes, insurers, provident funds, development banks and sovereign or public investment institutions are real targets, but they are country-specific buyers with their own rules—not one pan-African pool. AVCA’s Ghana study illustrates both the opportunity and the friction: private-capital classes accounted for 0.5% of pension AUM in 2024, and 33% of surveyed pension funds were seeking their first private-capital allocation. That is evidence of interest in Ghana, not proof that those assets are available to a particular GP or that the same allocation room exists in another country.
          </p>
          <p>
            Evidence of domestic participation is already visible in disclosed fund closes. AVCA says African investors were 21% of 2025 private-capital commitments and one-third of active venture participants. The linked SA-H2 Fund record identifies South Africa’s PIC, Sanlam Life and IDC among the named investors; the APM Morocco close distinguishes fund commitments from a separate co-investment. These examples show where domestic institutional capital has participated and why a manager must distinguish an LP commitment from project or company co-investment.
          </p>
          <p>
            To reach this pool, start with the actual investment committee, trustee, investment consultant or fund-of-funds platform in the fund’s domicile and target markets. Establish the legal route and permissible asset class first. Then offer a vehicle, feeder or share class that fits local currency, ticket-size, liquidity, reporting and governance requirements; show how FX risk and repatriation work; and make capital calls, valuation, fees, conflicts and exits legible to a first-time private-capital allocator. A local anchor can improve credibility and alignment, but forcing a domestic allocation into a mismatched currency or structure can make the fund less investable.
          </p>

          <h3 className="h3 pt-3 text-[color:var(--text)]">3. Regional and specialist fund platforms: use the intermediary layer</h3>
          <p>
            Smaller and first-time managers may find it more realistic to reach an institutional mandate through a regional fund platform, a specialist fund-of-funds investor, or a DFI-backed intermediary than to win a large direct ticket from a global pension. These institutions can aggregate smaller funds, provide an anchor, or bring local-market selection capacity. DGGF Track 2 is a documented local-SME example; the EIB’s <a className="text-verified hover:underline" href="https://www.eib.org/products/equity/funds/index" target="_blank" rel="noopener noreferrer">funds-we-have-invested-in directory</a> is another practical starting point for identifying prior fund mandates and managers.
          </p>
          <p>
            Treat these as relationship and mandate routes, not open-access databases. Check whether the platform is currently investing, whether it makes primary commitments or only follow-ons, its ticket range, target countries, currency and fund-size thresholds, and whether it accepts first-time or spin-out teams. Use its prior portfolio to find a genuine strategy match; do not assume that a platform which backed an African fund once has an active allocation in 2027.
          </p>

          <h3 className="h3 pt-3 text-[color:var(--text)]">4. Thematic, impact and climate capital: bring a mandate, not just a label</h3>
          <p>
            Climate, agriculture, financial inclusion, health, gender-lens and small-business funds can target specialist impact investors, development agencies, climate-finance intermediaries and commercial investors with a matching mandate. The report’s linked closes show the breadth of this capital: KfW and AgriFI are identified in Aqua-Spark Africa’s first close; Acumen announced additional agribusiness commitments; AgDevCo Ventures reached a first close; and the SA-H2 Fund record names Global Gateway, Invest International, PIC, Sanlam Life and IDC among its investors. The GenEm record separately identifies a GuarantCo payment guarantee supporting the close.
          </p>
          <p>
            These structures are not interchangeable. An LP commitment is fund capital; a guarantee is risk support; a grant or technical-assistance facility pays for eligible support activities; a company co-investment finances a particular deal. Show the investor the measurable outcome and how it is governed—such as climate mitigation or adaptation, additional SME lending, agricultural productivity or gender-lens targets—alongside a credible return and loss model. For blended finance, specify the tranche, risk being absorbed, pricing, who benefits and why commercial capital alone is insufficient. Do not book a guarantee or unawarded grant as committed LP capital.
          </p>
          <p>
            For venture GPs, the impact mandate alone is unlikely to replace the return case: AVCA recorded only six venture funds and $107m in final closes during 2025, even as first-time managers reached a record share. For climate and infrastructure managers, project readiness, permitting, offtake, currency and construction risk often determine whether thematic capital can be deployed. Match the financing instrument to the underlying risk rather than adding “climate” or “impact” to a generalist fund pitch.
          </p>

          <h3 className="h3 pt-3 text-[color:var(--text)]">5. Global commercial LPs: pursue selectively, usually after an anchor</h3>
          <p>
            International pension funds, endowments, insurers, sovereign wealth funds, asset managers and family offices can provide larger repeat commitments, but they are not necessarily seeking Africa exposure in a given year. In this market, the most credible targets are investors with an emerging-markets allocation, a relevant sector mandate, prior African exposure, or a relationship with a manager or anchor already in the fund. Large global investors will expect institutional-grade operations, audited financials, attributable realised and unrealised performance, portfolio-company data, repeatable sourcing, succession planning, a credible fund administrator and a governance model that meets their own diligence standards.
          </p>
          <p>
            The Q1–Q3 2026 data suggests a live lane for $100m–$250m funds, but it does not mean every fund in that band is readily financeable. A GP in that size range should show why it can absorb the capital without style drift, how the portfolio and reserve plan fit the fund life, and why existing LPs will re-up. A smaller or emerging GP may be better served by a first close with an aligned DFI and local or specialist investors, then returning to global institutions once there is evidence of deployment and reporting.
          </p>

          <h3 className="h3 pt-3 text-[color:var(--text)]">6. Strategic corporates, banks and co-investment partners: useful, but label the capital correctly</h3>
          <p>
            Banks, insurers, telecoms, energy companies, agribusinesses and regional business groups can be LPs where the fund supports a strategic objective; they can also provide deal referrals, distribution, technical partnerships or co-investment. First Circle Capital’s disclosed LP list, for example, includes Axian alongside development and philanthropic institutions. Strategic capital may bring market access, but managers should negotiate information rights, conflicts, exclusivity, follow-on expectations and portfolio-company access before accepting it.
          </p>
          <p>
            Co-investment can help a manager place a large transaction without increasing the blind-pool fund beyond its mandate. It is not the same as a fund commitment and should not be counted in first-close size unless the source explicitly reports it as part of fund capital. The APM Morocco example reports $178m of fund commitments plus $65m of separate EMIF II co-investment—approximately $243m of total available capital, not a $243m fund.
          </p>

          <h3 className="h3 pt-3 text-[color:var(--text)]">Match the channel to the manager—not the other way round</h3>
          <ul className="list-disc space-y-3 pl-5">
            <li><b className="text-[color:var(--text)]">First-time or sub-scale GP.</b> Start with a narrowly defined country/sector thesis, a verifiable team track record, GP commitment and a fund size justified by the pipeline. Prioritise DFI-backed seed or intermediary programmes where eligible, local institutions and specialist investors; seek a credible anchor and manageable first close rather than pitching a large pan-African target to every global LP. Keep grants and technical assistance separate from fund commitments.</li>
            <li><b className="text-[color:var(--text)]">Venture or growth manager.</b> Approach DFIs and specialist venture investors with evidence on ownership, follow-on reserves, exits and portfolio construction; add local investors where their mandates fit. Six 2025 fund closes totalling $107m and the stronger 2026 fundraising figures show that capital is available in selected cases, not that the venture fundraising market is broadly liquid.</li>
            <li><b className="text-[color:var(--text)]">Private-credit manager.</b> Target DFIs and domestic pensions, insurers or banks with a transparent credit strategy, vintage-level loss history, collections, security and workout capacity. Explain local-currency versus hard-currency exposures, hedging cost, maturity mismatch, concentration and the treatment of non-performing loans. Credit demand is not proof of an investable fund or reliable repayment.</li>
            <li><b className="text-[color:var(--text)]">Climate, infrastructure or agriculture manager.</b> Pair specialist DFI and thematic capital with institutional investors that can hold longer-duration assets. Bring a financeable pipeline, permits and offtake where relevant, project-level economics, currency and construction-risk allocation, and a clear line between fund capital and project co-finance.</li>
            <li><b className="text-[color:var(--text)]">Proven mid-market or buyout manager.</b> Use the $100m–$250m fundraising lane to target DFIs, regional pensions, insurers, sovereign or development investment platforms, and global emerging-market LPs. Back the ask with realised exits, attributable DPI/TVPI and loss ratios, not aggregate team experience or paper marks alone.</li>
          </ul>

          <h3 className="h3 pt-3 text-[color:var(--text)]">A practical 2027 fundraising sequence</h3>
          <ol className="list-decimal space-y-3 pl-5">
            <li><b className="text-[color:var(--text)]">Build a 25–40-name mandate map.</b> Separate direct LPs, fund-of-funds/intermediaries, catalytic facilities and strategic partners. For each, record evidence of a comparable investment, eligible countries, strategy, ticket, currency, fund size, decision cycle and contact route. Remove targets with no current mandate fit.</li>
            <li><b className="text-[color:var(--text)]">Secure a viable anchor and a credible first-close plan.</b> Model the minimum viable close, first-call amount and deployment runway. Run DFI and local-institution diligence in parallel; do not make a first close dependent on one slow process or count verbal interest as committed capital.</li>
            <li><b className="text-[color:var(--text)]">Make the data room institutional before outreach.</b> Include audited fund and portfolio records, attribution, realised/unrealised performance, valuation policy, references, compliance and safeguarding policies, legal structure, fees/carry, fund administration, portfolio construction and reporting templates.</li>
            <li><b className="text-[color:var(--text)]">Show LP fit in one page, then tailor the full case.</b> State the amount sought, target/minimum close, geography, instrument, expected loss/return profile, use of catalytic support if any, who else is anchoring and why the strategy belongs in that LP’s portfolio.</li>
            <li><b className="text-[color:var(--text)]">Track evidence to cash.</b> Report separately on soft circles, signed subscriptions, capital calls, cash received, guarantees, grants and co-investment. A close headline, an investor’s announcement and money called are different milestones.</li>
          </ol>
          <p className="text-xs text-[color:var(--dim)]">
            This capital map combines AVCA market evidence, publicly stated EIB and DGGF programme parameters, and investor names attached to the linked 2026 deal records. It documents channels and prior participation, not a verified list of institutions accepting new 2027 applications or fund proposals. Confirm current eligibility, jurisdiction, ticket size and investment window directly with each institution.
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
            <li><b className="text-[color:var(--text)]">Versions 2–3 row-level corrections.</b> Close stage, vehicle names, amount composition, dates, currency presentation and investor attribution were reconciled against linked record coverage and cited manager/investor announcements. The AHL row uses the database’s separate second-close record. The raw 88-record screen and its stage counts remain the original snapshot; the Nclude LP-origin percentage is omitted pending source and denominator verification.</li>
            <li><b className="text-[color:var(--text)]">Versions 4–5 fundraising guidance.</b> The capital-raising map identifies documented channels and historical participation, not open 2027 calls. EIB and DGGF eligibility is product-specific; confirm current application status and fit directly with each institution.</li>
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
          <p className="text-xs text-[color:var(--dim)]">AVCA market-research pages were accessed 19 December 2026; EIB and DGGF programme pages were rechecked 20 December 2026 for this revision. Findings are summarized in our own words; see each publisher for its definitions and full methodology.</p>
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
            Suggested citation: Deal Intelligence (2026). {REPORT_TITLE}. Research report, version 5 (revised 20 December 2026; first published 19 December 2026). deal-intelligence.app{PATH}
          </p>
        </section>
      </Container>
    </PublicPage>
  );
}
