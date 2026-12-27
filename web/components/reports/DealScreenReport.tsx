import type { ReactNode } from "react";
import { PublicPage } from "../PublicPage";
import { Container } from "../primitives";
import {
  AUDIT, SCREEN_DATE, SCREEN_FAMILIES, SCREEN_LIVE_WITH_AMOUNT, SCREEN_OUTCOMES, SCREEN_REASONS, SCREEN_TOTAL, num, pct,
} from "../../lib/deal-screen-data";

export const REPORT_TITLE = "How much African deal reporting is a deal? A measured screen of 6,757 collected records";
export const REPORT_DESCRIPTION =
  "Of 6,757 records collected from public reporting on African transactions, 68% remain live after screening, about one in five was excluded and one in ten was a duplicate. An early audit of 100 sampled records found about four in five live records were real deals and about one in four exclusions was wrong. Counts, errors and limits, with the data.";

const csvPath = "/reports/african-deal-data-quality-2026-v1.csv";
const pdfStandard = "/reports/african-deal-data-quality-2026-v1.pdf";
const pdfProposal = "/reports/african-deal-data-quality-afreximbank-v1.pdf";

function Part({ id, title, children }: { id: string; title: string; children: ReactNode }) {
  return (
    <section id={id} aria-labelledby={`${id}-title`} className="scroll-mt-24 border-t hairline py-10">
      <h2 id={`${id}-title`} className="h3 text-[1.375rem]">{title}</h2>
      <div className="mt-4 space-y-4 text-[0.9375rem] leading-relaxed text-[color:var(--muted)]">{children}</div>
    </section>
  );
}

