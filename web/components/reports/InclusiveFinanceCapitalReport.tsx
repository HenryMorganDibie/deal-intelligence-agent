import type { ReactNode } from "react";
import { InclusionEvidenceRegister } from "../InclusionEvidenceRegister";
import { PublicPage } from "../PublicPage";
import { Container } from "../primitives";
import {
  COUNTRIES, INCLUSION_ROWS, G_BANK, G_CREDIT, G_INS, G_OTHER, G_PAY,
  X_DUP, X_FUND, X_GUARANTEE, X_NOTFIN, X_PROPOSED, X_PROVIDER, X_UNVERIFIED,
} from "../../lib/inclusive-finance-data";
import { CONTACT_EMAIL } from "../../lib/site";

const rows = INCLUSION_ROWS;
const counted = rows.filter((r) => !r.excluded);
const aside = rows.filter((r) => r.excluded);
const sum = (xs: { countedM: number }[]) => xs.reduce((s, r) => s + r.countedM, 0);
const sumReported = (xs: { reportedM: number }[]) => xs.reduce((s, r) => s + r.reportedM, 0);
const fmt = (x: number) => x.toLocaleString("en-US", { minimumFractionDigits: 0, maximumFractionDigits: 1 });
const fmt0 = (x: number) => Math.round(x).toLocaleString("en-US");
const bn = (x: number) => (x / 1000).toFixed(2);
const pct = (a: number, b: number) => `${Math.round((a / b) * 100)}%`;

const TOTAL = sum(counted);
const NAIVE = sumReported(rows);
const ADJ = sumReported(counted) - TOTAL;
const DEBT = sum(counted.filter((r) => r.type === "Debt")) + counted.reduce((s, r) => s + (r.type === "Mixed" && r.debtM ? r.debtM : 0), 0);
const EQUITY = sum(counted.filter((r) => r.type === "Equity")) + counted.reduce((s, r) => s + (r.type === "Mixed" && r.equityM ? r.equityM : 0), 0);
const UNSPLIT = TOTAL - DEBT - EQUITY;
const UNSPLIT_N = counted.filter((r) => (r.type === "Mixed" && !r.debtM) || r.type === "Not stated").length;
const TOP5 = [...counted].sort((a, b) => b.countedM - a.countedM).slice(0, 5);
const SMALL = counted.filter((r) => r.countedM < 5);
const MEDIAN = (() => {
  const v = counted.map((r) => r.countedM).sort((a, b) => a - b);
  const m = Math.floor(v.length / 2);
  return v.length % 2 ? v[m] : (v[m - 1] + v[m]) / 2;
})();
const bySet = (label: string) => aside.filter((r) => r.excluded === label);
const HAND = counted.filter((r) => r.hand);
const MULTI2 = counted.filter((r) => r.publishers >= 2).length;
const MULTI3 = counted.filter((r) => r.publishers >= 3).length;
const SINGLE = counted.filter((r) => r.publishers === 1).length;
const STATUS_WEAK = counted.filter((r) => /approval|up to|Up to|first tranche|part committed|subject to|Commitments/.test(r.status));

const GROUPS = Array.from(new Set(counted.map((r) => r.group))).map((g) => {
  const d = counted.filter((r) => r.group === g);
  return { g, n: d.length, v: sum(d), h: d.filter((r) => r.hand).length };
}).sort((a, b) => b.v - a.v);
const hasCat = (c: string) => counted.filter((r) => r.cats.includes(c));
const UNNAMED = counted.filter((r) => r.cats.length === 0);
const COVER = Array.from(new Set(counted.map((r) => r.country))).map((c) => {
  const d = counted.filter((r) => r.country === c);
  return { c, name: COUNTRIES[c] ?? c, n: d.length, v: sum(d) };
}).sort((a, b) => b.v - a.v);
const TOP3_COUNTRIES = COVER.slice(0, 3);
const TOP3_V = TOP3_COUNTRIES.reduce((a, c) => a + c.v, 0);
const CLASSIFIED = counted.filter((r) => r.group !== G_OTHER);

