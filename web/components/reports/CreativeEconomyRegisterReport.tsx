import type { ReactNode } from "react";
import { PublicPage } from "../PublicPage";
import { Container } from "../primitives";
import {
  CE_COUNTED_RAISES,
  CE_FINANCINGS,
  CE_FINANCINGS_SET_ASIDE,
  CE_BENCHMARK,
  CE_BENCHMARK_SCOPE,
  CE_COVERAGE,
  CE_COVERAGE_EVENTS,
  CE_FINANCING_KIND,
  CE_OUR_SCALE,
  CE_REPEAT_NAMES,
  CE_WIDER_SEARCH_NOTE,
  CE_IN_THEIR_DB,
  CE_IN_THEIR_DB_COUNT,
  CE_MATCH_ENTRIES_READ,
  CE_NOT_IN_THEIR_DB,
  CE_OUR_DATABASE,
  CE_OWNERSHIP,
  CE_OWNERSHIP_SET_ASIDE,
  CE_READ_DATE,
  CE_THEIR_DATABASE,
  CE_TOTAL_COUNTED_M,
  CE_TRANSACTION_COMPARISON,
} from "../../lib/creative-economy-register-data";

export const REPORT_TITLE = "Africa's creative economy: a register of financings and ownership changes, labelled by source support";
export const REPORT_DESCRIPTION =
  "A source-linked register of capital transactions in African music, film, media, ticketing and gaming, with the source count, corroboration and conflicts shown on every row and explicit rules for what is and is not counted.";

const csvPath = "/reports/african-creative-economy-register-v1.csv";
const pdfStandard = "/reports/african-creative-economy-register-2026-v3.pdf";
const pdfProposal = "/reports/african-creative-economy-register-communique-v3.pdf";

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

const chipLabel = (name: string) => name.replace(/\s*\(.*\)$/, "").replace(/, 2026 cohort$/, "");

function Chip({ name, found }: { name: string; found: boolean }) {
  return (
    <li
      className="flex items-center gap-2 rounded-lg border px-3 py-1.5 text-xs text-[color:var(--text)]"
      style={{
        borderColor: found ? "var(--line-strong)" : "rgb(var(--verified-rgb) / 0.6)",
        background: found ? "transparent" : "rgb(var(--verified-rgb) / 0.1)",
        printColorAdjust: "exact",
        WebkitPrintColorAdjust: "exact",
      }}
    >
      <span
        aria-hidden="true"
        className="inline-block h-2.5 w-2.5 shrink-0 rounded-full"
        style={{
          border: "1.5px solid var(--verified)",
          background: found ? "transparent" : "var(--verified)",
          printColorAdjust: "exact",
          WebkitPrintColorAdjust: "exact",
        }}
      />
      <span>{chipLabel(name)}</span>
      <span className="sr-only">{found ? ", found by name in the public database" : ", not found by name in the public database"}</span>
    </li>
  );
}

function RecordStrip() {
  const groups: [string, string[]][] = [
    [`Financings (${CE_FINANCINGS.length})`, CE_FINANCINGS.map((f) => f.company)],
    [`Ownership changes (${CE_OWNERSHIP.length})`, CE_OWNERSHIP.map((o) => o.target)],
  ];
  return (
    <figure className="mt-8 rounded-xl border hairline p-5" aria-label="Which records were found by name in the public database">
      <figcaption className="text-sm text-[color:var(--text)]">
        <b>{CE_NOT_IN_THEIR_DB} of {CE_OUR_DATABASE.of} records were not found by name</b> in the public Africa Creative Economy Database.
      </figcaption>
      <div className="mt-4 space-y-4">
        {groups.map(([label, names]) => (
          <div key={label}>
            <p className="text-[0.68rem] uppercase tracking-[0.12em] text-[color:var(--dim)]">{label}</p>
            <ul className="mt-2 flex flex-wrap gap-2">
              {names.map((n) => <Chip key={n} name={n} found={!!CE_IN_THEIR_DB[n]} />)}
            </ul>
          </div>
        ))}
      </div>
      <p className="mt-4 flex flex-wrap items-center gap-x-5 gap-y-1 text-xs text-[color:var(--muted)]">
        <span className="inline-flex items-center gap-2">
          <span aria-hidden="true" className="inline-block h-2.5 w-2.5 rounded-full" style={{ background: "var(--verified)", border: "1.5px solid var(--verified)", printColorAdjust: "exact", WebkitPrintColorAdjust: "exact" }} />
          Not found by name
        </span>
        <span className="inline-flex items-center gap-2">
          <span aria-hidden="true" className="inline-block h-2.5 w-2.5 rounded-full" style={{ border: "1.5px solid var(--verified)" }} />
          Found by name
        </span>
        <span>
          Title match only, against {CE_MATCH_ENTRIES_READ} public transactions on {CE_READ_DATE}. A record may exist under a different name, and
          amounts, dates and round types were not compared.
        </span>
      </p>
    </figure>
  );
}