function Table({ heads, children, min = 640 }: { heads: string[]; children: ReactNode; min?: number }) {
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

export function DealScreenReport({ variant }: { variant: "proposal" | "standard" }) {
  const proposal = variant === "proposal";
  const [live, excluded, merged] = SCREEN_OUTCOMES;
  const excludedTotal = excluded.records;
  return (
    <PublicPage>
      <Container className="max-w-5xl pb-24 pt-16 sm:pt-24">
        {proposal && (
          <div className="rounded-2xl border hairline bg-[color:var(--panel)] p-6 sm:p-8">
            <p className="eyebrow">Proposed research exchange with Afreximbank Research</p>
            <p className="h2 mt-4 !text-[clamp(1.6rem,1.1rem+2vw,2.5rem)]">Auditing the evidence behind African deal counts</p>
            <p className="lede mt-4 max-w-2xl">
              A small first step: your researchers choose a sample of records, and we show the source and the rule behind each
              decision. Where we are wrong, we fix the rule and publish the correction.
            </p>
            <p role="note" className="mt-6 rounded-lg border border-[color:var(--line-strong)] px-4 py-3 text-xs leading-5 text-[color:var(--muted)]">
              <b className="text-[color:var(--text)]">Status: proposal for discussion.</b> Prepared by Deal Intelligence.
              Afreximbank has not reviewed, endorsed or approved this proposal, and no partnership exists.
            </p>
          </div>
        )}

        <p className={proposal ? "eyebrow mt-14" : "eyebrow"}>Deal Intelligence research · Africa · Version 1.1</p>
        <h1 className="h2 mt-5 !text-[clamp(1.9rem,1.2rem+2.6vw,3rem)]">{REPORT_TITLE}</h1>
        <p className="lede mt-4 max-w-3xl">
          Headline counts of African deals are used as a measure of private capital flows. This note measures how much of what
          looks like a deal in public reporting is one. It reports counts and reasons from our own pipeline, and it states what
          has not been checked.
        </p>
        <dl className="mt-6 grid gap-x-8 gap-y-2 text-sm sm:grid-cols-2">
          <div className="flex gap-2"><dt className="text-[color:var(--dim)]">Prepared</dt><dd>{SCREEN_DATE}, version 1.1 (early audit added)</dd></div>
          <div className="flex gap-2"><dt className="text-[color:var(--dim)]">Basis</dt><dd>Deal Intelligence database, counted on {SCREEN_DATE}</dd></div>
          {proposal && <div className="flex gap-2"><dt className="text-[color:var(--dim)]">Status</dt><dd>Discussion proposal; not endorsed</dd></div>}
        </dl>

        <div className="mt-8 grid gap-3 sm:grid-cols-3">
          {SCREEN_OUTCOMES.map((o) => (
            <div key={o.label} className="rounded-xl border hairline p-4">
              <p className="h3 text-[1.75rem] tabular-nums">{pct(o.records, SCREEN_TOTAL)}</p>
              <p className="mt-1 text-xs leading-5 text-[color:var(--muted)]">{num(o.records)} records. {o.label}.</p>
            </div>
          ))}
        </div>
        <div className="mt-4 flex h-3 w-full overflow-hidden rounded-full border hairline" role="img"
          aria-label={`Of ${num(SCREEN_TOTAL)} records: ${pct(live.records, SCREEN_TOTAL)} live, ${pct(excluded.records, SCREEN_TOTAL)} excluded, ${pct(merged.records, SCREEN_TOTAL)} merged duplicates`}>
          <div style={{ width: pct(live.records, SCREEN_TOTAL) }} className="bg-[color:var(--verified)]" />
          <div style={{ width: pct(excluded.records, SCREEN_TOTAL) }} className="bg-[color:var(--line-strong)]" />
          <div style={{ width: pct(merged.records, SCREEN_TOTAL) }} className="bg-[color:var(--dim)]" />
        </div>

        <p className="mt-6 flex flex-wrap items-center gap-x-5 gap-y-2 text-sm print:hidden">
          <a className="btn" href={proposal ? pdfProposal : pdfStandard} download>Download the report (PDF)</a>
          <a className="btn" href={csvPath} download>Download the figures (CSV)</a>
        </p>

        <Part id="finding" title="What the evidence supports">
          <ul className="list-disc space-y-2 pl-5">
            <li><b className="text-[color:var(--text)]">{pct(live.records, SCREEN_TOTAL)} of collected records remain live after screening.</b> Of {num(SCREEN_TOTAL)} records collected from public reporting, {num(live.records)} are distinct and in scope under our rules. An early audit (below) found about four in five of a sample of these were real deals.</li>
            <li><b className="text-[color:var(--text)]">About one in five was excluded by rule or review.</b> {num(excluded.records)} records ({pct(excluded.records, SCREEN_TOTAL)}) were excluded, each with a recorded reason. The audit found about one in four sampled exclusions was a real deal that the rules rejected.</li>
            <li><b className="text-[color:var(--text)]">About one in ten was a second report of a transaction already counted.</b> {num(merged.records)} records ({pct(merged.records, SCREEN_TOTAL)}) were merged into another record.</li>
            <li><b className="text-[color:var(--text)]">The commonest fault is a target that is not a company.</b> Half of all exclusions ({pct(SCREEN_FAMILIES[0].records, excludedTotal)}) name a phrase, place, asset, person, figure or sentence in place of a counterparty.</li>
          </ul>
        </Part>

        <Part id="audit" title="Early audit of 100 sampled records">
          <p>
            We tested the screen on {AUDIT.date}. We drew {AUDIT.liveSample} live and {AUDIT.excludedSample} excluded records at random
            (neither merged), with a fixed seed so the draw can be repeated, shuffled them together, and judged each from its headline
            and extracted fields with the screening decision hidden.
          </p>
          <Table heads={["Sample", "Judged a real deal", "Judged not a deal", "Unclear"]} min={560}>
            <tr>
              <td className="px-4 py-3 font-medium text-[color:var(--text)]">Live ({AUDIT.liveSample} records)</td>
              <td className="px-4 py-3 font-mono text-xs tabular-nums">{AUDIT.liveDeal}</td>
              <td className="px-4 py-3 font-mono text-xs tabular-nums">{AUDIT.liveNotDeal}</td>
              <td className="px-4 py-3 font-mono text-xs tabular-nums">{AUDIT.liveUnclear}</td>
            </tr>
            <tr>
              <td className="px-4 py-3 font-medium text-[color:var(--text)]">Excluded ({AUDIT.excludedSample} records)</td>
              <td className="px-4 py-3 font-mono text-xs tabular-nums">{AUDIT.excludedDeal}</td>
              <td className="px-4 py-3 font-mono text-xs tabular-nums">{AUDIT.excludedNotDeal}</td>
              <td className="px-4 py-3 font-mono text-xs tabular-nums">{AUDIT.excludedUnclear}</td>
            </tr>
          </Table>
          <ul className="list-disc space-y-2 pl-5">
            <li><b className="text-[color:var(--text)]">Live records: about four in five were real deals.</b> {AUDIT.liveDeal} of {AUDIT.liveDeal + AUDIT.liveNotDeal} decidable records, {AUDIT.liveRate} (95% interval {AUDIT.liveInterval}). The {AUDIT.liveNotDeal} that were not deals were announced intentions, capital spending, a personal fundraiser, a non-African story or an unnamed target, so each is a rule that can be tightened.</li>
            <li><b className="text-[color:var(--text)]">Exclusions: about one in four was a real deal.</b> {AUDIT.excludedDeal} of {AUDIT.excludedDeal + AUDIT.excludedNotDeal} decidable records, {AUDIT.wrongExclusionRate} (95% interval {AUDIT.wrongExclusionInterval}). Most came from one rule: the target was recorded as a phrase (for example a currency or a figure) because extraction failed, so a real transaction was rejected on a field error and not on its substance.</li>
            <li><b className="text-[color:var(--text)]">Fields on live deals need work.</b> {AUDIT.liveFieldsRight} of the {AUDIT.liveDeal} live real deals ({AUDIT.fieldsRate}, interval {AUDIT.fieldsInterval}) had the target, buyer, investors and amount all correct.</li>
            <li><b className="text-[color:var(--text)]">Strong rules held.</b> Exclusions for grants and programmes, public spending, sovereign issues and asset purchases were mostly correct in this sample.</li>
          </ul>
          <p>
            <b className="text-[color:var(--text)]">Limits of this audit.</b> It is small: with 46 decidable records per group the intervals are
            about 12 points either side. It had one reviewer, an AI assistant used by our team, so it is not independent of the
            system&apos;s design. It judged headlines and extracted fields and did not read each source page. The unclear records,
            such as development-bank facilities, show where the definition of a deal is itself arguable; counting them all as wrong
            or all as right moves live precision between 72% and 80%. Treat this as an early test, not a measured error rate.
          </p>
          <p>
            <b className="text-[color:var(--text)]">What changes next.</b> We will correct the target-extraction exclusions and the live false-positive
            rules, draw a fresh sample, and have people outside the team re-judge part of it. The corrected figures will be published as
            version 2, whatever they show.
          </p>
        </Part>

        <Part id="families" title="Why records were excluded">
          <p>The {num(excludedTotal)} excluded records, grouped by the reason recorded against each. Groups are by keyword, so a record sits in the first group whose words match.</p>
          <Table heads={["Family of reason", "Records", "Share of exclusions", "What it covers"]} min={720}>
            {SCREEN_FAMILIES.map((f) => (
              <tr key={f.family}>
                <td className="px-4 py-3 font-medium text-[color:var(--text)]">{f.family}</td>
                <td className="px-4 py-3 font-mono text-xs tabular-nums">{num(f.records)}</td>
                <td className="px-4 py-3 font-mono text-xs tabular-nums">{pct(f.records, excludedTotal)}</td>
                <td className="px-4 py-3 text-xs leading-5">{f.detail}</td>
              </tr>
            ))}
          </Table>
          <p>The most common single reasons, as recorded:</p>
          <Table heads={["Recorded reason", "Records"]} min={560}>
            {SCREEN_REASONS.map((r) => (
              <tr key={r.reason}>
                <td className="px-4 py-3 text-xs leading-5">{r.reason}</td>
                <td className="px-4 py-3 font-mono text-xs tabular-nums">{num(r.records)}</td>
              </tr>
            ))}
          </Table>
        </Part>

        <Part id="why" title="Why it matters for research on capital flows">
          <p>
            Public-finance items, spending announcements and pledges are routinely reported as investments. Counting them as private
            deals inflates apparent capital flows and blurs any link between private capital and trade or industrial activity. A
            reproducible screen makes the distinction explicit and open to challenge.
          </p>
        </Part>

        {proposal ? (
          <Part id="proposal" title="A proposed first step with Afreximbank Research">
            <ol className="list-decimal space-y-2 pl-5">
              <li><b className="text-[color:var(--text)]">Audit a sample together.</b> Your researchers choose 100 records, live or excluded. We show the source and the rule behind each decision, and count the disagreements. We have already run a first 100 record test of our own, reported above, and it found errors we are correcting.</li>
              <li><b className="text-[color:var(--text)]">Publish the result either way,</b> including every record where the screen was wrong and the rule change that follows.</li>
              <li><b className="text-[color:var(--text)]">Optionally test one question on your theme:</b> whether private deal flow follows intra-African trade corridors, using your published trade figures and our deal records, with the result shared whatever it shows.</li>
            </ol>
            <p>No funding, data supply, endorsement or partnership is assumed. Public sources only.</p>
          </Part>
        ) : (
          <Part id="next-step" title="A practical next step">
            <p>
              Our own early audit is small and not independent. The right next step is a blind review of a random
              sample by people outside the team, with disagreements published and the rules corrected.
            </p>
          </Part>
        )}

        <Part id="method" title="Method and limitations">
          <ul className="list-disc space-y-2 pl-5">
            <li>Each record passes a deterministic rule layer that extracts parties, roles, amounts and type. A language model may explain a record but cannot create a field. Every exclusion carries a recorded reason, and screening runs again on every ingestion.</li>
            <li>A record is <i>live</i> when it is neither excluded nor merged into another. Counts are as of {SCREEN_DATE} and are frozen in this report. The live database changes daily.</li>
            <li>This describes our own collected set, taken from the public news feeds and filings we monitor. It is not all African deal reporting.</li>
            <li>Reason families are keyword groupings of recorded reasons. A few records could fit more than one family, and &quot;Other&quot; holds {SCREEN_FAMILIES[4].records}.</li>
            <li>Precision has been tested only by our own early audit of 100 records (above). It has not been measured against an independent ground truth. Some excluded records are valid deals, and some live records are not.</li>
            <li>{num(SCREEN_LIVE_WITH_AMOUNT)} of {num(live.records)} live records ({pct(SCREEN_LIVE_WITH_AMOUNT, live.records)}) state an amount. Sector is missing on a large share, and coverage differs by country.</li>
            <li>Methodology: <a className="text-verified hover:underline" href="/methodology">deal-intelligence.app/methodology</a>. Evaluation: <a className="text-verified hover:underline" href="/evaluation">deal-intelligence.app/evaluation</a>.</li>
          </ul>
        </Part>

        <section className="border-t hairline pt-8">
          <p className="text-xs leading-5 text-[color:var(--dim)]">
            Citation: Deal Intelligence (2026). {REPORT_TITLE}, Version 1.1, prepared {SCREEN_DATE}.
            {proposal && " Proposal status: for discussion only; not reviewed or endorsed by Afreximbank."}
          </p>
        </section>
      </Container>
    </PublicPage>
  );
}
