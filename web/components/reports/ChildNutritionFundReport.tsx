import type { ReactNode } from "react";
import { PublicPage } from "../PublicPage";
import { Container } from "../primitives";
import {
  BUDGET_LINES,
  CONFLICTS,
  INSIGHTS,
  DERIVED,
  LADDER,
  NATIONAL,
  NOT_READ,
  REPORT_DATE,
  REQUESTS,
  SOURCES,
  STATE_ROWS,
} from "../../lib/cnf-financing-data";

export const REPORT_TITLE = "Child Nutrition Fund financing in Nigeria: what the public record shows, state by state";
export const REPORT_DESCRIPTION =
  "Every public statement we could read about state and federal financing of the Child Nutrition Fund, set against a six-step evidence ladder from approval to children reached, with the conflicts between sources and the figures only the fund's partners can confirm.";

export const PDF_STANDARD = "/reports/nigeria-child-nutrition-fund-2026-v1.pdf";
export const PDF_PROPOSAL = "/reports/nigeria-child-nutrition-fund-cs-sunn-v1.pdf";
const csvRows = "/reports/nigeria-child-nutrition-fund-v1.csv";
const csvSources = "/reports/nigeria-child-nutrition-fund-sources-v1.csv";
const csvBudget = "/reports/nigeria-child-nutrition-fund-budget-lines-v1.csv";

const sourceById = new Map(SOURCES.map((s) => [s.id, s]));
const stepIds = LADDER.map((l) => l.id);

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
    <div className="overflow-x-auto rounded-xl border hairline print:overflow-visible">
      <table className="w-full border-collapse text-left text-sm print:!min-w-0 print:text-[0.68rem] print:[&_td]:!px-1.5 print:[&_td]:!py-1.5 print:[&_th]:!px-1.5" style={{ minWidth: min }}>
        <thead>
          <tr className="border-b hairline text-[0.68rem] uppercase tracking-[0.12em] text-[color:var(--dim)]">
            {heads.map((h) => <th key={h} scope="col" className="px-4 py-3 font-medium">{h}</th>)}
          </tr>
        </thead>
        <tbody className="divide-y divide-[color:var(--line)]">{children}</tbody>
      </table>
    </div>
  );
}

function Strip({ steps }: { steps: string[] }) {
  const names = LADDER.filter((l) => steps.includes(l.id)).map((l) => l.label);
  return (
    <span className="font-mono text-xs tracking-[0.2em]" role="img" aria-label={names.length ? `Steps the source states: ${names.join(", ")}` : "No ladder step stated"}>
      {stepIds.map((id) => (steps.includes(id) ? "■" : "□")).join("")}
    </span>
  );
}

const td = "px-4 py-3 align-top leading-5 print:px-2 print:py-2";
const strong = "text-[color:var(--text)]";