export const IF_REPORT_TITLE = "Where capital reaches African financial service providers: an evidence-graded register";
export const IF_REPORT_DESCRIPTION = `A research report on ${counted.length} checked financing deals into African financial service providers announced between 17 December 2025 and 17 December 2026, separating what was announced from what the evidence supports. Method, limits, every source and every exclusion included.`;

const TITLE = IF_REPORT_TITLE;
const CONTACT_HREF = "/contact?topic=data#form";
const CSV = "/reports/inclusive-finance-capital-evidence-v1.csv";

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
  ["Matched to a company and amount", "The record names a financial service provider, an amount and a date, and each was read by an analyst.", `${counted.length} of ${counted.length}`, "Current coverage"],
  ["Checked by hand against a further source", "An analyst compared the record with at least one further public source, such as the issuer's release, a lender's project page or a second outlet, and corrected it where they differed.", `${HAND.length} of ${counted.length}, ${pct(sum(HAND), TOTAL)} of counted dollars`, "Current coverage"],
  ["Reported by several publishers", "Two or more distinct publishers carry the record. This is an upper bound on corroboration, because publishers often share one press release.", `${MULTI2} with two or more, ${MULTI3} with three or more, ${SINGLE} with one`, "Current coverage"],
  ["Independently corroborated", "At least two sources with separate origins support the record. Requires comparing originating releases, bylines and wording.", "Not yet assessed at scale", "Pilot capability"],
  ["Committed", "Documentary evidence supports a binding commitment.", "Not covered", "Future capability"],
  ["Disbursed", "Documentary evidence supports funds actually transferred.", "Not covered", "Future capability"],
];

const SET_ASIDE_TEXT: [string, string][] = [
  [X_PROVIDER, "a sovereign loan, a cumulative programme total and a trade finance syndication"],
  [X_FUND, "capital raised by funds, which reaches providers only later"],
  [X_GUARANTEE, "a guarantee stored as equity"],
  [X_NOTFIN, "a power company, a property company, a car marketplace and a gold miner, each tagged fintech or lending"],
  [X_DUP, "two old rounds stored with a 2025 or 2026 date, and two duplicates of other records"],
  [X_PROPOSED, "a raise target stated in an interview"],
  [X_UNVERIFIED, "records we did not read against a further source, or whose article link did not match"],
];

/**
 * "proposal" is the version prepared for the Center for Financial Inclusion: a proposal cover, a status notice, the Center's own
 * published context and a proposed pilot.
 * "standard" is the same research as a plain report, with no named counterparty and no proposal framing.
 */
