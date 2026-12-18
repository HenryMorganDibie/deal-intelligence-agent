import type { ReactNode } from "react";
import { EnergyFlowsRegister } from "../EnergyFlowsRegister";
import { PublicPage } from "../PublicPage";
import { Container } from "../primitives";
import { ENERGY_FLOW_ROWS } from "../../lib/energy-flows-data";
import { CONTACT_EMAIL } from "../../lib/site";

export const REPORT_TITLE = "Where the money went: disclosed financing into African energy and infrastructure";
export const REPORT_DESCRIPTION =
  "Research brief on 21 checked energy and infrastructure financing deals announced between 17 December 2025 and 17 December 2026, separating directly transition-related financing from adjacent deals. Method, limits and every source included.";

const TITLE = REPORT_TITLE;

const CONTACT_HREF = "/contact?topic=data#form";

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

function Table({ head, rows, right = [] }: { head: string[]; rows: ReactNode[][]; right?: number[] }) {
  return (
    <div className="overflow-x-auto rounded-xl border hairline">
      <table className="w-full min-w-[520px] border-collapse text-left text-sm">
        <thead>
          <tr className="border-b hairline text-[0.68rem] uppercase tracking-[0.12em] text-[color:var(--dim)]">
            {head.map((h, i) => <th key={h} className={`px-4 py-3 font-medium ${right.includes(i) ? "text-right" : ""}`}>{h}</th>)}
          </tr>
        </thead>
        <tbody>
          {rows.map((r, i) => (
            <tr key={i} className={i < rows.length - 1 ? "border-b hairline" : ""}>
              {r.map((c, j) => <td key={j} className={`px-4 py-3 align-top ${right.includes(j) ? "text-right font-mono text-xs" : ""}`}>{c}</td>)}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

const SEGMENTS: [string, number, number][] = [
  ["Wind and battery storage", 914, 2],
  ["Solar, hydro and renewable platforms", 434.2, 10],
  ["Off-grid, mini-grid and productive use", 45.05, 4],
  ["Hydrogen research", 5.6, 1],
];

/**
 * "proposal" is the version sent to Energy Transition Africa: a proposal cover and a status notice.
 * "standard" is the same research as a plain report, with no named counterparty and no proposal framing.
 */
export function EnergyCapitalFlowsReport({ variant, path, pdf }: { variant: "proposal" | "standard"; path: string; pdf: string }) {
  const proposal = variant === "proposal";
  const top = SEGMENTS[0][1];
  return (
    <PublicPage>
      <Container className="max-w-4xl pb-24 pt-16 sm:pt-24">
        {proposal && (
        <div className="rounded-2xl border hairline bg-[color:var(--panel)] p-6 sm:p-8">
          <p className="eyebrow">Proposed research collaboration</p>
          <p className="mt-4 font-mono text-sm uppercase tracking-[0.14em] text-[color:var(--muted)]">Deal Intelligence × Energy Transition Africa</p>
          <p className="h2 mt-3 !text-[clamp(1.6rem,1.1rem+2vw,2.5rem)]">African Energy and Infrastructure Capital Flows, 2026</p>
          <p className="lede mt-4 max-w-2xl">
            A proposed research initiative examining financing flows, investor participation and capital allocation across Africa energy and infrastructure markets.
          </p>
          <p role="note" className="mt-6 rounded-lg border border-[color:var(--line-strong)] px-4 py-3 text-xs leading-5 text-[color:var(--muted)]">
            <b className="text-[color:var(--text)]">Status: proposal for discussion.</b> Prepared by Deal Intelligence. Energy Transition Africa has not reviewed, endorsed or approved this document, and no partnership or agreement exists. The brief below is Deal Intelligence work, and the pairing of names describes the collaboration we are proposing.
          </p>
        </div>
        )}
        <p className={proposal ? "eyebrow mt-14" : "eyebrow"}>{proposal ? "Deal Intelligence research brief" : "Deal Intelligence research report"}</p>
        <h1 className="h2 mt-5 !text-[clamp(1.9rem,1.2rem+2.6vw,3rem)]">{TITLE}</h1>
        <dl className="mt-6 grid gap-x-8 gap-y-2 text-sm sm:grid-cols-2">
          <div className="flex gap-2"><dt className="text-[color:var(--dim)]">Author</dt><dd>Deal Intelligence research, Deal Intelligence</dd></div>
          <div className="flex gap-2"><dt className="text-[color:var(--dim)]">Published</dt><dd>17 December 2026, version 3</dd></div>
          <div className="flex gap-2"><dt className="text-[color:var(--dim)]">Coverage</dt><dd>Announcements from 17 December 2025 to 17 December 2026</dd></div>
          <div className="flex gap-2"><dt className="text-[color:var(--dim)]">Access</dt><dd>Free to read, no account needed</dd></div>
          {proposal && <div className="flex gap-2"><dt className="text-[color:var(--dim)]">Status</dt><dd>Proposal for discussion, not endorsed by any third party</dd></div>}
        </dl>

        <p className="mt-6 flex flex-wrap items-center gap-x-5 gap-y-2 text-sm print:hidden">
          <a className="btn" href={pdf} download>Download PDF, version 3</a>
          <a className="text-verified hover:underline" href="/reports/african-energy-capital-flows-v3.csv" download>Download the 21-deal register as CSV</a>
        </p>
        <p className="mt-2 text-xs text-[color:var(--dim)]">The PDF and CSV are fixed at version 3, 17 December 2026. The CSV carries each deal&apos;s record link and the article we read.</p>

        <p className="lede mt-8 max-w-3xl">
          We counted 21 energy and infrastructure financing deals with a checked amount, worth $3.24 billion. Only 43% of that value, $1.40 billion across 17 deals, went to directly energy-transition projects. The other 57% sits in four adjacent deals.
        </p>
        <p className="mt-4 max-w-3xl text-sm leading-6 text-[color:var(--muted)]">
          Reported amounts are not necessarily committed or disbursed capital. Where later coverage shows an uncommitted facility, unfunded instruments or a conflicting instrument type, the second-outlet check below says so. For example, $40M of Solarcentury&apos;s $80M is uncommitted, and $20M of Axian Energy&apos;s $60M is unfunded instruments.
        </p>
        <div className="mt-8 grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
          <Stat value="$1.40bn" label="Directly transition-related, 17 deals" />
          <Stat value="$1.84bn" label="Adjacent energy and infrastructure, 4 deals" />
          <Stat value="65%" label="of transition dollars in two Egyptian deals" />
          <Stat value="$20.0M" label="Median transition deal" />
        </div>
        <ul className="mt-6 list-disc space-y-2 pl-5 text-sm leading-6">
          <li><b className="text-[color:var(--text)]">Debt is 90% of the dollars.</b> Debt is $2,924M across 11 of the 21 deals. Equity is $311.9M across the other 10.</li>
          <li><b className="text-[color:var(--text)]">Five deals are 83% of the dollars.</b> Heirs Energies, Shokeir Wind, Lobito Corridor, Jindal Power and AMEA Power total $2,687M.</li>
          <li><b className="text-[color:var(--text)]">Off-grid is small.</b> Off-grid, mini-grid and productive-use deals are about 3% of transition dollars ($45M of $1,399M) and 1% of all dollars.</li>
        </ul>
        <p className="mt-4 text-xs text-[color:var(--dim)]">
          This brief reports disclosed deals only and is not investment advice. Every figure traces to a record you can open below.
        </p>

        <Part id="question" title="Research question">
          <p className="rounded-xl border hairline border-l-2 bg-[color:var(--panel)] p-4 text-base leading-snug text-[color:var(--text)]">
            How is disclosed capital split between directly transition-related and adjacent energy and infrastructure financing across Africa, by instrument, deal size, country and financier, and what does that split imply for energy-transition policy and capital mobilisation?
          </p>
          <p>
            The brief answers the first half descriptively from a sample of 21 deals. It poses the second half as hypotheses and says what further evidence would test them. It does not claim conclusions the data cannot support.
          </p>
        </Part>

        <Part id="boundary" title="Where the transition boundary sits">
          <p>
            We separate deals by what the record shows the money is for. This is our reading of each headline and article, not the borrower classification, and use of proceeds is often undisclosed. Every deal and its group is in the register below.
          </p>
          <Table
            head={["Group", "Included", "Deals", "$M"]}
            right={[2, 3]}
            rows={[
              [<b key="a">Directly transition-related</b>, "Wind, solar, hydropower and battery storage projects or platforms, mini-grids and off-grid solar, solar irrigation, biogas and hydrogen localisation", "17", "1,398.9"],
              [<b key="b">Adjacent</b>, "Heirs Energies (diversified energy holding, the record does not split fossil and renewable use), Levene Energy (finance for a stake in Axxela, use not stated as transition), Jindal Power Botswana (press describe a 700 MW coal-fired plant), Lobito Corridor (rail, transport infrastructure)", "4", "1,837.0"],
            ]}
          />
          <p className="text-xs text-[color:var(--dim)]">
            Press descriptions of the Jindal plant as coal-fired came from search results and were not read in full by us. The same coverage notes that the $470 million figure and its relation to a larger reported programme were not confirmed by the company or lenders. The Afrochine Smelting deal funds a solar plant that serves a smelter, so it counts as transition-related generation but is industrial self-supply.
          </p>
        </Part>

        <Part id="findings" title="What the transition financing looks like">
          <ul className="list-disc space-y-2 pl-5">
            <li><b className="text-[color:var(--text)]">Two deals carry it.</b> Shokeir Wind ($588M) and AMEA Power battery storage ($326M), both in Egypt, are 65% of transition dollars. Without them the other 15 deals total about $485 million.</li>
            <li><b className="text-[color:var(--text)]">Debt is most of the value, equity most of the deals.</b> Debt is $1,087M across 7 deals (78% of dollars). Equity is $311.9M across 10 deals, with a median of $14.1M. The Afrochine Smelting deal is stored as equity, but press describe it as lender facilities, so the debt share is likely understated (see the second-outlet check).</li>
            <li><b className="text-[color:var(--text)]">Off-grid and productive-use energy is small in dollars.</b> Four deals total about $45 million.</li>
            <li><b className="text-[color:var(--text)]">Nigeria total is mostly adjacent.</b> Of $848M, $814M is the Heirs and Levene deals. Its transition deals are a mini-grid operator and Renewvia, totalling $34M.</li>
          </ul>
          <h3 className="h3 pt-2 text-[color:var(--text)]">By segment (transition deals only)</h3>
          <div className="space-y-2" role="img" aria-label="Bar chart of transition dollars by segment">
            {SEGMENTS.map(([name, v, n]) => (
              <div key={name} className="flex items-center gap-3 text-sm">
                <span className="w-[42%] min-w-0 sm:w-64">{name}, {n} deals</span>
                <span className="h-3 min-w-0 flex-1 rounded bg-[color:var(--line)]">
                  <span className="block h-full rounded bg-verified" style={{ width: `${Math.max((v / top) * 100, 0.8)}%` }} />
                </span>
                <span className="w-20 text-right font-mono text-xs">${v >= 100 ? Math.round(v).toLocaleString("en-US") : v.toFixed(1)}M</span>
              </div>
            ))}
          </div>
          <h3 className="h3 pt-2 text-[color:var(--text)]">By country</h3>
          <Table
            head={["Country as recorded", "Transition deals", "Transition $M", "Adjacent deals", "Adjacent $M"]}
            right={[1, 2, 3, 4]}
            rows={[
              ["Egypt", "3", "915.1", "", ""],
              ["Nigeria", "2", "34.0", "2", "814.0"],
              ["Angola", "", "", "1", "553.0"],
              ["Botswana", "", "", "1", "470.0"],
              ["Zimbabwe", "1", "155.5", "", ""],
              ["Kenya", "4", "85.5", "", ""],
              ["Benin", "1", "34.0", "", ""],
              ["Ghana", "1", "18.2", "", ""],
              ["South Africa", "1", "5.6", "", ""],
              ["Regional or not placed", "4", "151.0", "", ""],
            ]}
          />
          <p className="text-xs text-[color:var(--dim)]">
            No deal in this sample is placed in Ethiopia, Uganda, DRC, Tanzania, Senegal or Cote d&apos;Ivoire. That reflects what was reported and could be checked, so read it as a coverage signal and not as proof of no activity.
          </p>
          <h3 className="h3 pt-2 text-[color:var(--text)]">Who is financing</h3>
          <p>Deal value is the whole deal, not each party share, so rows overlap and must not be added.</p>
          <Table
            head={["Financier", "Type", "Group", "Deals", "Deal value $M"]}
            right={[3, 4]}
            rows={[
              ["Afreximbank", "Multilateral bank", "Adjacent", "2", "814.0"],
              ["US government (Lobito Corridor)", "Government", "Adjacent", "1", "553.0"],
              ["Indian banks (Jindal Power)", "Commercial banks", "Adjacent", "1", "470.0"],
              ["ILX Funds, Commercial International Bank (AMEA Power)", "Fund and bank", "Transition", "1", "326.0"],
              ["FMO", "Development bank", "Transition", "2", "114.0"],
              ["BII", "Development finance institution", "Transition", "1", "20.0"],
              ["EAAIF, Ninety One (LMI Holdings)", "Fund and manager", "Transition", "1", "18.2"],
              ["IFC", "Multilateral", "Transition", "1", "10.0"],
              ["Mirova", "Fund manager", "Transition", "1", "10.0"],
              ["Air Liquide", "Corporate", "Transition", "1", "5.6"],
              ["Hivos-Triodos Fonds", "Fund", "Transition", "1", "5.5"],
              ["Linah Farms, Catalyst Fund, KBW Ventures", "Funds", "Transition", "1", "1.05"],
            ]}
          />
          <p>
            All four adjacent deals name a financier, while 7 of the 17 transition deals name none. The three largest named financiers by deal value sit on adjacent deals. Development finance institutions (FMO, BII, IFC) appear on transition deals of $10 million to $80 million. Because more than four in ten transition records name no financier, participation there is understated.
          </p>
        </Part>

        <Part id="hypotheses" title="What the pattern may imply, as hypotheses">
          <p>These are questions the sample raises. None is a finding.</p>
          <ol className="list-decimal space-y-2 pl-5">
            <li><b className="text-[color:var(--text)]">Concentration.</b> Disclosed transition debt may be concentrated in a few utility-scale projects in few markets. A longer series would show whether Egypt lead persists or reflects two unusually large deals.</li>
            <li><b className="text-[color:var(--text)]">A mid-size debt gap.</b> Only four transition debt deals fall between $10 million and $80 million (Solarcentury, Axian Energy, Anzana, SunCulture), against nine equity rounds below $60 million. If this holds over time, policy that lowers risk or standardises documentation for mid-size distributed projects is one place capital mobilisation could be tested.</li>
            <li><b className="text-[color:var(--text)]">Visibility.</b> Financier names are missing on 7 of 17 transition deals. Disclosure of who finances transition projects could be a transparency question in its own right.</li>
            <li><b className="text-[color:var(--text)]">Adjacent flows may crowd the headline.</b> Over half of disclosed dollars went to deals that are not directly transition-related. Whether any of that finances transition components, such as gas as a bridge or rail for mineral supply chains, cannot be seen from announcements.</li>
          </ol>
          <h3 className="h3 pt-2 text-[color:var(--text)]">What this data cannot establish</h3>
          <ul className="list-disc space-y-1 pl-5">
            <li>Causes, or whether any financing mobilised additional private capital. We do not record guarantees, concessional terms or blended structures.</li>
            <li>Totals. Public budgets, undisclosed deals and bank balance-sheet lending are outside the sample.</li>
            <li>Trends. Twelve months and 21 deals show lumpy flows, not a trajectory.</li>
            <li>Use of proceeds. Classification relies on headlines and articles.</li>
          </ul>
          <h3 className="h3 pt-2 text-[color:var(--text)]">What would test these hypotheses</h3>
          <p>A multi-year series, use-of-proceeds coding for each deal, flags for blended and concessional finance, a split of development finance institutions from private capital, and comparison with public-finance data.</p>
        </Part>

        <Part id="gaps" title="Funding gaps">
          <p>Our data shows where disclosed financing is present or thin. It does not measure how much is needed, and this brief asserts no external need figure.</p>
          <p className="rounded-xl border hairline border-l-2 bg-[color:var(--panel)] p-4 text-sm">
            We tried to read the primary sources for access and investment-need figures. The International Energy Agency, ESMAP Tracking SDG7 and IRENA sites refused automated access, and the Climate Policy Initiative 2026 Africa landscape page returned no readable text. Until a person checks them in a browser, we do not quote their numbers.
          </p>
          <ul className="list-disc space-y-1 pl-5">
            <li><a className="text-verified hover:underline" href="https://www.iea.org/reports/world-energy-investment-2025/africa" target="_blank" rel="noopener noreferrer">IEA, World Energy Investment 2025, Africa</a></li>
            <li><a className="text-verified hover:underline" href="https://www.iea.org/reports/clean-energy-investment-for-development-in-africa/executive-summary" target="_blank" rel="noopener noreferrer">IEA, Clean Energy Investment for Development in Africa</a></li>
            <li><a className="text-verified hover:underline" href="https://trackingsdg7.esmap.org" target="_blank" rel="noopener noreferrer">ESMAP and partners, Tracking SDG7</a></li>
            <li><a className="text-verified hover:underline" href="https://www.climatepolicyinitiative.org/publication/landscape-of-climate-finance-in-africa-2026/" target="_blank" rel="noopener noreferrer">Climate Policy Initiative, Landscape of Climate Finance in Africa 2026</a></li>
          </ul>
          <p>Thin spots in our own data: countries with no deal in the sample, off-grid and productive-use energy where deals are many and small, and transition debt between $10 million and $80 million.</p>
        </Part>

        <Part id="evidence" title="Evidence: every counted deal">
          <EnergyFlowsRegister rows={ENERGY_FLOW_ROWS} />
        </Part>

        <Part id="status" title="Confirmed and unconfirmed figures">
          <p>
            Every figure above counts only records marked confirmed. The records below exist for the same period and sectors, carry amounts we have not verified, and are never added to any figure above. Their totals include records we know are mislabelled or awaiting review, so they are not a range for the true total.
          </p>
          <Table
            head={["Status", "Records", "With an amount", "Reported $M", "Why it is not counted"]}
            right={[1, 2, 3]}
            rows={[
              [<b key="c">Confirmed (counted)</b>, "21", "21", "3,235.9", "The article states the same amount and names the company, after the screen described below."],
              ["Conflict", "11", "9", "5,174.1", "The article contradicts the stored amount, target or deal type. Needs review."],
              ["Unreadable", "11", "10", "1,416.4", "The article could not be read."],
              ["Not yet checked", "5", "5", "938.1", "The check has not run."],
              ["Unconfirmed", "8", "1", "1.2", "The article states no amount to compare."],
            ]}
          />
          <p>
            Confirmed is a check against the article behind the record, not against an official filing or a second independent outlet. Corroboration is counted separately: $2.24 billion across 10 deals was reported by two or more outlets, and $0.99 billion across 11 deals rests on a single outlet. The register shows the count for every deal. Jindal Power amount of $470 million appears in 13 outlets, but press coverage found by search describes a larger programme, so treat it as reported and not verified by the lenders.
          </p>
        </Part>

        <Part id="second-outlets" title="Second-outlet check on single-outlet deals">
          <p>
            We ran a targeted backfill for the single-outlet deals, which added no outlets to our database. We then searched the web for the largest of them. The coverage found is listed here, with each difference from our record. These links came from search results. We have not added these reports to the database or checked them against filings, and the figures in this brief stay as the database holds them.
          </p>
          <Table
            head={["Deal", "Further coverage found by search", "What it shows"]}
            rows={[
              [<b key="Lobit">Lobito Corridor, $553M</b>, <><a className="text-verified hover:underline" href="https://www.engineeringnews.co.za/article/us-agency-consortium-sign-553m-loan-for-angola-railway-revamp-2025-12-18" target="_blank" rel="noopener noreferrer">Engineering News</a>, <a className="text-verified hover:underline" href="https://www.miningweekly.com/article/us-agency-consortium-sign-553m-loan-for-angola-railway-revamp-2025-12-18" target="_blank" rel="noopener noreferrer">Mining Weekly</a>, <a className="text-verified hover:underline" href="https://clubofmozambique.com/news/us-agency-consortium-sign-553-million-loan-for-angola-railway-revamp/" target="_blank" rel="noopener noreferrer">Club of Mozambique</a>, <a className="text-verified hover:underline" href="https://www.intellinews.com/angola-s-lobito-atlantic-railway-secures-753mn-loan-from-south-african-us-financial-institutions-417773/" target="_blank" rel="noopener noreferrer">bne IntelliNews</a>, <a className="text-verified hover:underline" href="https://www.dfc.gov/media/press-releases/dfc-announces-investments-supporting-development-along-lobito-corridor" target="_blank" rel="noopener noreferrer">US DFC press release</a></>, "Coverage names the US International Development Finance Corporation as lender of a 15-year senior secured loan to the Lobito Atlantic Railway consortium, alongside a separate $200M facility from the Development Bank of Southern Africa, a $753M package in total. Our record counts the $553M only and names the lender as the US government."],
              [<b key="Afroc">Afrochine Smelting, $155.5M</b>, <><a className="text-verified hover:underline" href="https://news.metal.com/newscontent/104160239-smm-chromium-flash-afrochine-secures-us1555-million-financing-for-115-mw-solar-project" target="_blank" rel="noopener noreferrer">SMM</a>, <a className="text-verified hover:underline" href="https://www.greenbuildingafrica.co.za/ferrochrome-producer-in-zimbabwe-secures-us155-5-million-financing-for-115mw-selous-solar-project/" target="_blank" rel="noopener noreferrer">Green Building Africa</a>, <a className="text-verified hover:underline" href="https://www.heraldonline.co.zw/energy-drive-gets-115mw-boost/" target="_blank" rel="noopener noreferrer">The Herald</a></>, "Coverage describes three facilities: a $87.5M long-term loan managed by the Trade and Development Bank, a $65M bridge from Sinohydro Leasing International and $3M backed by Old Mutual through FBC. Our record types the deal as equity. Counted as debt, transition debt would be $1,242.5M across 8 deals and transition equity $156.4M across 9 deals. The figures in this brief keep the stored type."],
              [<b key="Solar">Solarcentury Africa, $80M</b>, <><a className="text-verified hover:underline" href="https://solarquarter.com/2026/06/15/fmo-backs-solarcentury-africa-with-80-million-to-expand-solar-power-across-southern-africa/" target="_blank" rel="noopener noreferrer">SolarQuarter</a>, <a className="text-verified hover:underline" href="https://www.techinafrica.com/fmo-backs-solarcentury-africa-with-80-million-solar-financing-package/" target="_blank" rel="noopener noreferrer">Tech In Africa</a>, <a className="text-verified hover:underline" href="https://innovation-village.com/fmo-prepares-80-million-financing-for-solarcentury-africa-to-boost-renewable-energy-in-southern-africa/" target="_blank" rel="noopener noreferrer">Innovation Village</a>, <a className="text-verified hover:underline" href="https://www.fmo.nl/project-detail/66184" target="_blank" rel="noopener noreferrer">FMO project page</a></>, "Coverage and FMO's own page describe $40M committed and a further $40M uncommitted, with the investment in contracting, subject to FMO's final decision. Our record counts the full $80M as financing."],
              [<b key="Axian">Axian Energy, $60M</b>, <><a className="text-verified hover:underline" href="https://mcbgroup.com/news/article/axian-energy-secures-usd-60-million-financing-facility-with-mcb" target="_blank" rel="noopener noreferrer">MCB Group</a>, <a className="text-verified hover:underline" href="https://mercomindia.com/renewable-energy-developer-axian-energy-secures-60-million" target="_blank" rel="noopener noreferrer">Mercom India</a>, <a className="text-verified hover:underline" href="https://techmoran.com/?p=227870" target="_blank" rel="noopener noreferrer">TechMoran</a>, <a className="text-verified hover:underline" href="https://www.financialafrik.com/2026/06/16/axian-energy-securise-un-financement-de-60-millions-de-dollars-aupres-de-mcb-pour-accelerer-son-expansion-en-afrique/" target="_blank" rel="noopener noreferrer">Financial Afrik</a></>, "Coverage names Mauritius Commercial Bank as lender of a facility made up of a $40M three-year revolving credit line and $20M of unfunded instruments. Our record types it as debt and names no financier."],
            ]}
          />
          <p>
            Sistema.bio ($53M) was counted in an earlier version of this brief as an energy equity deal. Coverage dates the close to 17 March 2026 and describes the first close of FarmCarbon, a carbon finance vehicle led by BNP Paribas Asset Management Alts with British International Investment and Shell Foundation (<a className="text-verified hover:underline" href="https://nextbillion.net/news/press-release-sistema-bio-raises-53-million-to-launch-farmcarbon-an-innovative-funding-vehicle-aimed-at-expanding-climate-finance/" target="_blank" rel="noopener noreferrer">NextBillion</a>, <a className="text-verified hover:underline" href="https://www.techinafrica.com/sistema-bio-closes-53-million-for-farmcarbon-climate-finance-vehicle/" target="_blank" rel="noopener noreferrer">Tech In Africa</a>, <a className="text-verified hover:underline" href="https://weetracker.com/2026/03/19/sistema-bio-53m-farmcarbon-climate-finance/" target="_blank" rel="noopener noreferrer">WeeTracker</a>). Our two records of it are now merged into one fund raise, so it is no longer counted here.
          </p>
          <p className="text-xs text-[color:var(--dim)]">
            The other single-outlet deals (PowerGen, AXIAN Energy $1M, LMI Holdings, Wits, AXIAN Benin solar, the mini-grid operator and Miale Solar) were not searched.
          </p>
        </Part>

        <Part id="method" title="Methodology and limitations">
          <ul className="list-disc space-y-2 pl-5">
            <li><b className="text-[color:var(--text)]">Scope.</b> Equity and debt transactions tagged energy or infrastructure, announced 17 December 2025 to 17 December 2026, with a stated amount, after removing merged duplicates and records excluded at ingest.</li>
            <li><b className="text-[color:var(--text)]">Rules applied at ingest.</b> Loans where a lender is the only named party, unnamed pledges of $1 billion or more, records whose sector came from the article body rather than the headline, and a fund or vehicle close reported again later as a company equity round (Sistema.bio, $53M) were reclassified or merged before this brief was written.</li>
            <li><b className="text-[color:var(--text)]">Left out by hand.</b> ARM-Harith ($200M, a fundraising target and not capital deployed), Sintana Energy and Invictus Energy (oil and gas exploration), Okra ($7M, sector not verified) and Africa50 ($50M for early-stage project development, headline names no sector).</li>
            <li><b className="text-[color:var(--text)]">Disclosed deals only.</b> Undisclosed amounts, government budgets and unreported private placements are missing, so totals understate real flows.</li>
            <li><b className="text-[color:var(--text)]">Coverage.</b> Records come from public news and press releases, with better coverage of English-language and Nigerian, Kenyan, South African and Egyptian reporting than of Francophone and Lusophone markets.</li>
            <li><b className="text-[color:var(--text)]">Classification.</b> The transition and adjacent groups are an analyst reading, listed deal by deal in the register so a reader can disagree and recompute.</li>
            <li><b className="text-[color:var(--text)]">Snapshot.</b> Figures are fixed as of 17 December 2026. Linked record pages are live and may be updated after publication.</li>
          </ul>
          <p>
            The wider method for extraction, confirmation and scoring is in the <a className="text-verified hover:underline" href="/methodology">platform methodology</a>.
          </p>
        </Part>

        <section id="collaborate" aria-labelledby="collaborate-title" className="border-t hairline pt-10">
          <h2 id="collaborate-title" className="h3 text-[1.375rem]">Research collaboration</h2>
          <p className="mt-4 max-w-2xl text-[0.9375rem] leading-relaxed text-[color:var(--muted)]">
            We welcome corrections, data requests and collaboration with research institutions, universities, foundations and policy organisations. We can extend this series, code use of proceeds, or add a country or sector on request.
          </p>
          <div className="mt-6 flex flex-wrap items-center gap-4">
            <a href={CONTACT_HREF} className="btn btn-primary">Contact us about research collaboration</a>
            <a href={`mailto:${CONTACT_EMAIL}?subject=${encodeURIComponent("Research collaboration: energy capital flows brief")}`} className="text-sm text-verified hover:underline">{CONTACT_EMAIL}</a>
          </div>
          <p className="mt-8 text-xs leading-5 text-[color:var(--dim)]">
            Suggested citation: Deal Intelligence (2026). {TITLE}. {proposal ? "Research brief" : "Research report"}, version 3, 17 December 2026. deal-intelligence.app{path}
          </p>
        </section>
      </Container>
    </PublicPage>
  );
}