export function ChildNutritionFundReport({ variant }: { variant: "proposal" | "standard" }) {
  const proposal = variant === "proposal";
  const c = DERIVED.topCounts;
  const matchedOrMore = c.matched + c.procured + c.delivered + c.reached;
  return (
    <PublicPage>
      <Container className="max-w-5xl pb-24 pt-16 sm:pt-24">
        {proposal && (
          <div className="rounded-2xl border hairline bg-[color:var(--panel)] p-6 sm:p-8">
            <p className="eyebrow">Proposed research exchange with CS-SUNN</p>
            <p className="h2 mt-4 !text-[clamp(1.6rem,1.1rem+2vw,2.5rem)]">Turning the fund&apos;s public figures into a record that can be checked</p>
            <p className="lede mt-4 max-w-2xl">
              A small first step: for a handful of states, we compare what the public record shows with the records CS-SUNN and UNICEF
              hold, and we report every difference and the rule behind it. The work follows the chain CS-SUNN itself uses: an allocation is
              not a release, a release is not spending, and delivery is not proof that services reached communities.
            </p>
            <p role="note" className="mt-6 rounded-lg border border-[color:var(--line-strong)] px-4 py-3 text-xs leading-5 text-[color:var(--muted)]">
              <b className="text-[color:var(--text)]">Status: proposal for discussion.</b> Prepared by Deal Intelligence.
              CS-SUNN has not reviewed, endorsed or approved this proposal or this report, and no partnership exists.
            </p>
          </div>
        )}

        <p className={proposal ? "eyebrow mt-14" : "eyebrow"}>Deal Intelligence research · Nigeria · Version 1</p>
        <h1 className="h2 mt-5 !text-[clamp(1.9rem,1.2rem+2.6vw,3rem)]">{REPORT_TITLE}</h1>
        <p className="lede mt-4 max-w-3xl">
          The Child Nutrition Fund doubles what a government spends on therapeutic and supplementary nutrition commodities: UNICEF matches
          each naira or dollar a state pays in. UNICEF and CS-SUNN have each published totals for it, and the totals do not agree. This report reads
          every public statement we could open, places each on the same evidence ladder, shows where the sources conflict, and lists what only
          the fund&apos;s partners can settle. It does not score, rank or estimate.
        </p>
        <dl className="mt-6 grid gap-x-8 gap-y-2 text-sm sm:grid-cols-2">
          <div className="flex gap-2"><dt className="text-[color:var(--dim)]">Prepared</dt><dd>{REPORT_DATE}, version 1, revised with government documents</dd></div>
          <div className="flex gap-2"><dt className="text-[color:var(--dim)]">Basis</dt><dd>{DERIVED.readSources} public pages read, listed in full below</dd></div>
          {proposal && <div className="flex gap-2"><dt className="text-[color:var(--dim)]">Status</dt><dd>Discussion proposal; not endorsed</dd></div>}
        </dl>

        <div className="mt-8 grid gap-3 sm:grid-cols-3">
          <div className="rounded-xl border hairline p-4">
            <p className="h3 text-[1.75rem] tabular-nums">{DERIVED.stateCount} states</p>
            <p className="mt-1 text-xs leading-5 text-[color:var(--muted)]">have at least one figure from a page we read, out of 36 states and the Federal Capital Territory. No page lists them all.</p>
          </div>
          <div className="rounded-xl border hairline p-4">
            <p className="h3 text-[1.75rem] tabular-nums">{c.delivered} states</p>
            <p className="mt-1 text-xs leading-5 text-[color:var(--muted)]">have a source that states delivery of fund-financed commodities. {matchedOrMore} states have a source that states the UNICEF match or a later step.</p>
          </div>
          <div className="rounded-xl border hairline p-4">
            <p className="h3 text-[1.75rem] tabular-nums">{DERIVED.reachedRows}</p>
            <p className="mt-1 text-xs leading-5 text-[color:var(--muted)]">pages read report a count of children treated with fund-financed commodities. Two give an expected number, and one cites a treatment count that it does not tie to the fund.</p>
          </div>
        </div>

        <p className="mt-6 flex flex-wrap items-center gap-x-5 gap-y-2 text-sm print:hidden">
          <a className="btn" href={proposal ? PDF_PROPOSAL : PDF_STANDARD} download>Download the report (PDF)</a>
          <a className="btn" href={csvRows} download>Download the state rows (CSV)</a>
          <a className="btn" href={csvBudget} download>Download the budget lines (CSV)</a>
          <a className="btn" href={csvSources} download>Download the sources (CSV)</a>
        </p>

        <Part id="finding" title="What the evidence supports">
          <ul className="list-disc space-y-2 pl-5">
            <li><b className={strong}>Three national release totals sit within seven months.</b> A UNICEF story gives almost 8 billion naira (11 May 2026), CS-SUNN gives N7.1 billion (2 June 2026) and N9.3 billion (5 December 2026). None says whether it is cumulative or how it was compiled.</li>
            <li><b className={strong}>The record thins out at each step of the ladder.</b> Of the {DERIVED.stateCount} states with a figure, {c.approved} stop at approval or commitment, {c.released} at a release, {c.matched} at the match and {c.delivered} reach a stated delivery. None goes further.</li>
            <li><b className={strong}>Money and commodities are reported in different units and cannot be joined.</b> Amounts appear in naira and in dollars, and deliveries in cartons of therapeutic food and of supplements. The pages give no unit cost, so a carton cannot be turned into a naira figure here.</li>
            <li><b className={strong}>Only one list of participating states appears in the pages we read:</b> 11 states, in a UNICEF release of May 2025. Later reports give counts of 20 and 21 without naming them.</li>
            <li><b className={strong}>The federal commitment of N1.2 billion is described as committed in February 2025 and as un-released in December 2026.</b> We found no 2026 federal budget line for the fund.</li>
          </ul>
        </Part>

        <Part id="documents" title="What government documents add that the public statements do not">
          <p>
            CS-SUNN and UNICEF already publish approvals, releases and deliveries. What they do not publish is how those figures sit in
            the states&apos; own budget documents. We read six Kebbi and four Katsina budget and audit documents in full text, and four Katsina and federal
            government pages. The lines are below, in the documents&apos; own words.
          </p>
          <div className="space-y-4">
            {INSIGHTS.map((n) => (
              <div key={n.title}>
                <h3 className="font-semibold text-[color:var(--text)]">{n.title}</h3>
                <p className="mt-1">{n.body}</p>
              </div>
            ))}
          </div>
          <Table heads={["State", "Document and line as named", "Amount as stated", "Source and note"]} min={820}>
            {BUDGET_LINES.map((b, i) => {
              const s = sourceById.get(b.sourceId)!;
              return (
                <tr key={`${b.state}-${i}`}>
                  <td className={`${td} ${strong}`}>{b.state}</td>
                  <td className={td}>{b.line}<br /><span className="text-xs text-[color:var(--dim)]">{b.document}</span></td>
                  <td className={td}>{b.amount}<br /><span className="text-xs text-[color:var(--dim)]">worded as: {b.asWorded}</span></td>
                  <td className={td}>
                    <a className="text-verified hover:underline" href={s.url} rel="noopener noreferrer" target="_blank">{s.publisher}, {s.date}</a>
                    <br /><span className="text-xs text-[color:var(--dim)]">{b.note}</span>
                  </td>
                </tr>
              );
            })}
          </Table>
          <p>
            Budget lines are not releases. A line shows what a state planned to spend, and the Kebbi report shows what it recorded as spent,
            under names that do not match the fund&apos;s. Joining a line to a release and a UNICEF match needs the state&apos;s own
            code, which is one of the requests below.
          </p>
        </Part>

        <Part id="ladder" title="The evidence ladder">
          <p>
            Each row below sits on six steps. A step is marked only where the source itself states it, so a missing step means the source did
            not say, not that it did not happen. The ladder follows the chain CS-SUNN set out at its December 2026 conference: a budget
            allocation does not prove a release, a release does not prove spending, and delivery does not on its own prove that services
            reached communities.
          </p>
          <Table heads={["Step", "What the source must say", "States whose highest stated step this is"]} min={560}>
            {LADDER.map((l, i) => (
              <tr key={l.id}>
                <td className={`${td} ${strong}`}>{i + 1}. {l.label}</td>
                <td className={td}>{l.meaning}</td>
                <td className={`${td} font-mono tabular-nums`}>{c[l.id] ?? 0}</td>
              </tr>
            ))}
          </Table>
        </Part>

        <Part id="national" title="National figures, side by side">
          <Table heads={["Date", "Said by", "Figure as stated", "Status word", "States"]} min={760}>
            {NATIONAL.map((n) => {
              const s = sourceById.get(n.sourceId)!;
              return (
                <tr key={n.id}>
                  <td className={`${td} whitespace-nowrap`}>{n.date}</td>
                  <td className={td}><a className="text-verified hover:underline" href={s.url} rel="noopener noreferrer" target="_blank">{s.publisher}</a><br />{n.speaker}</td>
                  <td className={td}>{n.figure}<br /><span className="text-xs text-[color:var(--dim)]">{n.note}</span></td>
                  <td className={td}>{n.asWorded}</td>
                  <td className={td}>{n.states}</td>
                </tr>
              );
            })}
          </Table>
          <p>
            The N2.2 billion difference between the June and December CS-SUNN totals equals the 2026 year-to-date figure in the December article.
            That is an inference and no source says it. For context, the 2026 budget speech is reported to allocate N2.48 trillion to health,
            and commentary on it says nutrition is not clearly prioritised within that sum
            (<a className="text-verified hover:underline" href="https://allafrica.com/stories/202604020064.html" rel="noopener noreferrer" target="_blank">Nigeria Health Watch</a>).
          </p>
        </Part>

        <Part id="states" title="State by state">
          <p>
            Rows are in alphabetical order, one per source, so a state can appear more than once. The strip shows the six steps in order
            ({LADDER.map((l, i) => `${i + 1} ${l.label.toLowerCase()}`).join(", ")}); a filled square is a step the source states. Nothing here is a
            judgement of a state, and a state with few rows is a state with few public statements, not a state doing less.
          </p>
          <Table heads={["State", "Figure and status word", "Steps", "UNICEF match", "Commodities", "Source and note"]} min={900}>
            {STATE_ROWS.map((r, i) => {
              const s = sourceById.get(r.sourceId)!;
              return (
                <tr key={`${r.state}-${i}`}>
                  <td className={`${td} ${strong}`}>{r.state}</td>
                  <td className={td}>{r.figure}<br /><span className="text-xs text-[color:var(--dim)]">{r.period}; worded as: {r.asWorded}</span></td>
                  <td className={td}><Strip steps={r.steps} /></td>
                  <td className={td}>{r.match}</td>
                  <td className={td}>{r.commodities}</td>
                  <td className={td}>
                    <a className="text-verified hover:underline" href={s.url} rel="noopener noreferrer" target="_blank">{s.publisher}, {s.date.startsWith("Read") ? "page read 31 December 2026" : s.date}</a>
                    <br /><span className="text-xs text-[color:var(--dim)]">{r.caveat}</span>
                  </td>
                </tr>
              );
            })}
          </Table>
        </Part>

        <Part id="conflicts" title="Where the sources disagree">
          <div className="space-y-6">
            {CONFLICTS.map((cf) => (
              <div key={cf.id}>
                <h3 className="font-semibold text-[color:var(--text)]">{cf.title}</h3>
                <ul className="mt-2 list-disc space-y-1 pl-5">
                  {cf.items.map((it) => <li key={it}>{it}</li>)}
                </ul>
                <p className="mt-2">{cf.reading}</p>
              </div>
            ))}
          </div>
        </Part>

        <Part id="confirm" title={proposal ? "What we would ask CS-SUNN and UNICEF to confirm together" : "What only the fund's partners can confirm"}>
          <p>
            These gaps cannot be closed from public pages. Each one, answered with a date and a source, would turn a figure here from a press
            statement into a checked record.
          </p>
          <ol className="list-decimal space-y-2 pl-5">
            {REQUESTS.map((q) => <li key={q}>{q}</li>)}
          </ol>
        </Part>

        <Part id="not-read" title="What we could not read">
          <ul className="list-disc space-y-2 pl-5">
            {NOT_READ.map((n) => <li key={n}>{n}</li>)}
          </ul>
          <p>Where a page refused or failed to load we did not retry it or work around it, and none of its figures is used.</p>
        </Part>

        {proposal ? (
          <Part id="proposal" title="A proposed first step with CS-SUNN">
            <ol className="list-decimal space-y-2 pl-5">
              <li><b className={strong}>Check five states together.</b> CS-SUNN names five states. We show the figures and sources we hold, and CS-SUNN and UNICEF tell us where an amount, a date or a quantity differs from their records.</li>
              <li><b className={strong}>Fix the rule for each difference,</b> so that the same question is answered the same way for every state, and record the correction in a dated log.</li>
              <li><b className={strong}>Publish the result either way, after CS-SUNN has reviewed it,</b> including every figure we had wrong.</li>
              <li><b className={strong}>Decide whether a record for all 36 states and the FCT is worth building,</b> and who would hold and update it.</li>
            </ol>
            <p>No funding, data supply, endorsement or partnership is assumed. Public sources only, until CS-SUNN chooses to share more.</p>
          </Part>
        ) : (
          <Part id="next-step" title="A practical next step">
            <p>
              The natural check on this work is the fund&apos;s own records. A comparison of these figures with what CS-SUNN, UNICEF and
              the states hold would show where public statements are wrong, late or silent. Corrections from any of them are welcome, and each one
              will be recorded with its date.
            </p>
          </Part>
        )}

        <Part id="sources" title="Every source we read">
          <Table heads={["Date", "Source", "Kind", "Note"]} min={700}>
            {SOURCES.map((s) => (
              <tr key={s.id}>
                <td className={`${td} whitespace-nowrap`}>{s.date}</td>
                <td className={td}><a className="text-verified hover:underline" href={s.url} rel="noopener noreferrer" target="_blank">{s.publisher}: {s.title}</a></td>
                <td className={td}>{s.kind}</td>
                <td className={td}>{s.note}</td>
              </tr>
            ))}
          </Table>
        </Part>

        <Part id="method" title="Method and limitations">
          <ul className="list-disc space-y-2 pl-5">
            <li>We read public pages and documents one at a time between 31 December 2026 and 1 January 2027. A figure is taken only from a page we read. Search summaries and web address wording are never used as evidence.</li>
            <li>The status word on each row is the source&apos;s own. Where a term is not defined (for example cash-backed) the row shows the word and marks no step.</li>
            <li>Five pages carry dates from their web addresses only, and three CS-SUNN items on its homepage carry no date. Each is labelled.</li>
            <li>Budget documents were searched through their text for the fund&apos;s name, UNICEF and nutrition. Column meanings in the Kebbi report were read from its layout, and a figure is shown only where the line and its columns were clear.</li>
            <li>UNICEF pages are the organisation&apos;s own statements. Press pages relay statements by officials. CS-SUNN pages are its own advocacy posts. None of the three is an audit.</li>
            <li>This is desk research. It cannot say whether money reached a state account, whether commodities reached children, or whether any figure is right. Only records held by the fund&apos;s partners can.</li>
            <li>Corrections are logged with their date. No figure is marked confirmed or verified by hand.</li>
            <li>Methodology: <a className="text-verified hover:underline" href="/methodology">deal-intelligence.app/methodology</a>.</li>
          </ul>
        </Part>

        <section className="border-t hairline pt-8">
          <p className="text-xs leading-5 text-[color:var(--dim)]">
            Citation: Deal Intelligence (2026). {REPORT_TITLE}, Version 1, prepared {REPORT_DATE}.
            {proposal ? " Proposal status: for discussion only; not reviewed or endorsed by CS-SUNN." : " Not reviewed or endorsed by CS-SUNN or UNICEF."}
          </p>
        </section>
      </Container>
    </PublicPage>
  );
}
