import type { ReactNode } from "react";
import { NigeriaEvidenceRegister } from "../NigeriaEvidenceRegister";
import { PublicPage } from "../PublicPage";
import { Container } from "../primitives";
import { NIGERIA_ROWS } from "../../lib/nigeria-evidence-data";
import { CONTACT_EMAIL } from "../../lib/site";

export const NG_REPORT_TITLE = "What Nigeria's disclosed financing can support: an evidence-graded register";
export const NG_REPORT_DESCRIPTION =
  "A research report on 54 checked financing deals into Nigerian companies announced between 17 December 2025 and 17 December 2026, separating what was announced from what the evidence supports. Method, limits, every source and every exclusion included.";

const TITLE = NG_REPORT_TITLE;
const CONTACT_HREF = "/contact?topic=data#form";
const PDF_NOTE = "Version 1, 18 December 2026";

const rows = NIGERIA_ROWS;
const counted = rows.filter((r) => !r.excluded);
const aside = rows.filter((r) => r.excluded);
const sum = (xs: { countedM: number }[]) => xs.reduce((s, r) => s + r.countedM, 0);
const sumReported = (xs: { reportedM: number }[]) => xs.reduce((s, r) => s + r.reportedM, 0);
const fmt = (x: number) => x.toLocaleString("en-US", { minimumFractionDigits: 0, maximumFractionDigits: 1 });
const bn = (x: number) => (x / 1000).toFixed(2);
const fmt0 = (x: number) => Math.round(x).toLocaleString("en-US");
const pct = (a: number, b: number) => `${Math.round((a / b) * 100)}%`;

const TOTAL = sum(counted);
const DEBT = sum(counted.filter((r) => r.type === "Debt"));
const EQUITY = TOTAL - DEBT;
const TOP5 = [...counted].sort((a, b) => b.countedM - a.countedM).slice(0, 5);
const NAIVE = sumReported(rows);
const bySet = (label: string) => aside.filter((r) => r.excluded === label);
const X1 = bySet("Not a financing transaction");
const X2 = bySet("Not Nigerian by deal substance");
const X3 = bySet("Proposed or not reported closed");
const X4 = bySet("Possible overlap with another record");
const ADJ = sumReported(counted) - TOTAL;
const GROUPS = Array.from(new Set(counted.map((r) => r.group))).map((g) => {
  const d = counted.filter((r) => r.group === g);
  return { g, n: d.length, v: sum(d) };
}).sort((a, b) => b.v - a.v);
const hasCat = (c: string) => counted.filter((r) => r.cats.includes(c));
const NAMED = counted.filter((r) => r.cats.length > 0);
const UNNAMED = counted.filter((r) => r.cats.length === 0);
const MULTI2 = counted.filter((r) => r.publishers >= 2).length;
const MULTI3 = counted.filter((r) => r.publishers >= 3).length;
const SINGLE = counted.filter((r) => r.publishers === 1).length;
const AFX = counted.filter((r) => /Afreximbank/.test(r.financiers));
const MEDIAN = (() => {
  const v = counted.map((r) => r.countedM).sort((a, b) => a - b);
  const m = Math.floor(v.length / 2);
  return v.length % 2 ? v[m] : (v[m - 1] + v[m]) / 2;
})();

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