export function CreativeEconomyRegisterReport({ variant }: { variant: "proposal" | "standard" }) {
  const proposal = variant === "proposal";
  const t = CE_THEIR_DATABASE;
  const allRows = [
    ...CE_FINANCINGS.map((f) => ({ name: f.company, date: f.date, what: `${f.type}; ${f.reported}`, grade: f.grade, source: f.source, publisher: f.publisher, second: f.second })),
    ...CE_OWNERSHIP.map((o) => ({ name: o.target, date: o.date, what: `Ownership change; ${o.status}`, grade: o.grade, source: o.source, publisher: o.publisher, second: o.second })),
  ];
  const leads = allRows.filter((r) => !CE_IN_THEIR_DB[r.name]).sort((a, b) => b.date.localeCompare(a.date));
  const differences = CE_TRANSACTION_COMPARISON.filter((c) => !(c.amountAgrees && c.dateAgrees && c.typeAgrees && c.placeAgrees));
  const kindCounts = Object.entries(
    CE_FINANCINGS.reduce<Record<string, number>>((m, f) => {
      const k = CE_FINANCING_KIND[f.company] ?? "Other";
      m[k] = (m[k] ?? 0) + 1;
      return m;
    }, {}),
  ).sort((a, b) => b[1] - a[1]);
  const ticketing = [
    ...CE_FINANCINGS.filter((f) => /ticketing/i.test(f.segment)).map((f) => `${f.company} (${f.type.toLowerCase()}, ${f.date})`),
    ...CE_OWNERSHIP.filter((o) => /ticketing/i.test(o.segment)).map((o) => `${o.target} (ownership change, ${o.date})`),
  ];
  const nameCell = (a: string, b: string) => (
    <td className="px-4 py-3"><p className="font-medium text-[color:var(--text)]">{a}</p><p className="mt-1 text-xs">{b}</p></td>
  );

  const broad = CE_COVERAGE[0];
  const pct = (x: number) => Math.round(x * 100);
  const onlyTheirs = broad.theirs - broad.both;
  const onlyOurs = broad.ours - broad.both;
  const heldLive = CE_BENCHMARK.filter((r) => r.status === "Held").length;
  const heldExcluded = CE_BENCHMARK.filter((r) => r.status === "Held, excluded").length;
  const theirName = proposal ? "Yours" : "Database";
  const seg = (n: number, tone: number) => (
    <div
      key={tone}
      style={{ flex: `${n} 1 0`, background: `color-mix(in srgb, var(--text) ${tone}%, transparent)` }}
      className="flex min-w-0 items-center justify-center px-2 py-3 text-xs font-medium text-[color:var(--text)]"
    >
      {n}
    </div>
  );
  const coveragePart = (
    <Part id="coverage" title="How much of the sector do the two lists cover between them?">
      <p>
        {proposal ? (
          <>Between the benchmark above and the register, </>
        ) : (
          <>
            This register was compared with the company-level transactions in the public Africa Creative Economy Database for 2025 and 2026, read on 22 December 2026
            ({CE_BENCHMARK_SCOPE.in_window} entries in that period; the {CE_BENCHMARK_SCOPE.grants} grants to individual creators and projects were left out, and the {CE_BENCHMARK_SCOPE.slateEntries} project
            entries of one fund were counted as one event, which leaves {CE_BENCHMARK.length} events). Together with this register&apos;s {broad.ours} records,{" "}
          </>
        )}
        {broad.union} distinct events are known to at least one of the two: {onlyTheirs} appear only in {proposal ? "your public database" : "the public database"}, {broad.both} appear in both, and {onlyOurs} appear
        only in this register. Two lists that overlap partly allow a rough estimate of how many events exist in total, using the same two-list method ecologists use to count animal populations (capture and
        recapture, in its Chapman form).
      </p>
      <div role="img" aria-label={`Only ${proposal ? "your database" : "the public database"} ${onlyTheirs}, both ${broad.both}, only this register ${onlyOurs}`} className="flex overflow-hidden rounded-md border border-[color:var(--line-strong)]">
        {seg(onlyTheirs, 8)}
        {seg(broad.both, 28)}
        {seg(onlyOurs, 16)}
      </div>
      <p className="text-xs">Left to right: only in {proposal ? "your database" : "the public database"} ({onlyTheirs}), in both ({broad.both}), only in this register ({onlyOurs}).</p>
      <Table heads={["Scope", theirName, "Ours", "Both", "Known to either", "Estimated total (95% range)", `${theirName} covers`, "Ours covers", "Together cover"]} min={900}>
        {CE_COVERAGE.map((c) => (
          <tr key={c.label}>
            <td className="max-w-64 px-4 py-3 align-top text-xs leading-5 text-[color:var(--text)]">{c.label}</td>
            <td className="px-4 py-3 align-top text-xs">{c.theirs}</td>
            <td className="px-4 py-3 align-top text-xs">{c.ours}</td>
            <td className="px-4 py-3 align-top text-xs">{c.both}</td>
            <td className="px-4 py-3 align-top text-xs">{c.union}</td>
            <td className="whitespace-nowrap px-4 py-3 align-top text-xs">about {Math.round(c.estimate)} ({Math.round(c.low)} to {Math.round(c.high)})</td>
            <td className="px-4 py-3 align-top text-xs">{pct(c.theirsShare)}%</td>
            <td className="px-4 py-3 align-top text-xs">{pct(c.oursShare)}%</td>
            <td className="px-4 py-3 align-top text-xs"><b className="text-[color:var(--text)]">{pct(c.unionShare)}%</b></td>
          </tr>
        ))}
      </Table>
      <p>
        <b className="text-[color:var(--text)]">
          On the broad scope neither list alone covers more than about half of the events either can see ({proposal ? "yours" : "the database"} about {pct(broad.theirsShare)}%, this register about {pct(broad.oursShare)}%), and together they cover roughly {pct(broad.unionShare)}%.
        </b>{" "}
        No single public list of African creative-economy transactions is complete, which is the case for lists that check each other.
      </p>
      <p className="text-xs leading-5">
        How far to trust this. The method assumes the two lists find events independently. They do not: both draw on the same public press, so easy-to-find events are likely on both lists and hard-to-find ones on neither.
        That pushes the true total above the estimate and the coverage shares below the figures shown, so treat them as an order of magnitude and not a measurement. The lists also have different purposes. {proposal ? "Your" : "The"} directory is a curated
        reference that deliberately includes grant programmes and fund slates, and this register was built to test a stricter definition, so the narrow-scope rows (grants, project slates and fashion manufacturing left out) are the fairer
        comparison. The last row counts two events we also knew of but set aside of the register (Storipod and Popcorn AI Studio). Events were matched by company name, {CE_COVERAGE_EVENTS.length} in all, and an event
        was counted once even where it appears under several records.
      </p>
    </Part>
  );

  return (
    <PublicPage>
      <Container className="max-w-5xl pb-24 pt-16 sm:pt-24">
        {proposal && (
          <div className="rounded-2xl border hairline bg-[color:var(--panel)] p-6 sm:p-8">
            <p className="eyebrow">Proposed collaboration with Communiqué</p>
            <p className="h2 mt-4 !text-[clamp(1.6rem,1.1rem+2vw,2.5rem)]">An evidence layer for the creative economy&apos;s capital record</p>
            <p className="lede mt-4 max-w-2xl">
              A 30-day pilot in which Deal Intelligence sends a weekly list of source-linked candidate transactions, labelled by source support
              and measured against your public database, and the two teams decide whether a joint quarterly review is worth
              building.
            </p>
            <p role="note" className="mt-6 rounded-lg border border-[color:var(--line-strong)] px-4 py-3 text-xs leading-5 text-[color:var(--muted)]">
              <b className="text-[color:var(--text)]">Status: proposal for discussion.</b> Prepared by Deal Intelligence.
              Communiqué has not reviewed, endorsed or approved this proposal, and no partnership exists. Any commercial
              terms are for the two parties to agree; none are assumed here.
            </p>
          </div>
        )}

        <p className={proposal ? "eyebrow mt-14" : "eyebrow"}>Deal Intelligence research · Africa · Version 3</p>
        <h1 className="h2 mt-5 !text-[clamp(1.9rem,1.2rem+2.6vw,3rem)]">{REPORT_TITLE}</h1>
        <p className="lede mt-4 max-w-3xl">
          Most public tallies of creative-economy capital mix announced and completed deals, grants and fund targets,
          and do not say how each row was checked. This register keeps financings and ownership changes apart, labels
          every row by source count, corroboration and conflicts, and says why each uncounted row is uncounted. Every row links to a page
          read in full on {CE_READ_DATE}.
        </p>
        <dl className="mt-6 grid gap-x-8 gap-y-2 text-sm sm:grid-cols-2">
          <div className="flex gap-2"><dt className="text-[color:var(--dim)]">Prepared</dt><dd>First prepared 21 December 2026; updated 22 December 2026, version 3</dd></div>
          <div className="flex gap-2"><dt className="text-[color:var(--dim)]">Window</dt><dd>1 January 2025 to 21 December 2026</dd></div>
          <div className="flex gap-2"><dt className="text-[color:var(--dim)]">Segments</dt><dd>Music, film and television, media, ticketing, gaming, creator platforms</dd></div>
          {proposal && <div className="flex gap-2"><dt className="text-[color:var(--dim)]">Status</dt><dd>Discussion proposal; not endorsed</dd></div>}
        </dl>

        <div className="mt-8 grid gap-3 sm:grid-cols-3">
          {[
            [String(CE_FINANCINGS.length), `financing records: ${CE_COUNTED_RAISES} disclosed raises worth $${CE_TOTAL_COUNTED_M.toFixed(2)}M counted; the rest have no amount, a ceiling, a grant or a conflict`],
            [String(CE_OWNERSHIP.length), "ownership changes, none with a disclosed price counted"],
            [`${CE_NOT_IN_THEIR_DB} of ${CE_OUR_DATABASE.of}`, "records not found by name in the public Africa Creative Economy Database when checked on 21 December 2026"],
          ].map(([n, l]) => (
            <div key={l} className="rounded-xl border hairline p-4">
              <p className="h3 text-[1.75rem] tabular-nums">{n}</p>
              <p className="mt-1 text-xs leading-5 text-[color:var(--muted)]">{l}</p>
            </div>
          ))}
        </div>

        {proposal && (
          <div className="mt-3">
            <div className="grid gap-3 sm:grid-cols-3">
              {[
                [`${heldLive} of ${CE_BENCHMARK.length}`, `of your company-level events for 2025 and 2026 are live records in our database, and ${heldExcluded} more were excluded by our own rules. We do not claim parity.`],
                [`${differences.length} of ${CE_TRANSACTION_COMPARISON.length}`, "matched records differ from your entry on amount, date, instrument or place, for both teams to settle against primary sources"],
                [`${pct(broad.unionShare)}%`, `of the events either of us can see are covered when the two lists are combined, against about ${pct(broad.theirsShare)}% and ${pct(broad.oursShare)}% alone (order of magnitude, see assumptions below)`],
              ].map(([n, l]) => (
                <div key={l} className="rounded-xl border hairline p-4">
                  <p className="h3 text-[1.75rem] tabular-nums">{n}</p>
                  <p className="mt-1 text-xs leading-5 text-[color:var(--muted)]">{l}</p>
                </div>
              ))}
            </div>
            <p className="mt-4 text-sm leading-6 text-[color:var(--muted)]">
              <b className="text-[color:var(--text)]">What we are asking for:</b> a short review of the {leads.length} records your database does not hold and the {differences.length} differences, and a yes or no on a free 30-day pilot. Nothing else is asked, and either side
              can stop at any time. <b className="text-[color:var(--text)]">Who is asking:</b> Deal Intelligence keeps {CE_OUR_SCALE.records.toLocaleString("en-GB")} live, source-linked deal records on {CE_OUR_SCALE.targets.toLocaleString("en-GB")} distinct companies
              ({CE_OUR_SCALE.sinceJan2025.toLocaleString("en-GB")} announced since 1 January 2025), counted on {CE_OUR_SCALE.counted}. It is a general African deal database, not a creative-sector specialist, which is why its creative coverage is thin and why this is
              a collaboration pitch and not a rival claim.
            </p>
          </div>
        )}

        <RecordStrip />

        <p className="mt-6 flex flex-wrap items-center gap-x-5 gap-y-2 text-sm print:hidden">
          <a className="btn" href={proposal ? pdfProposal : pdfStandard} download>Download the report (PDF)</a>
          <a className="btn" href={csvPath} download>Download the register (CSV)</a>
        </p>

        <Part id="finding" title="What the evidence supports">
          <ul className="list-disc space-y-2 pl-5">
            <li><b className="text-[color:var(--text)]">Disclosed capital is small and early-stage.</b> The {CE_COUNTED_RAISES} counted raises are two pre-seed rounds and a Copenhagen-listed rights issue, from $1.0M to $1.45M, totalling ${CE_TOTAL_COUNTED_M.toFixed(2)}M. A raise is counted only when a source states a USD figure and an African location; Vatar and Vibe Jungle are shown but not counted, for the reasons in their rows.</li>
            <li><b className="text-[color:var(--text)]">Most records carry no amount.</b> Of {CE_FINANCINGS.length} financings, {CE_FINANCINGS.filter((f) => /undisclosed/i.test(f.reported)).length} state none, and ceilings and grants are never added to totals. Undisclosed is not zero.</li>
            <li><b className="text-[color:var(--text)]">The {CE_FINANCINGS.length} financings are not all the same kind of record.</b> By treatment: {kindCounts.map(([k, n]) => `${k.toLowerCase()} (${n})`).join("; ")}. Only the first kind that states an amount and an African location adds to a total.</li>
            <li><b className="text-[color:var(--text)]">Ownership change is where the larger movements are,</b> mainly in broadcast and print, and almost none of it carries a disclosed price.</li>
            <li><b className="text-[color:var(--text)]">Single-source rows are common.</b> {CE_FINANCINGS.filter((f) => f.grade !== "Two or more sources").length + CE_OWNERSHIP.filter((f) => f.grade !== "Two or more sources").length} of {CE_FINANCINGS.length + CE_OWNERSHIP.length} rows rest on one source or on sources that conflict, and are labelled that way.</li>
            <li><b className="text-[color:var(--text)]">Most of the new material is in ownership change.</b> {CE_NOT_IN_THEIR_DB} of the {CE_FINANCINGS.length + CE_OWNERSHIP.length} records were not found by name in the public Africa Creative Economy Database; {CE_OWNERSHIP.filter((o) => !CE_IN_THEIR_DB[o.target]).length} of those {CE_OWNERSHIP.length} ownership changes and {CE_FINANCINGS.filter((f) => !CE_IN_THEIR_DB[f.company]).length} of the {CE_FINANCINGS.length} financings. See the match section below.</li>
            <li><b className="text-[color:var(--text)]">No target was forced.</b> The window held far more announcements than survived reading in full; this is what could be verified, not a census.</li>
          </ul>
        </Part>

        <Part id="financings" title={`Register 1: financings (${CE_FINANCINGS.length})`}>
          <p>A financing is a company receiving capital, stated in a published source. Grants and fund commitments are shown, never added to raise totals. &quot;Counted&quot; means a stated USD figure and an African location in the sources read.</p>
          <Table heads={["Date", "Company", "Type", "As reported", "Counted", "Funders", "Evidence", "Source"]} min={1040}>
            {CE_FINANCINGS.map((f) => (
              <tr key={f.company}>
                <td className="whitespace-nowrap px-4 py-3 font-mono text-xs">{f.date}</td>
                {nameCell(f.company, `${f.base}. ${f.funds}`)}
                <td className="px-4 py-3 text-xs">{f.type}</td>
                <td className="px-4 py-3 text-xs">{f.reported}</td>
                <td className="whitespace-nowrap px-4 py-3 font-mono text-xs">{f.countedM ? `$${f.countedM}M` : "Not counted"}</td>
                <td className="px-4 py-3 text-xs">{f.funders}</td>
                <td className="max-w-56 px-4 py-3 text-xs leading-5"><b className="text-[color:var(--text)]">{f.grade}.</b> {f.note}</td>
                <td className="px-4 py-3 text-xs"><Src href={f.source} label={f.publisher} />{f.second && <><br /><Src href={f.second} label="Second source" /></>}</td>
              </tr>
            ))}
          </Table>
          <SetAside items={CE_FINANCINGS_SET_ASIDE} />
          <p className="text-xs">Podcasts, esports organisers, fashion and design brands and live-event promoters returned no verified in-window records. That is a search result, not proof that none exist.</p>
        </Part>

        <Part id="ownership" title={`Register 2: ownership changes (${CE_OWNERSHIP.length})`}>
          <p>An ownership change is an acquisition or stake purchase. Prices are rarely disclosed, and none is added to the raise totals above.</p>
          <Table heads={["Date", "Target", "Acquirer", "As reported", "Status", "Evidence", "Source"]} min={1000}>
            {CE_OWNERSHIP.map((o) => (
              <tr key={o.target}>
                <td className="whitespace-nowrap px-4 py-3 font-mono text-xs">{o.date}</td>
                {nameCell(o.target, `${o.base}. ${o.segment}`)}
                <td className="px-4 py-3 text-xs">{o.acquirer}</td>
                <td className="px-4 py-3 text-xs">{o.reported}</td>
                <td className="px-4 py-3 text-xs">{o.status}</td>
                <td className="max-w-56 px-4 py-3 text-xs leading-5"><b className="text-[color:var(--text)]">{o.grade}.</b> {o.note}</td>
                <td className="px-4 py-3 text-xs"><Src href={o.source} label={o.publisher} />{o.second && <><br /><Src href={o.second} label="Second source" /></>}</td>
              </tr>
            ))}
          </Table>
          <SetAside items={CE_OWNERSHIP_SET_ASIDE} />
        </Part>

        <Part id="context" title="How this relates to the public Africa Creative Economy Database">
          <p>
            Communiqué publishes a free database of the sector ({t.snapshot}). Its own figures, as shown on its
            public page: {t.organisations.toLocaleString("en-GB")} organisations, {t.providers} capital providers and{" "}
            {t.transactions} documented transactions. Of those, {t.grants} are grants (${t.grantsM}M where valued), {t.completedInvestments} are completed
            investments ({t.completedInvestmentsWithValue} with a reviewed value, ${t.completedInvestmentsM}M), {t.debt} are debt, {t.acquisitions} are acquisitions
            and {t.announced} are announced investments. It reports {t.undisclosed} as undisclosed, {t.pending} pending review and {t.excluded} excluded,
            and states that announced is not completed and undisclosed is not zero. Those are good rules, and this register follows the same ones.
          </p>
          <p>
            <b className="text-[color:var(--text)]">Name match, 21 December 2026.</b> The titles of {CE_MATCH_ENTRIES_READ} public transaction entries were read (242 titles were collected from the public interface; five entries appear twice under a shorter and a longer title, which gives the 237 in the database&apos;s own headline count)
            and compared with this register. {CE_IN_THEIR_DB_COUNT} of the {CE_FINANCINGS.length + CE_OWNERSHIP.length} records already appear by name:{" "}
            {[...CE_FINANCINGS.map((f) => f.company), ...CE_OWNERSHIP.map((o) => o.target)].filter((n) => CE_IN_THEIR_DB[n]).join(", ")}.
            {" "}{CE_NOT_IN_THEIR_DB} were not found by name, and were also searched by investor and acquirer name:{" "}
            {[...CE_FINANCINGS.map((f) => f.company), ...CE_OWNERSHIP.map((o) => o.target)].filter((n) => !CE_IN_THEIR_DB[n]).join(", ")}.
          </p>
          <p className="text-sm">
            The name match alone says only that a name appears. The next section opens each matched entry&apos;s own detail page and compares the stated amount,
            date, instrument and location. A record may still exist under a different name, and the {CE_NOT_IN_THEIR_DB} unmatched records could not be compared this way.
          </p>
          <p>{CE_WIDER_SEARCH_NOTE}</p>
          <p>{CE_OUR_DATABASE.text}</p>
        </Part>

        <Part id="compare" title={`Transaction-level comparison for the ${CE_TRANSACTION_COMPARISON.length} matched records`}>
          <p>
            Each matched entry&apos;s public detail page in the Africa Creative Economy Database was opened on 22 December 2026 and its stated fields were set beside this register&apos;s row.
            The two sides agree on the amount treatment for {CE_TRANSACTION_COMPARISON.filter((c) => c.amountAgrees).length} of {CE_TRANSACTION_COMPARISON.length} records,
            on the event date for {CE_TRANSACTION_COMPARISON.filter((c) => c.dateAgrees).length}, on the instrument for {CE_TRANSACTION_COMPARISON.filter((c) => c.typeAgrees).length}
            {" "}and on the location for {CE_TRANSACTION_COMPARISON.filter((c) => c.placeAgrees).length}. Where they differ, neither side is assumed right: the differences below are for both teams to resolve against the primary sources.
          </p>
          <Table heads={["Record", "Their entry", "This register", "Result"]} min={980}>
            {CE_TRANSACTION_COMPARISON.map((c) => (
              <tr key={c.record}>
                <td className="px-4 py-3 align-top font-medium text-[color:var(--text)]">{c.record}</td>
                <td className="max-w-72 px-4 py-3 align-top text-xs leading-5">{c.theirs}</td>
                <td className="max-w-64 px-4 py-3 align-top text-xs leading-5">{c.ours}</td>
                <td className="max-w-72 px-4 py-3 align-top text-xs leading-5">{c.result}</td>
              </tr>
            ))}
          </Table>
          <p className="text-xs">
            Location readings matter to the totals. This register counts a raise only when a source states an African location, so Rise of Fearless and Vatar are shown but not counted.
            Read on their locations, those two entries ($1.0M and $0.5M) would add to the counted total; we hold to the stricter rule and say so.
          </p>
        </Part>

        {!proposal && coveragePart}

        {proposal && (
          <>
            <Part id="benchmark" title="Benchmark: your 2025 and 2026 transactions against our database">
              <p>
                The comparison so far asked whether our records are in your database. This asks the reverse. On 22 December 2026 all {CE_BENCHMARK_SCOPE.entries} entries in your public transactions directory
                were read. {CE_BENCHMARK_SCOPE.in_window} are dated 2025 or 2026, and {CE_BENCHMARK_SCOPE.grants} of those are grants to individual creators and projects, which our database is not built to hold.
                The other {CE_BENCHMARK_SCOPE.nonGrant} are company-level entries; {CE_BENCHMARK_SCOPE.slateEntries} of them are the development slate of one fund, counted as one event, which gives {CE_BENCHMARK.length} events.
              </p>
              <p>
                <b className="text-[color:var(--text)]">
                  Our database holds {CE_BENCHMARK.filter((r) => r.status === "Held").length} of the {CE_BENCHMARK.length} as live records, holds {CE_BENCHMARK.filter((r) => r.status === "Held, excluded").length} that our rules excluded,
                  and does not hold {CE_BENCHMARK.filter((r) => r.status === "Not held").length}.
                </b>{" "}
                In plain terms, our automated collection currently finds about a third of your 2025 and 2026 company-level transactions, while the register above found {CE_NOT_IN_THEIR_DB} records that your database does not hold.
                Neither side sees the whole sector, which is the case for comparing notes.
              </p>
              <Table heads={["Event", "Your entry", "Our database", "Note"]} min={900}>
                {CE_BENCHMARK.map((r) => (
                  <tr key={r.event}>
                    <td className="px-4 py-3 align-top font-medium text-[color:var(--text)]">{r.event}</td>
                    <td className="max-w-72 px-4 py-3 align-top text-xs leading-5">{r.theirs}</td>
                    <td className="whitespace-nowrap px-4 py-3 align-top text-xs"><b className="text-[color:var(--text)]">{r.status}</b></td>
                    <td className="max-w-72 px-4 py-3 align-top text-xs leading-5">{r.note}</td>
                  </tr>
                ))}
              </Table>
              <p className="text-xs">
                Method: each event was matched by company name against the targets and headlines in the Deal Intelligence database from 1 January 2025. A record held under an unrelated name would be missed.
                &quot;Held, excluded&quot; means the record exists but our ingest rules excluded it. Matched records were not compared field by field.
              </p>
            </Part>

            {coveragePart}

            <Part id="leads" title={`Leads for the public database: ${leads.length} records not found`}>
              <p>
                These {leads.length} records were not found in the public database by name, investor, acquirer or key word. They are listed newest first, each with the evidence label and the pages
                read, so your team can confirm or reject them against your own standards. Nothing here is offered as a correction: a record may be outside your scope, or held under a name
                this search could not match.
              </p>
              <Table heads={["Date", "Record", "What was reported", "Evidence", "Source"]} min={900}>
                {leads.map((r) => (
                  <tr key={r.name}>
                    <td className="whitespace-nowrap px-4 py-3 font-mono text-xs">{r.date}</td>
                    <td className="px-4 py-3 align-top font-medium text-[color:var(--text)]">{r.name}</td>
                    <td className="max-w-72 px-4 py-3 align-top text-xs leading-5">{r.what}</td>
                    <td className="px-4 py-3 align-top text-xs">{r.grade}</td>
                    <td className="px-4 py-3 align-top text-xs"><Src href={r.source} label={r.publisher} />{r.second && <><br /><Src href={r.second} label="Second source" /></>}</td>
                  </tr>
                ))}
              </Table>
              <p className="text-xs">One nuance from the wider search: Nation Media Group is listed in the database as an organisation, but its 2026 ownership change is not recorded as a transaction.</p>
            </Part>

            <Part id="uses" title="What this could offer each part of Communiqué">
              <p>Communiqué&apos;s public site describes four lines of work: media, research and data, advisory, and events. These are possible uses of the register in each, drawn only from the records above. They are ideas to test, not assumptions about your priorities.</p>
              <dl className="space-y-4">
                <div>
                  <dt className="font-medium text-[color:var(--text)]">Research and data</dt>
                  <dd>
                    {leads.length} sourced leads to verify (above), and {differences.length} of the {CE_TRANSACTION_COMPARISON.length} matched records with a difference to resolve ({differences.map((d) => d.record).join(", ")}).
                    The register also carries an evidence label and a reason for every uncounted row, which may be useful beside your reviewed values.
                  </dd>
                </div>
                <div>
                  <dt className="font-medium text-[color:var(--text)]">Media</dt>
                  <dd>
                    The five most recent records not found in the database, as items a newsroom may want to check: {leads.slice(0, 5).map((r) => `${r.name} (${r.date})`).join("; ")}. Each links to its reporting.
                  </dd>
                </div>
                <div>
                  <dt className="font-medium text-[color:var(--text)]">Advisory</dt>
                  <dd>
                    How the {CE_FINANCINGS.length} financings break down, which matters to anyone advising on what raises are really worth:{" "}
                    {kindCounts.map(([k, n]) => `${k} (${n})`).join("; ")}.
                    Three names recur: {CE_REPEAT_NAMES.map((r) => `${r.name} (${r.rows})`).join("; ")}. This is a sample of {CE_FINANCINGS.length + CE_OWNERSHIP.length} records, so it shows patterns to check, not conclusions about the market.
                  </dd>
                </div>
                <div>
                  <dt className="font-medium text-[color:var(--text)]">Events</dt>
                  <dd>
                    Ticketing is a visible cluster: {ticketing.length} of the {CE_FINANCINGS.length + CE_OWNERSHIP.length} records are ticketing businesses ({ticketing.join("; ")}). A fifth, Cloud9&apos;s purchase of M-Tickets, is held for the next edition.
                  </dd>
                </div>
              </dl>
            </Part>

            <Part id="rules" title="Counting rules side by side">
              <p>Where the two approaches treat the same question differently, in the entries read on 22 December 2026. Differences in treatment are not errors on either side.</p>
              <Table heads={["Question", "Public database, as seen in the entries read", "This register"]} min={860}>
                {[
                  ["Announced and completed", "Kept apart: its page states that announced is not completed.", "Kept apart: each ownership row carries a status, and where completion is not stated the row says so."],
                  ["Undisclosed and zero", "Kept apart: its page states that undisclosed is not zero. It reports 118 entries as undisclosed.", "Kept apart: undisclosed amounts are shown and never counted as zero."],
                  ["Currency conversion", "Converts a foreign-currency figure at a stated rate and date (for Mdundo, 6.3799 DKK per USD on 13 May 2026, Federal Reserve H.10).", "Uses a USD figure only where a source states one, including the source's own approximation, and does not convert."],
                  ["Location", "Records a wider geography per entry (for Rise of Fearless: Ethiopia, UAE headquarters, African markets).", "Counts a raise only where a source states an African location; Rise of Fearless and Vatar are shown but not counted."],
                  ["Packages with non-cash parts", "Records the headline package (Vibe Jungle, USD 400,000) and notes the mixed elements.", "Does not count the package, because the cash share is not stated."],
                  ["Grants", "Holds grants in the same database (165 entries, $5.8M where valued).", "Shows grants but never adds them to raise totals."],
                ].map(([q, a, b]) => (
                  <tr key={q}>
                    <td className="px-4 py-3 align-top font-medium text-[color:var(--text)]">{q}</td>
                    <td className="max-w-80 px-4 py-3 align-top text-xs leading-5">{a}</td>
                    <td className="max-w-80 px-4 py-3 align-top text-xs leading-5">{b}</td>
                  </tr>
                ))}
              </Table>
            </Part>
          </>
        )}

        {proposal ? (
          <Part id="proposal" title="A proposed pilot: three offers">
            <ol className="list-decimal space-y-3 pl-5">
              <li>
                <b className="text-[color:var(--text)]">A 30-day creative-economy radar.</b> Each week Deal Intelligence sends your team a list of candidate creative-economy
                transactions, each with source links and an evidence label (source count, corroboration, conflicts). The list comes from our daily collection of African deal
                announcements plus manual reading of creative-sector trade press. Your team verifies and publishes under its own standards, which stay final. It is free for the
                30 days, and either side can stop at any time; the pilot extends only if both sides want it to. One limit to be plain about: until 22 December our automated collection ran no creative-sector searches, and in the 60 days before it held only three
                creative-sector transactions. We then added 18 creative-sector searches. In a 12-month test on 22 December they surfaced 8 of your 18 events in news results, against the 6 our database held.
                General news searches will not reach the rest, and some searches are sparse by nature (ticketing returns one or two articles a year). The first two weeks of the pilot would therefore go to adding named trade-press and investor-release
                sources, with weekly lists from the third week and a manual read behind them, and a weekly list may be short.
              </li>
              <li>
                <b className="text-[color:var(--text)]">A two-way benchmark, repeated.</b> The benchmark above is the baseline. We would repeat it at day 30 and share the result either way, whether or not the pilot continues,
                so both sides can see whether the radar is adding records your database lacks. The register file (CSV) lists all {CE_FINANCINGS.length + CE_OWNERSHIP.length} records with their sources and a
                column for the name match, so your team can filter it.
              </li>
              <li>
                <b className="text-[color:var(--text)]">Check the match and agree labels together.</b> Review the {leads.length} leads and the {differences.length} differences above, and decide whether a
                source-count label and a reason for every uncounted row would be useful beside your reviewed values. Any correction you send will be recorded in the next edition.
              </li>
              <li>
                <b className="text-[color:var(--text)]">A possible destination: a co-branded quarterly review.</b> If the pilot works, a quarterly Africa creative-economy capital review under your
                brand: capital by segment, ownership changes, source-labelled tables, a short methods note and a log of differences with your database. Communiqué would lead editorially and on
                distribution, and Deal Intelligence would supply the data layer and verification support. The first edition could cover January to March 2027.
              </li>
              <li><b className="text-[color:var(--text)]">Discuss commercial terms last.</b> If a joint review or data arrangement is worth doing, the parties decide whether any referral, revenue-share or licence terms apply. No rate is proposed or assumed here, and any agreement would need legal review.</li>
            </ol>
            <p>No funding commitment, endorsement or partnership is assumed.</p>
          </Part>
        ) : (
          <Part id="next-step" title="A practical next step">
            <p>A fuller register needs a second source for every single-source row, primary releases for the weakest ones, the pages that could not be read in this review checked by hand, and a row-by-row check of amounts and dates against the public database.</p>
          </Part>
        )}

        <Part id="method" title="Method and limitations">
          <ul className="list-disc space-y-2 pl-5">
            <li>Sources were found by web search and each cited page was read in full on {CE_READ_DATE}. Pages that could not be read in full were not used as evidence, and no mirror copies were used. Search snippets alone were never used as evidence.</li>
            <li>Segments were searched separately (music, live events and ticketing; film, television and media; gaming, creators and digital content). Coverage of 2025 is thinner than 2026.</li>
            <li>A financing and an ownership change are never added together. Only raises with a stated USD figure and an African location are counted; the instrument is not always stated, which the type column shows. Some dates come from article headers or URLs, and conflicts are shown.</li>
            <li>Several rows come from a single trade-press article or an investor release. Every row was re-read against its cited pages a second time on 22 December 2026, which corrected several statuses, dates and base locations; the evidence column says which pages support each row.</li>
            <li>The name match against the public database read entry titles ({CE_MATCH_ENTRIES_READ} entries) using the public pages a visitor sees. The {CE_TRANSACTION_COMPARISON.length} matched entries were then opened and compared field by field; the unmatched records were not compared.</li>
            <li>This is a sample of public information, not a census or an estimate of the size of the creative economy.</li>
          </ul>
        </Part>

        <section className="border-t hairline pt-8">
          <p className="text-xs leading-5 text-[color:var(--dim)]">
            Citation: Deal Intelligence (2026). {REPORT_TITLE}, Version 3, first prepared 21 December 2026 and updated 22 December 2026.
            {proposal && " Proposal status: for discussion only; not reviewed or endorsed by Communiqué."}
          </p>
        </section>
      </Container>
    </PublicPage>
  );
}