export function InclusiveFinanceCapitalReport({ variant, path, pdf }: { variant: "proposal" | "standard"; path: string; pdf: string }) {
  const proposal = variant === "proposal";
  const topGroup = GROUPS[0].v;
  const dfi = hasCat("DFI");
  const vc = hasCat("VC");
  const cb = hasCat("CB");
  const corp = hasCat("CORP");
  return (
    <PublicPage>
      <Container className="max-w-4xl pb-24 pt-16 sm:pt-24">
        {proposal && (
          <div className="rounded-2xl border hairline bg-[color:var(--panel)] p-6 sm:p-8">
            <p className="eyebrow">Proposed research collaboration with the Center for Financial Inclusion</p>
            <p className="h2 mt-3 !text-[clamp(1.6rem,1.1rem+2vw,2.5rem)]">The Inclusive Finance Capital Evidence Series</p>
            <p className="lede mt-4 max-w-2xl">
              A proposed pilot: a quarterly, evidence-graded brief on the investment and debt reaching financial service providers across Africa, a map of where that capital does not reach, and a service that checks a funding figure against its underlying transactions before it is cited.
            </p>
            <p role="note" className="mt-6 rounded-lg border border-[color:var(--line-strong)] px-4 py-3 text-xs leading-5 text-[color:var(--muted)]">
              <b className="text-[color:var(--text)]">Status: proposal for discussion.</b> Prepared by Deal Intelligence. The Center for Financial Inclusion and Accion have not reviewed, endorsed or approved this document, and no part of it should be read as a statement by or on behalf of either.
            </p>
          </div>
        )}
        <p className={proposal ? "eyebrow mt-14" : "eyebrow"}>{proposal ? "Deal Intelligence sample report" : "Deal Intelligence research report"}</p>
        <h1 className="h2 mt-5 !text-[clamp(1.9rem,1.2rem+2.6vw,3rem)]">{TITLE}</h1>
        <dl className="mt-6 grid gap-x-8 gap-y-2 text-sm sm:grid-cols-2">
          <div className="flex gap-2"><dt className="text-[color:var(--dim)]">Author</dt><dd>Deal Intelligence research, Deal Intelligence</dd></div>
          <div className="flex gap-2"><dt className="text-[color:var(--dim)]">Published</dt><dd>19 December 2026, version 1</dd></div>
          <div className="flex gap-2"><dt className="text-[color:var(--dim)]">Coverage</dt><dd>Announcements from 17 December 2025 to 17 December 2026</dd></div>
          <div className="flex gap-2"><dt className="text-[color:var(--dim)]">Access</dt><dd>Free to read, no account needed</dd></div>
          {proposal && <div className="flex gap-2"><dt className="text-[color:var(--dim)]">Status</dt><dd>Proposal for discussion, not endorsed by any third party</dd></div>}
        </dl>

        <p className="mt-6 flex flex-wrap items-center gap-x-5 gap-y-2 text-sm print:hidden">
          <a className="btn" href={pdf} download>Download PDF, version 1</a>
          <a className="text-verified hover:underline" href={CSV} download>Download the register as CSV</a>
        </p>
        <p className="mt-2 text-xs text-[color:var(--dim)]">The PDF and CSV are fixed at version 1, 19 December 2026. The CSV lists all {rows.length} records reviewed, the decision on each and the source we relied on.</p>

        <p className="lede mt-8 max-w-3xl">
          Reading {rows.length} candidate records at face value gives ${bn(NAIVE)} billion of announced investment and debt for African financial service providers over twelve months. After review, ${bn(TOTAL)} billion across {counted.length} deals can be counted, which is {pct(TOTAL, NAIVE)} of the headline sum. The rest was not capital raised by a provider, was a duplicate or an old round stored with a new date, or could not be verified. Of the counted amount, {pct(DEBT, TOTAL)} is debt, and {pct(sum(dfi), TOTAL)} sits on deals that name a development finance institution or multilateral.
        </p>
        <p className="mt-4 max-w-3xl text-sm leading-6 text-[color:var(--muted)]">
          Every amount here is an announced figure. None of it is established as committed or disbursed. The report grades each deal by the evidence behind it and says what the evidence does not show. It covers investment and debt only. It does not measure grants or donor funding.
        </p>
        <div className="mt-8 grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
          <Stat value={`$${bn(TOTAL)}bn`} label={`Counted after review, ${counted.length} deals`} />
          <Stat value={`$${bn(NAIVE)}bn`} label={`Headline sum of ${rows.length} candidate records`} />
          <Stat value={pct(DEBT, TOTAL)} label="of counted dollars are debt" />
          <Stat value={`${COVER.length} of 54`} label="African countries with a counted deal" />
        </div>
        <ul className="mt-6 list-disc space-y-2 pl-5 text-sm leading-6">
          <li><b className="text-[color:var(--text)]">Five deals are {pct(sum(TOP5), TOTAL)} of the dollars.</b> {TOP5.map((r) => r.target).join(", ")} total ${fmt0(sum(TOP5))}M. The other {counted.length - 5} deals share ${fmt0(TOTAL - sum(TOP5))}M.</li>
          <li><b className="text-[color:var(--text)]">The median counted deal is ${fmt(MEDIAN)}M, and {SMALL.length} of {counted.length} deals are under $5M.</b> Together those {SMALL.length} deals hold ${fmt0(sum(SMALL))}M, or {pct(sum(SMALL), TOTAL)} of counted value. Most of the activity is small and equity-funded, and most of the dollars are large and debt-funded.</li>
          <li><b className="text-[color:var(--text)]">Three countries hold {pct(TOP3_V, TOTAL)} of counted value.</b> {TOP3_COUNTRIES.map((c) => c.name).join(", ")} lead. The other {COVER.length - 3} countries with a counted deal share ${fmt0(TOTAL - TOP3_V)}M, and {54 - COVER.length} African countries have none in this sample.</li>
        </ul>
        <p className="mt-4 text-xs text-[color:var(--dim)]">
          This report covers disclosed deals only and is not investment advice. Every figure traces to a record you can open below. It does not measure client outcomes, reach or the number of people served.
        </p>

        <Part id="question" title="Research question">
          <p className="rounded-xl border hairline border-l-2 bg-[color:var(--panel)] p-4 text-base leading-snug text-[color:var(--text)]">
            How much of the investment and debt announced for African financial service providers can be substantiated from public evidence, how is it composed by customer segment, instrument and financier, where does it go, and how much does the headline figure change once each record is checked?
          </p>
          <p>
            The report answers descriptively, from {rows.length} candidate records. It separates three things that are often run together: the status of a transaction, the verification of its source, and the corroboration of the claim.
          </p>
        </Part>

        <Part id="ladder" title="The evidence ladder">
          <p>
            A completed transaction can have weak public evidence, and an announced one can have excellent evidence. We therefore grade the evidence for a record and report the transaction status as a separate field. Each rung below says what it establishes and nothing more.
          </p>
          <Table head={["Evidence level", "What it establishes", "Counted deals at this level", "Status"]} rows={LADDER.map((l) => [<b key={l[0]}>{l[0]}</b>, l[1], l[2], l[3]])} />
          <p>
            <b className="text-[color:var(--text)]">Transaction status</b> is recorded in the register as reported. {STATUS_WEAK.length} counted deals are described as an approval, an upper limit, a first tranche, a partly committed facility or a round subject to regulatory approval, so their full amounts are not yet in hand. Everything else is reported as signed, closed or issued, which is the publisher&apos;s statement and not a document we have seen.
          </p>
          <p>
            <b className="text-[color:var(--text)]">Independence.</b> Two outlets are not two sources if both reproduced one press release. {SINGLE} counted deals have a single publisher. For the rest, the publisher count is a ceiling. We have not yet compared originating releases at scale, and we do not label any record independently corroborated.
          </p>
        </Part>

        <Part id="reconciliation" title="From the headline sum to the counted figure">
          <p>The sum of all {rows.length} candidate records is ${fmt0(NAIVE)}M. This is the figure a naive extract would report. The table shows what moves out of it, and why.</p>
          <Table
            head={["Step", "Records", "$M"]}
            right={[1, 2]}
            rows={[
              [<b key="a">Candidate records, as reported</b>, String(rows.length), fmt0(NAIVE)],
              ...SET_ASIDE_TEXT.map(([label, why]) => {
                const s = bySet(label);
                return [`${label}: ${why}`, String(s.length), `-${fmt0(sumReported(s))}`];
              }),
              ["Amounts reduced to the figure the sources support: Zanaco ($105M to $35M), NALA (up to $50M to the first $25M tranche), Lula ($21M press figure to the $10M committed) and Equity Bank, net of two small upward corrections", String(counted.filter((r) => r.reportedM !== r.countedM).length), `-${fmt0(ADJ)}`],
              [<b key="z">Counted</b>, String(counted.length), fmt0(TOTAL)],
            ]}
          />
          <p>
            None of these decisions was applied to the database by hand. Systematic defects, such as an old round stored with a new date, are fixed by rules at ingest. The decisions above are report-level and each is listed in the register with its reason, so a reader can disagree and recompute.
          </p>
        </Part>

        <Part id="composition" title="How the counted capital is composed">
          <p>
            We describe the composition of disclosed capital by the customer segment a provider serves, read from each record. We do not rank segments by importance, and this report does not adopt any institution&apos;s taxonomy. {CLASSIFIED.length} of {counted.length} counted deals could be placed from the record alone. The other {counted.length - CLASSIFIED.length}, worth ${fmt0(sum(counted.filter((r) => r.group === G_OTHER)))}M, are shown as not classified instead of being guessed. Mapping them to a segment taxonomy that the reader chooses is part of the proposed work.
          </p>
          <div className="space-y-2" role="img" aria-label="Bar chart of counted dollars by segment group">
            {GROUPS.map((x) => (
              <div key={x.g} className="flex items-center gap-3 text-sm">
                <span className="w-[42%] min-w-0 sm:w-80">{x.g}, {x.n} deals</span>
                <span className="h-3 min-w-0 flex-1 rounded bg-[color:var(--line)]">
                  <span className="block h-full rounded bg-verified" style={{ width: `${Math.max((x.v / topGroup) * 100, 0.8)}%` }} />
                </span>
                <span className="w-20 text-right font-mono text-xs">${x.v >= 100 ? fmt0(x.v) : x.v.toFixed(1)}M</span>
              </div>
            ))}
          </div>
          <ul className="list-disc space-y-2 pl-5">
            <li><b className="text-[color:var(--text)]">Debt is {pct(DEBT, TOTAL)} of the dollars.</b> Debt is ${fmt0(DEBT)}M and equity is ${fmt0(EQUITY)}M. A further ${fmt0(UNSPLIT)}M across {UNSPLIT_N} deals is mixed or has no stated instrument and is not split, because the sources do not split it. Equity deals are most of the count and a small share of the value.</li>
            <li><b className="text-[color:var(--text)]">Banks and lenders are the largest channel.</b> {GROUPS.find((x) => x.g === G_BANK)?.n} on-lending and capital lines to banks and microfinance lenders hold ${fmt0(GROUPS.find((x) => x.g === G_BANK)?.v ?? 0)}M. The capital reaches households and firms through those institutions, and we have not traced end use.</li>
            <li><b className="text-[color:var(--text)]">Payments and wallets lead in deal count.</b> {GROUPS.find((x) => x.g === G_PAY)?.n} deals worth ${fmt0(GROUPS.find((x) => x.g === G_PAY)?.v ?? 0)}M. Insurance is the smallest group, {GROUPS.find((x) => x.g === G_INS)?.n} deals worth ${fmt0(GROUPS.find((x) => x.g === G_INS)?.v ?? 0)}M. Consumer and small business credit from non-bank lenders holds ${fmt0(GROUPS.find((x) => x.g === G_CREDIT)?.v ?? 0)}M.</li>
          </ul>
          <p>
            We hold no client or outcome data. The report makes no claim about how many people are served, at what price, or with what result, and the composition above should not be read as an estimate of reach.
          </p>
        </Part>

        <Part id="financiers" title="Who is financing">
          <p>
            Each row shows the whole value of the deals a type of financier appears on. A syndicated facility, a co-investment or a multi-investor round is a single deal, so rows overlap and must not be added. The total counted value is ${fmt0(TOTAL)}M, not the sum of the column.
          </p>
          <Table
            head={["Financier type", "Deals", "Deal value $M", "Share of counted value"]}
            right={[1, 2, 3]}
            rows={[
              ["Development finance institutions, multilaterals and government agencies", String(dfi.length), fmt0(sum(dfi)), pct(sum(dfi), TOTAL)],
              ["Commercial banks", String(cb.length), fmt0(sum(cb)), pct(sum(cb), TOTAL)],
              ["Venture capital, private equity, private credit and impact funds", String(vc.length), fmt0(sum(vc)), pct(sum(vc), TOTAL)],
              ["Corporate and angel investors", String(corp.length), fmt0(sum(corp)), pct(sum(corp), TOTAL)],
              ["No financier named in the record", String(UNNAMED.length), fmt0(sum(UNNAMED)), pct(sum(UNNAMED), TOTAL)],
            ]}
          />
          <ul className="list-disc space-y-2 pl-5">
            <li><b className="text-[color:var(--text)]">Public and development capital is most of the money.</b> {dfi.length} deals naming a development institution or multilateral hold ${fmt0(sum(dfi))}M, which is {pct(sum(dfi), TOTAL)} of counted value. That is the value of those whole deals, not the institutions&apos; own contribution. In Axis, for example, the EBRD led a $34.5M round with other investors.</li>
            <li><b className="text-[color:var(--text)]">Private capital is most of the deals.</b> {vc.length} deals name a venture, private equity, private credit or impact investor. They are mostly small equity rounds.</li>
            <li><b className="text-[color:var(--text)]">Deal value is not financier share.</b> Where a share is not published we do not impute one. Investor lists on stored records are sometimes incomplete or wrong. For Moment the stored list omits the lead investor, so the register uses the reported list.</li>
            <li><b className="text-[color:var(--text)]">Domestic versus foreign.</b> The record does not capture investor domicile, so we do not report that split. Adding it is part of the proposed work.</li>
          </ul>
        </Part>

        <Part id="where" title="Where the capital goes, and where it does not">
          <p>
            {COVER.length} of the 54 African countries have at least one counted deal. The table lists each. {TOP3_COUNTRIES.map((c) => c.name).join(", ")} hold {pct(TOP3_V, TOTAL)} of counted value. The remaining {54 - COVER.length} countries have none in this sample.
          </p>
          <Table
            head={["Country", "Counted deals", "Counted $M", "Share of counted value"]}
            right={[1, 2, 3]}
            rows={COVER.map((c) => [c.name, String(c.n), fmt0(c.v), pct(c.v, TOTAL)])}
          />
          <p>
            Absence from this table is not evidence that no capital reached a country. Our sources are public news and press releases, with stronger coverage of English-language and technology press, and we did not search each country&apos;s national sources. The table shows where disclosed, checkable capital is visible, which is the question a funder deciding where to look needs answered first.
          </p>
        </Part>

        {proposal && (
          <Part id="context" title="What the Center has said publicly, and where this report fits">
            <p>
              In its article <i>Financial Inclusion in 2026: Progress, Funding Shifts, and the Next Phase of the Sector</i>, published 23 December 2025, Edoardo Totolo and Nata&scaron;a Goronja describe a sector adjusting to a contraction in donor funding. We quote only what the article says.
            </p>
            <Table
              head={["The article says", "What this report can and cannot add"]}
              rows={[
                [
                  <span key="1">Financial sustainability &ldquo;will be expected to rely more heavily on investment activity&rdquo;, and investment capital &ldquo;is likely to play a more central role over time&rdquo;.</span>,
                  "This report measures one slice of that investment activity: disclosed equity and debt into providers, checked deal by deal. It is a floor, not a market size, and it cannot measure grants or donor funding.",
                ],
                [
                  <span key="2">Last-mile work and long-tail small markets &ldquo;may struggle to attract sustained attention&rdquo;.</span>,
                  `The coverage table shows ${COVER.length} of 54 countries with a counted deal, and ${pct(TOP3_V, TOTAL)} of value in three countries. A quarterly version would show whether that moves.`,
                ],
                [
                  <span key="3">&ldquo;What the sector has graduated into remains unclear.&rdquo;</span>,
                  "A checked, dated, public register of who is investing, in what instrument, in which segment and country, is one input to answering that. It does not answer it alone.",
                ],
              ]}
            />
            <p>
              As we read it, the article is qualitative and does not quantify investment flows by investor type. A quarterly, evidence-graded count would give its arguments a number to stand on, with the caveats stated. We do not claim that the Center lacks such data internally, and we have not seen its own datasets or the earlier funding research it has published.
            </p>
          </Part>
        )}

        <Part id="claim-check" title="Worked example: checking a headline claim">
          <p>
            This is an illustration of the check, run on our own figures, not on a figure published by anyone else.
          </p>
          <p className="rounded-xl border hairline border-l-2 bg-[color:var(--panel)] p-4 text-sm text-[color:var(--text)]">
            Claim: &ldquo;African financial service providers attracted ${bn(NAIVE)} billion of announced investment and debt over twelve months.&rdquo;
          </p>
          <Table
            head={["What the check returns", "Result for this claim"]}
            rows={[
              ["The source of the claim", `The sum of ${rows.length} candidate records in our database, each linked in the register.`],
              ["Records that support it", `${counted.length} records support $${fmt0(TOTAL)}M. ${aside.length} do not, for the reasons in the reconciliation.`],
              ["Duplicates and inconsistencies", `${bySet(X_DUP).length} records were duplicates or old rounds stored with a new date, among them two insurer rounds from 2023 and January 2025 that carried 2026 and December 2025 dates. One record carried the wrong country. Several stored investor lists were incomplete.`],
              ["Announced versus completed", `Every counted amount is announced or reported. ${STATUS_WEAK.length} counted deals are approvals, upper limits, first tranches or subject to approval. None is established as disbursed.`],
              ["Amount that can be substantiated", `$${fmt0(TOTAL)}M as announced financing into African financial service providers, or ${pct(TOTAL, NAIVE)} of the headline.`],
              ["What remains uncertain", `Independence of coverage, closing and disbursement, end use, and ${counted.length - HAND.length} counted deals that were not checked against a further source. Providers that our sector tags and keywords did not catch are not in the pool.`],
            ]}
          />
          <p>
            A claim check does not certify that money was received. Where our sources establish only that a deal was announced, the check says so.
          </p>
        </Part>

        <Part id="register" title="Evidence: every record reviewed">
          <InclusionEvidenceRegister rows={rows} />
        </Part>

        <Part id="method" title="Methodology and limitations">
          <ul className="list-disc space-y-2 pl-5">
            <li><b className="text-[color:var(--text)]">Scope.</b> Equity, debt and fund-raise records for an African country announced 17 December 2025 to 17 December 2026, with a stated amount of at least $100,000, that our database tags fintech or insurance or whose headline carries a financial-services keyword such as microfinance, SME lending, payments, wallet, remittance, lender, securitisation or buy now pay later. Duplicates merged by ingest rules and records excluded by ingest rules are not in the pool.</li>
            <li><b className="text-[color:var(--text)]">The pool undercounts.</b> About {fmt0(2055)} African records have no sector tag at all, and the keyword filter is blunt. A provider whose record carries no tag and no keyword is missing. The counted figure is a floor on what can be substantiated, not an estimate of true flows.</li>
            <li><b className="text-[color:var(--text)]">Hand review.</b> Every record above $10 million was read by an analyst, and the largest were checked against further public reporting. {HAND.length} of {counted.length} counted deals were checked by hand. The rest are shown with the sources that carry them and are marked as not checked. Where reporting changed a record, the change is stated in its note.</li>
            <li><b className="text-[color:var(--text)]">Counting rule.</b> Where a source states a committed or first tranche, that is counted. Otherwise the announced amount is counted. Mixed instruments are split only where the sources split them. Guarantees, currency swaps, fund closes, cumulative programme totals, acquisitions, public offerings, trade finance and sovereign loans are set aside with a stated reason. Approvals are counted and marked as approvals.</li>
            <li><b className="text-[color:var(--text)]">Dates.</b> Stored dates can be stale. Two records were old rounds carrying a recent date. Dates were checked for the larger records, and the date column in the register is the date we relied on.</li>
            <li><b className="text-[color:var(--text)]">Currency.</b> Local-currency amounts are converted at the rate stored on the record, with the figure in the local currency shown in the note where we used it.</li>
            <li><b className="text-[color:var(--text)]">Announced is not committed or disbursed.</b> This report cannot show that funds moved. It does not describe any amount as received.</li>
            <li><b className="text-[color:var(--text)]">Disclosed deals only.</b> Undisclosed amounts, grants and donor funding, government programmes, bank balance-sheet lending and investment that is not announced are outside the sample, so totals understate real flows.</li>
            <li><b className="text-[color:var(--text)]">No outcome data.</b> We hold no data on clients served, prices, repayment or social outcomes. The report makes no claim about them.</li>
            <li><b className="text-[color:var(--text)]">Snapshot.</b> Figures are fixed as of 19 December 2026. Linked record pages are live and may be updated after publication. The snapshot and every figure in it are unchanged by later updates.</li>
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
            <h3 className="h3 pt-1 text-[color:var(--text)]">1. A quarterly inclusive finance capital brief</h3>
            <p>
              A short, repeatable brief each quarter in the format above: counted deals, the reconciliation from headline to counted, composition by segment and instrument, the financier map, and the country coverage table. The segment taxonomy would be the Center&apos;s own, applied to every record, so the not classified group disappears. Investor domicile and use of proceeds would be added.
            </p>
            <h3 className="h3 pt-1 text-[color:var(--text)]">2. A last-mile coverage map</h3>
            <p>
              For each country and segment, the disclosed capital by quarter, and the list of countries and segments with none. It turns the Center&apos;s observation about small markets into a dated, checkable series, with the limits on public coverage stated on every page.
            </p>
            <h3 className="h3 pt-1 text-[color:var(--text)]">3. Capital Evidence Verification Service</h3>
            <p>
              The Center sends a funding figure or claim it intends to cite. We return the originating source, the underlying transactions, the records that support the figure, duplicates and inconsistencies, announced versus completed amounts, the amount that can be substantiated, what remains uncertain, and a citation-ready explanation.
            </p>
            <Table
              head={["Review type", "Scope", "Proposed turnaround"]}
              rows={[
                ["Single claim", "One funding claim, deal or figure tied to named transactions.", "Five working days, to be agreed"],
                ["Aggregate reconciliation", "A total or series, such as annual investment into fintech in a region, reconciled to its transactions.", "Scoped and agreed separately"],
              ]}
            />
            <p>
              We do not certify that money was received. Where our sources establish only that a deal was announced, the review says so, and it states which of the evidence levels above each supporting record has reached.
            </p>
            <h3 className="h3 pt-1 text-[color:var(--text)]">4. What we would need</h3>
            <ul className="list-disc space-y-1 pl-5">
              <li>One named reviewer at the Center for method and classification, and the Center&apos;s segment taxonomy.</li>
              <li>The first figures the Center would like checked, so the service is tested on real use.</li>
              <li>Feedback on each brief draft within a stated period.</li>
            </ul>
            <p>Fees, deliverable rights and attribution would be set out in a separate one-page scope after a first conversation.</p>
          </Part>
        )}

        <section id="collaborate" aria-labelledby="collaborate-title" className="border-t hairline pt-10">
          <h2 id="collaborate-title" className="h3 text-[1.375rem]">Research collaboration</h2>
          <p className="mt-4 max-w-2xl text-[0.9375rem] leading-relaxed text-[color:var(--muted)]">
            We welcome corrections, data requests and collaboration with research institutions, universities, foundations and policy organisations. We can extend this series, apply your segment taxonomy, add investor domicile and use-of-proceeds coding, or check a figure you plan to cite.
          </p>
          <div className="mt-6 flex flex-wrap items-center gap-4">
            <a href={CONTACT_HREF} className="btn btn-primary">Contact us about research collaboration</a>
            <a href={`mailto:${CONTACT_EMAIL}?subject=${encodeURIComponent("Research collaboration: inclusive finance capital evidence report")}`} className="text-sm text-verified hover:underline">{CONTACT_EMAIL}</a>
          </div>
          <p className="mt-8 text-xs leading-5 text-[color:var(--dim)]">
            Suggested citation: Deal Intelligence (2026). {TITLE}. {proposal ? "Sample report" : "Research report"}, version 1, 19 December 2026. deal-intelligence.app{path}
          </p>
        </section>
      </Container>
    </PublicPage>
  );
}