function Table({ head, rows: body, right = [] }: { head: string[]; rows: ReactNode[][]; right?: number[] }) {
  return (
    <div className="overflow-x-auto rounded-xl border hairline">
      <table className="w-full min-w-[520px] border-collapse text-left text-sm">
        <thead>
          <tr className="border-b hairline text-[0.68rem] uppercase tracking-[0.12em] text-[color:var(--dim)]">
            {head.map((h, i) => <th key={h} className={`px-4 py-3 font-medium ${right.includes(i) ? "text-right" : ""}`}>{h}</th>)}
          </tr>
        </thead>
        <tbody>
          {body.map((r, i) => (
            <tr key={i} className={i < body.length - 1 ? "border-b hairline" : ""}>
              {r.map((c, j) => <td key={j} className={`px-4 py-3 align-top ${right.includes(j) ? "text-right font-mono text-xs" : ""}`}>{c}</td>)}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

const LADDER: [string, string, string, string][] = [
  ["Announced", "A financing or investment claim has been reported.", `${counted.length} of ${counted.length}`, "Current coverage"],
  ["Source reviewed", "An automated check read the article behind the record.", `${counted.length} of ${counted.length}`, "Current coverage"],
  ["Transaction matched", "The article states the same amount and names the company. Parties other than the borrower are not all matched.", `${counted.length} of ${counted.length}`, "Current coverage"],
  ["Reported by several publishers", "Two or more distinct publishers carry the record. This is an upper bound on corroboration, because publishers often share one press release.", `${MULTI2} with two or more, ${MULTI3} with three or more, ${SINGLE} with one`, "Current coverage"],
  ["Independently corroborated", "At least two sources with separate origins support the record. Requires comparing originating releases, bylines and wording.", "Not yet assessed at scale", "Pilot capability"],
  ["Committed", "Documentary evidence supports a binding commitment.", "Not covered", "Future capability"],
  ["Disbursed", "Documentary evidence supports funds actually transferred.", "Not covered", "Future capability"],
];

const MACRO: [string, string, string, string][] = [
  ["Real GDP growth, annual %", "4.0 (2025)", "54", "3.3 (2023), 4.1 (2024)"],
  ["Inflation, consumer prices, annual %", "23.0 (2025)", "52", "24.7 (2023), 33.2 (2024)"],
  ["Official exchange rate, naira per US dollar", "1,518 (2025)", "54", "645 (2023), 1,479 (2024)"],
  ["Current account balance, % of GDP", "4.8 (2025)", "53", "7.5 (2024)"],
  ["External debt stocks, % of GNI", "51.5 (2025)", "50", "55.1 (2024), 26.6 (2023)"],
  ["Total debt service, % of exports", "19.3 (2025)", "50", "17.6 (2024), 15.4 (2023)"],
  ["Net official development assistance, % of GNI", "0.75 (2023)", "54", "0.69 (2022)"],
  ["Net official development assistance per head, US$", "15.8 (2023)", "54", "19.8 (2022)"],
  ["Government revenue excluding grants, % of GDP", "Not available", "43", "No Nigerian value in the World Bank series"],
];

/**
 * "proposal" is the version prepared for Nigerian Economic Summit Group: a proposal cover, a status notice and a proposed pilot.
 * "standard" is the same research as a plain report, with no named counterparty and no proposal framing.
 */
export function NigeriaCapitalEvidenceReport({ variant, path, pdf }: { variant: "proposal" | "standard"; path: string; pdf: string }) {
  const proposal = variant === "proposal";
  const topGroup = GROUPS[0].v;
  return (
    <PublicPage>
      <Container className="max-w-4xl pb-24 pt-16 sm:pt-24">
        {proposal && (
          <div className="rounded-2xl border hairline bg-[color:var(--panel)] p-6 sm:p-8">
            <p className="eyebrow">Proposed research collaboration</p>
            <p className="mt-4 font-mono text-sm uppercase tracking-[0.14em] text-[color:var(--muted)]">Deal Intelligence × Nigerian Economic Summit Group</p>
            <p className="h2 mt-3 !text-[clamp(1.6rem,1.1rem+2vw,2.5rem)]">The Nigeria Capital Evidence Series</p>
            <p className="lede mt-4 max-w-2xl">
              A proposed pilot: a quarterly, evidence-graded brief on financing into Nigerian companies, and a service that checks an investment figure against its underlying transactions before it is cited.
            </p>
            <p role="note" className="mt-6 rounded-lg border border-[color:var(--line-strong)] px-4 py-3 text-xs leading-5 text-[color:var(--muted)]">
              <b className="text-[color:var(--text)]">Status: proposal for discussion.</b> Prepared by Deal Intelligence. The Nigerian Economic Summit Group has not reviewed, endorsed or approved this document, and no part of it should be read as a statement by or on behalf of the Group.
            </p>
          </div>
        )}
        <p className={proposal ? "eyebrow mt-14" : "eyebrow"}>{proposal ? "Deal Intelligence sample report" : "Deal Intelligence research report"}</p>
        <h1 className="h2 mt-5 !text-[clamp(1.9rem,1.2rem+2.6vw,3rem)]">{TITLE}</h1>
        <dl className="mt-6 grid gap-x-8 gap-y-2 text-sm sm:grid-cols-2">
          <div className="flex gap-2"><dt className="text-[color:var(--dim)]">Author</dt><dd>Deal Intelligence research, Deal Intelligence</dd></div>
          <div className="flex gap-2"><dt className="text-[color:var(--dim)]">Published</dt><dd>18 December 2026, version 1</dd></div>
          <div className="flex gap-2"><dt className="text-[color:var(--dim)]">Coverage</dt><dd>Announcements from 17 December 2025 to 17 December 2026</dd></div>
          <div className="flex gap-2"><dt className="text-[color:var(--dim)]">Access</dt><dd>Free to read, no account needed</dd></div>
          {proposal && <div className="flex gap-2"><dt className="text-[color:var(--dim)]">Status</dt><dd>Proposal for discussion, not endorsed by any third party</dd></div>}
        </dl>

        <p className="mt-6 flex flex-wrap items-center gap-x-5 gap-y-2 text-sm print:hidden">
          <a className="btn" href={pdf} download>Download PDF, version 1</a>
          <a className="text-verified hover:underline" href="/reports/nigeria-capital-evidence-v1.csv" download>Download the register as CSV</a>
        </p>
        <p className="mt-2 text-xs text-[color:var(--dim)]">The PDF and CSV are fixed at version 1, 18 December 2026. The CSV lists all {rows.length} records reviewed, the decision on each and the article we read.</p>

        <p className="lede mt-8 max-w-3xl">
          Reading our database at face value gives ${bn(NAIVE)} billion of confirmed Nigerian financing announcements over twelve months. After review, ${bn(TOTAL)} billion across {counted.length} deals can be counted, which is {pct(TOTAL, NAIVE)} of the headline sum. The rest was not a financing, was not Nigerian in substance, was not reported closed, or overlapped another record.
        </p>
        <p className="mt-4 max-w-3xl text-sm leading-6 text-[color:var(--muted)]">
          Every amount here is an announced figure. None of it is established as committed or disbursed. The report grades each deal by the evidence behind it and says what the evidence does not show.
        </p>
        <div className="mt-8 grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
          <Stat value={`$${bn(TOTAL)}bn`} label={`Counted after review, ${counted.length} deals`} />
          <Stat value={`$${bn(NAIVE)}bn`} label={`Headline sum of ${rows.length} confirmed records`} />
          <Stat value={pct(DEBT, TOTAL)} label="of counted dollars are debt" />
          <Stat value={`$${fmt(MEDIAN)}M`} label="Median counted deal" />
        </div>
        <ul className="mt-6 list-disc space-y-2 pl-5 text-sm leading-6">
          <li><b className="text-[color:var(--text)]">Five deals are {pct(sum(TOP5), TOTAL)} of the dollars.</b> {TOP5.map((r) => r.target).join(", ")} total ${fmt0(sum(TOP5))}M. The other {counted.length - 5} deals share ${fmt0(TOTAL - sum(TOP5))}M.</li>
          <li><b className="text-[color:var(--text)]">Energy and infrastructure hold {pct(GROUPS[0].v + GROUPS[1].v, TOTAL)} of counted value, technology holds most of the deals.</b> Technology, security and consumer platforms are {GROUPS.find((x) => x.g.startsWith("Technology"))?.n} of {counted.length} deals and {pct(GROUPS.find((x) => x.g.startsWith("Technology"))?.v ?? 0, TOTAL)} of dollars.</li>
          <li><b className="text-[color:var(--text)]">One lender is associated with {AFX.length} deals worth ${fmt0(sum(AFX))}M.</b> That is {pct(sum(AFX), TOTAL)} of counted value, and it is the value of those whole deals, not Afreximbank&apos;s own contribution. In the largest, the Lagos-Calabar highway, it provided about $500M of $1,100M.</li>
        </ul>
        <p className="mt-4 text-xs text-[color:var(--dim)]">
          This report covers disclosed deals only and is not investment advice. Every figure traces to a record you can open below. It does not measure employment, output or any economic outcome.
        </p>

        <Part id="question" title="Research question">
          <p className="rounded-xl border hairline border-l-2 bg-[color:var(--panel)] p-4 text-base leading-snug text-[color:var(--text)]">
            How much of the financing announced into Nigerian companies can be substantiated from public evidence, how is it composed by sector, instrument and financier, and how much does the headline figure change once each record is checked?
          </p>
          <p>
            The report answers descriptively, from {rows.length} records that passed our automated article check. It separates three things that are often run together: the status of a transaction, the verification of its source, and the corroboration of the claim.
          </p>
        </Part>

        <Part id="ladder" title="The evidence ladder">
          <p>
            A completed transaction can have weak public evidence, and an announced one can have excellent evidence. We therefore grade the evidence for a record and report the transaction status as a separate field. Each rung below says what it establishes and nothing more.
          </p>
          <Table head={["Evidence level", "What it establishes", "Counted deals at this level", "Status"]} rows={LADDER.map((l) => [<b key={l[0]}>{l[0]}</b>, l[1], l[2], l[3]])} />
          <p>
            <b className="text-[color:var(--text)]">Transaction status</b> is recorded in the register as reported: closed, signed, issued, reported secured, commitment, approval or offer. Our extraction tags are coarse, so the register uses our reading of each article. Only {counted.filter((r) => /Commitment|Approved|Offer/.test(r.status)).length} counted deals are described as a commitment or an approval whose signing is unclear. Everything else is reported as signed, closed or issued, which is the publisher&apos;s statement and not a document we have seen.
          </p>
          <p>
            <b className="text-[color:var(--text)]">Independence.</b> Two outlets are not two sources if both reproduced one press release. {SINGLE} counted deals have a single publisher. For the rest, the publisher count is a ceiling. We have not yet compared originating releases at scale, and we do not label any record independently corroborated.
          </p>
        </Part>

        <Part id="reconciliation" title="From the headline sum to the counted figure">
          <p>The sum of all {rows.length} confirmed records is ${fmt0(NAIVE)}M. This is the figure a naive extract would report. The table shows what moves out of it, and why.</p>
          <Table
            head={["Step", "Records", "$M"]}
            right={[1, 2]}
            rows={[
              [<b key="a">Confirmed records, as reported</b>, String(rows.length), fmt0(NAIVE)],
              ["Not a financing transaction: a legislative loan approval, an offtake contract, a drilling contract, public housing spend, donor fund receipts, a philanthropic grant, a student-loan disbursement", String(X1.length), `-${fmt0(sumReported(X1))}`],
              ["Not Nigerian by deal substance: pan-African facilities and issuers, and a corridor railway filed under Nigeria in error", String(X2.length), `-${fmt0(sumReported(X2))}`],
              ["Proposed or not reported closed: a $1bn private placement sought but not reported closed, and a shareholder approval to raise", String(X3.length), `-${fmt0(sumReported(X3))}`],
              ["Possible overlap with another record: Kenyan investors in the Dangote refinery placement", String(X4.length), `-${fmt0(sumReported(X4))}`],
              ["Cumulative round totals reduced to new money: MAX Series B3 extension ($29M reported, $5M implied) and the Aeon pre-seed extension ($2M reported, $1M new)", "2", `-${fmt0(ADJ)}`],
              [<b key="z">Counted</b>, String(counted.length), fmt0(TOTAL)],
            ]}
          />
          <p>
            None of these decisions was applied to the database by hand. Systematic defects, such as duplicated loan reports, are fixed by rules at ingest. The decisions above are report-level and each is listed in the register with its reason, so a reader can disagree and recompute.
          </p>
        </Part>

        <Part id="composition" title="How the counted capital is composed">
          <p>
            We describe the composition of disclosed capital by sector. We do not rank sectors by usefulness. The groups are our reading of each deal from its headline and stored details, assigned by hand for all {counted.length} counted deals. The database sector tag was used as a hint only. Twelve of the {counted.length} counted deals, worth about $250M or 6% of counted value, carry no database sector tag, so their group rests on our reading alone. The largest are LagRide and UBA at about $100M each. Reading those differently could move at most that amount between groups, and would not change which groups are largest. Fintech, payments and digital infrastructure can raise productivity as much as manufacturing or energy can, and this data cannot say which does more.
          </p>
          <div className="space-y-2" role="img" aria-label="Bar chart of counted dollars by sector group">
            {GROUPS.map((x) => (
              <div key={x.g} className="flex items-center gap-3 text-sm">
                <span className="w-[42%] min-w-0 sm:w-72">{x.g}, {x.n} deals</span>
                <span className="h-3 min-w-0 flex-1 rounded bg-[color:var(--line)]">
                  <span className="block h-full rounded bg-verified" style={{ width: `${Math.max((x.v / topGroup) * 100, 0.8)}%` }} />
                </span>
                <span className="w-20 text-right font-mono text-xs">${x.v >= 100 ? fmt0(x.v) : x.v.toFixed(1)}M</span>
              </div>
            ))}
          </div>
          <ul className="list-disc space-y-2 pl-5">
            <li><b className="text-[color:var(--text)]">Debt is {pct(DEBT, TOTAL)} of the dollars.</b> Debt is ${fmt0(DEBT)}M across {counted.filter((r) => r.type === "Debt").length} deals. Equity is ${fmt0(EQUITY)}M across {counted.filter((r) => r.type === "Equity").length}. Equity deals are most of the count and a small share of the value.</li>
            <li><b className="text-[color:var(--text)]">Bank on-lending lines are a distinct channel.</b> Facilities to Sterling Bank, Development Bank of Nigeria, Bank of Industry and NEXIM total ${fmt0(counted.filter((r) => ["Sterling Bank", "Development Bank of Nigeria", "Bank of Industry", "NEXIM"].includes(r.target)).reduce((s, r) => s + r.countedM, 0))}M. The capital reaches firms through the banks, and we have not traced end use.</li>
            <li><b className="text-[color:var(--text)]">Stated purposes tell part of the story.</b> Where an article gives a use, such as a highway, a fertiliser expansion, refinancing of an acquisition, fleet purchase or SME lending, it is shown in the register. Many records state none.</li>
          </ul>
          <p>
            We hold no jobs data. The report makes no claim about employment, wages or output, and the composition above should not be read as an estimate of any of them.
          </p>
        </Part>

        <Part id="financiers" title="Who is financing">
          <p>
            Each row shows the whole value of the deals a financier appears on. A syndicated loan, a co-investment or a multi-investor round is a single deal, so rows overlap and must not be added. The total counted value is ${fmt0(TOTAL)}M, not the sum of the column.
          </p>
          <Table
            head={["Financier type", "Deals", "Deal value $M", "Share of counted value"]}
            right={[1, 2, 3]}
            rows={[
              ["Development finance institutions, multilaterals and government agencies", String(hasCat("DFI").length), fmt0(sum(hasCat("DFI"))), pct(sum(hasCat("DFI")), TOTAL)],
              ["Commercial banks", String(hasCat("CB").length), fmt0(sum(hasCat("CB"))), pct(sum(hasCat("CB")), TOTAL)],
              ["Venture capital, private equity and private credit", String(hasCat("VC").length), fmt0(sum(hasCat("VC"))), pct(sum(hasCat("VC")), TOTAL)],
              ["Corporate and angel investors", String(hasCat("CORP").length), fmt0(sum(hasCat("CORP"))), pct(sum(hasCat("CORP")), TOTAL)],
              ["No financier named in the record", String(UNNAMED.length), fmt0(sum(UNNAMED)), pct(sum(UNNAMED), TOTAL)],
            ]}
          />
          <ul className="list-disc space-y-2 pl-5">
            <li><b className="text-[color:var(--text)]">Concentration.</b> Afreximbank is named on {AFX.length} deals whose combined value is ${fmt0(sum(AFX))}M. This is associated deal value, not the bank&apos;s attributable financing. The records name a financier on {NAMED.length} of {counted.length} counted deals, and {UNNAMED.length} deals, ${fmt0(sum(UNNAMED))}M, name none.</li>
            <li><b className="text-[color:var(--text)]">Deal value is not financier share.</b> The Lagos-Calabar highway facility is $1,100M as stored, with about $626M from First Abu Dhabi Bank and about $500M from Afreximbank in the reporting we found. A claim that Afreximbank financed ${fmt0(sum(AFX))}M would overstate its own share. Where a share is not published we do not impute one.</li>
            <li><b className="text-[color:var(--text)]">Domestic versus foreign.</b> The record does not capture investor domicile, so we do not report that split. Adding it is part of the proposed work, because it is a question a policy audience asks first.</li>
          </ul>
        </Part>

        <Part id="claim-check" title="Worked example: checking a headline claim">
          <p>
            This is an illustration of the check, run on our own figures, not on a figure published by anyone else.
          </p>
          <p className="rounded-xl border hairline border-l-2 bg-[color:var(--panel)] p-4 text-sm text-[color:var(--text)]">
            Claim: &ldquo;Nigerian companies attracted ${bn(NAIVE)} billion in confirmed financing announcements over twelve months.&rdquo;
          </p>
          <Table
            head={["What the check returns", "Result for this claim"]}
            rows={[
              ["The source of the claim", `The sum of ${rows.length} confirmed records in our database, each linked in the register.`],
              ["Records that support it", `${counted.length} records support ${`$${fmt0(TOTAL)}M`}. ${aside.length} do not, for the reasons in the reconciliation.`],
              ["Duplicates and inconsistencies", "Two loan reports were duplicates and were merged by a rule at ingest. A round reported as a cumulative total was reduced to its new money in two cases. One record carried the wrong country and one carried the wrong headline."],
              ["Announced versus completed", `Every counted amount is announced or reported. ${counted.filter((r) => /Commitment|Approved|Offer/.test(r.status)).length} counted deals are commitments or approvals. None is established as disbursed.`],
              ["Amount that can be substantiated", `$${fmt0(TOTAL)}M as announced financing into Nigerian companies, or ${pct(TOTAL, NAIVE)} of the headline.`],
              ["What remains uncertain", `Independence of coverage, closing and disbursement, end use, and ${fmt0(64 + 15 + 15 + 11)} further records in the period that are not counted: 64 not yet checked, 15 unreadable, 11 in conflict with their article and 15 unconfirmed because the article states no amount to compare.`],
            ]}
          />
          <p>
            A claim check does not certify that money was received. Where our sources establish only that a deal was announced, the check says so.
          </p>
        </Part>

        <Part id="context" title="Macroeconomic context, not evidence of investment">
          <p>
            These indicators describe the financing environment. They are not evidence that private investment is rising or falling, and no deal above depends on them. The indicators come from the World Bank&apos;s World Development Indicators, retrieved 18 December 2026. The observation year differs by series, and coverage is the number of the 54 African countries in our indicator set with a value.
          </p>
          <Table head={["Indicator", "Nigeria, latest observation", "Countries with data", "Earlier values"]} rows={MACRO.map((m) => [m[0], m[1], m[2], m[3]])} right={[2]} />
          <p className="text-xs text-[color:var(--dim)]">
            Official development assistance, external debt service and government revenue help explain the financing environment. Aid data lag by about two years. The revenue series has no Nigerian value, so we show it as missing instead of filling it.
          </p>
        </Part>

        <Part id="register" title="Evidence: every record reviewed">
          <NigeriaEvidenceRegister rows={rows} />
        </Part>

        <Part id="status" title="Records we did not count">
          <p>
            The counts below are for Nigerian equity and debt records announced in the same period. Only confirmed records are used above. The others carry amounts we have not verified and are never added to any figure.
          </p>
          <Table
            head={["Status", "Records", "With an amount", "Why it is not counted"]}
            right={[1, 2]}
            rows={[
              [<b key="c">Confirmed (reviewed above)</b>, "71", "71", "The article states the same amount and names the company. Then reviewed by hand as described."],
              ["Conflict", "11", "9", "The article contradicts the stored amount, target or deal type. Needs review."],
              ["Unreadable", "15", "12", "The article could not be read."],
              ["Not yet checked", "64", "19", "The check has not run."],
              ["Unconfirmed", "15", "3", "The article states no amount to compare."],
            ]}
          />
          <p>
            Fifteen of the records are unconfirmed because the article states no amount to compare, which is a gap in the source and not a conflict. The unchecked and conflicting records together hold large announced amounts, so the counted figure is a floor on what can be substantiated today and not an estimate of true flows.
          </p>
        </Part>

        <Part id="method" title="Methodology and limitations">
          <ul className="list-disc space-y-2 pl-5">
            <li><b className="text-[color:var(--text)]">Scope.</b> Equity and debt transactions in Nigeria announced 17 December 2025 to 17 December 2026, with a stated amount, after removing duplicates and records excluded by ingest rules.</li>
            <li><b className="text-[color:var(--text)]">Confirmed means an article check.</b> The check reads the article behind a record and finds the stored amount and company name with no conflict flags. It is not an official filing and not a second independent outlet.</li>
            <li><b className="text-[color:var(--text)]">Hand review.</b> Every record above $10 million was classified by hand from its headline and stored details. The largest were checked against further public reporting. Where reporting changed a record, the change is stated in its note.</li>
            <li><b className="text-[color:var(--text)]">Currency.</b> Naira amounts are converted at the rate stored on the record.</li>
            <li><b className="text-[color:var(--text)]">Announced is not committed or disbursed.</b> This report cannot show that funds moved. It does not describe any amount as received.</li>
            <li><b className="text-[color:var(--text)]">Disclosed deals only.</b> Undisclosed amounts, government budgets, bank balance-sheet lending and foreign direct investment that is not announced are outside the sample, so totals understate real flows. Reported inflows and announced investment are different things and should not be compared directly.</li>
            <li><b className="text-[color:var(--text)]">No outcome data.</b> We hold no jobs, output or productivity data. The report makes no claim about them.</li>
            <li><b className="text-[color:var(--text)]">Coverage.</b> Records come from public news and press releases, with better coverage of English-language and technology press. Across all Nigerian records about a third have no database sector tag. Among the {counted.length} counted deals, 12 do not (about $250M, 6% of counted value), and their group is our reading of the deal.</li>
            <li><b className="text-[color:var(--text)]">Snapshot.</b> Figures are fixed as of 18 December 2026. Linked record pages are live and may be updated after publication. Two of the report-level exclusions, the Lobito Corridor country and the Main Pass IV rig contract, were later fixed at source by ingest rules, so those records now show Angola and an excluded status. The snapshot and every figure in it are unchanged.</li>
          </ul>
          <p>
            The wider method for extraction, confirmation and scoring is in the <a className="text-verified hover:underline" href="/methodology">platform methodology</a>.
          </p>
        </Part>

        {proposal && (
          <Part id="pilot" title="Proposed pilot">
            <p>
              This section is a proposal. It is not part of the research findings above and nothing in it has been agreed.
            </p>
            <h3 className="h3 pt-1 text-[color:var(--text)]">1. A quarterly Nigeria evidence brief</h3>
            <p>
              A short, repeatable brief each quarter in the format above: counted deals, the reconciliation from headline to counted, composition by sector and instrument, the financier map, and macro context with observation years. It would be timed so that the Group&apos;s analysts have a checked figure before an outlook or a policy commission cites one.
            </p>
            <h3 className="h3 pt-1 text-[color:var(--text)]">2. Capital Evidence Verification Service</h3>
            <p>
              The Group sends an investment claim or figure it intends to cite. We return the originating source, the underlying transactions, the records that support the figure, duplicates and inconsistencies, announced versus completed amounts, the amount that can be substantiated, what remains uncertain, and a citation-ready explanation.
            </p>
            <Table
              head={["Review type", "Scope", "Proposed turnaround"]}
              rows={[
                ["Single claim", "One investment claim, deal or figure tied to named transactions.", "Five working days, to be agreed"],
                ["Aggregate reconciliation", "A total or series, such as national investment in a period, reconciled to its transactions.", "Scoped and agreed separately"],
              ]}
            />
            <p>
              We do not certify that money was received. Where our sources establish only that a deal was announced, the review says so, and it states which of the evidence levels above each supporting record has reached.
            </p>
            <h3 className="h3 pt-1 text-[color:var(--text)]">3. What we would need</h3>
            <ul className="list-disc space-y-1 pl-5">
              <li>One named reviewer at the Group for method and classification.</li>
              <li>The first claims the Group would like checked, so the service is tested on real use.</li>
              <li>Feedback on each brief draft within a stated period.</li>
            </ul>
            <p>Fees, deliverable rights and attribution would be set out in a separate one-page scope after a first conversation.</p>
          </Part>
        )}

        <section id="collaborate" aria-labelledby="collaborate-title" className="border-t hairline pt-10">
          <h2 id="collaborate-title" className="h3 text-[1.375rem]">Research collaboration</h2>
          <p className="mt-4 max-w-2xl text-[0.9375rem] leading-relaxed text-[color:var(--muted)]">
            We welcome corrections, data requests and collaboration with research institutions, universities, foundations and policy organisations. We can extend this series, add investor domicile and use-of-proceeds coding, or check a figure you plan to cite.
          </p>
          <div className="mt-6 flex flex-wrap items-center gap-4">
            <a href={CONTACT_HREF} className="btn btn-primary">Contact us about research collaboration</a>
            <a href={`mailto:${CONTACT_EMAIL}?subject=${encodeURIComponent("Research collaboration: Nigeria capital evidence report")}`} className="text-sm text-verified hover:underline">{CONTACT_EMAIL}</a>
          </div>
          <p className="mt-8 text-xs leading-5 text-[color:var(--dim)]">
            Suggested citation: Deal Intelligence (2026). {TITLE}. {proposal ? "Sample report" : "Research report"}, {PDF_NOTE.toLowerCase()}. deal-intelligence.app{path}
          </p>
        </section>
      </Container>
    </PublicPage>
  );
}
