import type { ReactNode } from "react";
import { PublicPage } from "../PublicPage";
import { Container } from "../primitives";
import { CHECK, SOURCED } from "../../lib/corporate-actions-report-data";
import { BANDS, CROWDED, HELD_V2, LARGEST, MISSED, MONTH_COUNTS, REPORT_DATE_V2, TOP_SHARES, TOTALS, YEARS } from "../../lib/corporate-actions-v2-data";

export const REPORT_TITLE = "Corporate actions on Nigerian shares: what the exchange's own daily price lists show";
export const REPORT_DESCRIPTION =
  `Version 2 reads every Nigerian Exchange daily price list we could open, from July 2014 to December 2026, and counts the days on which the exchange changed a share's reference price: ${TOTALS.counted} days across ${TOTALS.shares} shares, plus ${TOTALS.sourced} actions tied to a press report or notice we read. ${TOTALS.inTable - TOTALS.stored} rows the lists cannot support are set aside and listed, and the type of each re-pricing is not named. Every limit is stated. With the data.`;

const csvPath = "/reports/ngx-corporate-actions-2026-v2.csv";
const daysCsvPath = "/reports/ngx-corporate-actions-2026-v2-set-aside-days.csv";
const pdfStandard = "/reports/ngx-corporate-actions-2026-v2.pdf";
const pdfProposal = "/reports/ngx-corporate-actions-cscs-v2.pdf";

const MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"];
const day = (iso: string) => {
  const [y, m, d] = iso.split("-").map(Number);
  return `${d} ${MONTHS[m - 1]} ${y}`;
};
const price = (n: number | null) => (n === null ? "none" : n.toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 4 }));
const naira = (t: string) => t.replace(/\bN(?=\d)/g, "₦");
const cap = (t: string | null) => (t ? naira(t.charAt(0).toUpperCase() + t.slice(1)) : "");
const TYPE: Record<string, string> = {
  cash_dividend: "Cash dividend", bonus: "Bonus issue", rights: "Rights issue", split: "Split", consolidation: "Consolidation",
  reconstruction: "Reconstruction", redenomination: "Redenomination", multiple: "Bonus and dividend", unclassified: "Not named",
};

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
            {heads.map((h) => <th key={h} className="px-4 py-3 font-medium">{h}</th>)}
          </tr>
        </thead>
        <tbody className="divide-y divide-[color:var(--line)]">{children}</tbody>
      </table>
    </div>
  );
}

const pct = (n: number, of: number) => `${((100 * n) / of).toFixed(1)}%`;
const mono = "px-4 py-3 font-mono text-xs tabular-nums print:px-2 print:py-2";

export function CorporateActionsReport({ variant }: { variant: "proposal" | "standard" }) {
  const proposal = variant === "proposal";
  const reproduced = SOURCED.filter((a) => a.differencePct !== null && Math.abs(a.differencePct) <= 1);
  const notReproduced = SOURCED.filter((a) => a.differencePct !== null && Math.abs(a.differencePct) > 1);
  const setAside = TOTALS.inTable - TOTALS.stored;
  const unreadableYears = YEARS.filter((y) => y.listsUnreadable > 0).length;
  const y16 = YEARS.find((y) => y.year === 2016)!;
  const spring16 = y16.unreadableDays.filter((d) => d < "2016-06-01");
  const refusedYears = YEARS.filter((y) => y.refusedForDates > 0).map((y) => y.year).join(", ");
  const raisedShare = Math.round((100 * TOTALS.raised) / (TOTALS.raised + TOTALS.counted));
  const crowdedUp = Math.round((100 * TOTALS.upOnCrowdedDays) / TOTALS.crowdedRows);
  const crowdMin = Math.min(...CROWDED.map((c) => c.shares));
  const crowdMax = Math.max(...CROWDED.map((c) => c.shares));
  const notDays = TOTALS.gapDays + TOTALS.crowdedDays;
  return (
    <PublicPage>
      <Container className="max-w-5xl pb-24 pt-16 sm:pt-24">
        {proposal && (
          <div className="rounded-2xl border hairline bg-[color:var(--panel)] p-6 sm:p-8">
            <p className="eyebrow">Proposed research exchange with CSCS</p>
            <p className="h2 mt-4 !text-[clamp(1.6rem,1.1rem+2vw,2.5rem)]">Checking public corporate action dates against the register</p>
            <p className="lede mt-4 max-w-2xl">
              A small first step: for a handful of Nigerian shares, we compare the dates and terms we hold from public sources with
              the entitlement dates your records show, and we report every difference and the rule behind it.
            </p>
            <p role="note" className="mt-6 rounded-lg border border-[color:var(--line-strong)] px-4 py-3 text-xs leading-5 text-[color:var(--muted)]">
              <b className="text-[color:var(--text)]">Status: proposal for discussion.</b> Prepared by Deal Intelligence.
              CSCS has not reviewed, endorsed or approved this proposal, and no partnership exists.
            </p>
          </div>
        )}

        <p className={proposal ? "eyebrow mt-14" : "eyebrow"}>Deal Intelligence research · Nigeria · Version 2</p>
        <h1 className="h2 mt-5 !text-[clamp(1.9rem,1.2rem+2.6vw,3rem)]">{REPORT_TITLE}</h1>
        <p className="lede mt-4 max-w-3xl">
          A bonus issue, a dividend or a reconstruction changes what a share is worth on the day it goes ex-entitlement, and the
          exchange publishes the new reference price in its daily list. Version 2 reads every daily list we could open from 2014 to
          2026 against that rule, ties eight actions to a source we read, and sets out every limit of the lists and what was done
          about each. It states what it cannot prove.
        </p>
        <dl className="mt-6 grid gap-x-8 gap-y-2 text-sm sm:grid-cols-2">
          <div className="flex gap-2"><dt className="text-[color:var(--dim)]">Prepared</dt><dd>{REPORT_DATE_V2}, version 2</dd></div>
          <div className="flex gap-2"><dt className="text-[color:var(--dim)]">Basis</dt><dd>NGX daily price lists, July 2014 to December 2026; press reports and notices as linked</dd></div>
          {proposal && <div className="flex gap-2"><dt className="text-[color:var(--dim)]">Status</dt><dd>Discussion proposal; not endorsed</dd></div>}
        </dl>

        <div className="mt-8 grid gap-3 sm:grid-cols-3">
          <div className="rounded-xl border hairline p-4">
            <p className="h3 text-[1.75rem] tabular-nums">{TOTALS.counted}</p>
            <p className="mt-1 text-xs leading-5 text-[color:var(--muted)]">days on which the exchange changed a share&apos;s reference price, July 2014 to December 2026, across {TOTALS.shares} shares. The type is not named and the cause is inferred, not confirmed.</p>
          </div>
          <div className="rounded-xl border hairline p-4">
            <p className="h3 text-[1.75rem] tabular-nums">{TOTALS.sourced} sourced</p>
            <p className="mt-1 text-xs leading-5 text-[color:var(--muted)]">corporate actions tied to a press report or notice we read. The scan found {TOTALS.sourcedFound} of them on its own, which is a measure of what it misses.</p>
          </div>
          <div className="rounded-xl border hairline p-4">
            <p className="h3 text-[1.75rem] tabular-nums">{setAside} set aside</p>
            <p className="mt-1 text-xs leading-5 text-[color:var(--muted)]">rows the lists cannot support, and {TOTALS.held} more held for a source. Each is in the CSV with its reason, and none is counted above.</p>
          </div>
        </div>

        <p className="mt-6 flex flex-wrap items-center gap-x-5 gap-y-2 text-sm print:hidden">
          <a className="btn" href={proposal ? pdfProposal : pdfStandard} download>Download the report (PDF)</a>
          <a className="btn" href={csvPath} download>Download the figures (CSV)</a>
          <a className="btn" href={daysCsvPath} download>Download the days set aside (CSV)</a>
        </p>

        <Part id="finding" title="What the evidence supports">
          <ul className="list-disc space-y-2 pl-5">
            <li><b className="text-[color:var(--text)]">The exchange adjusts the reference price, so a move beyond 10% is not an error.</b> NGX holds a share to 10% a day against its reference price. On an ex-entitlement day it adjusts that reference, and the close then moves within 10% of the new figure. Dividends and bonus issues lower it; a share reconstruction can raise it (Mansard moved from ₦0.83 to ₦3.32, Unity Bank from ₦0.50 to ₦4.52). A raw close to close change can therefore exceed 10% in either direction with nothing wrong.</li>
            <li><b className="text-[color:var(--text)]">{CHECK.adjusted} of {CHECK.shares} flagged share events are such reference-price adjustments.</b> {CHECK.dividendSized} are dividend sized (factors 0.75 to 1.00). {CHECK.closedAbove} of them closed 8.5% or more above the new reference and {CHECK.closedBelow} closed 8.5% or more below it, which is why a bonus ratio can look up to 10% out when it is checked against the first close.</li>
                      <li><b className="text-[color:var(--text)]">How to read the count.</b> {SOURCED.length} rows are tied to a press report or notice we read, and their terms reproduce the exchange&apos;s reference within 1% for {SOURCED.length - 1} of {SOURCED.length}. The other {TOTALS.counted} are observations in the exchange&apos;s own lists: the reference was lower than the previous close on that day, with no source read for what the entitlement was. They carry the grade &quot;exchange reference&quot; and no type, and should not be cited as verified corporate actions.</li>
<li><b className="text-[color:var(--text)]">The price list shows that a re-pricing happened, not what it was.</b> A row from the list alone carries no type. We never infer a bonus or a split from the size of the factor. A source gives the type and the terms.</li>
            <li><b className="text-[color:var(--text)]">The lists have faults of their own, and they are measured.</b> Across thirteen years {TOTALS.mislabelled} library files held another day&apos;s list, {TOTALS.listsUnreadable} lists could not be read, and {notDays} days could not be compared. An unchecked read of 2024 alone gave 986 candidate days. {TOTALS.counted} counted days remain across all thirteen years, and {setAside} rows were set aside. The section on limits lists each one.</li>
            <li><b className="text-[color:var(--text)]">More years show the same shape as 2024.</b> The median fall in the reference is {TOTALS.medianDropPct}%. April to June hold {pct(TOTALS.aprToJun, TOTALS.counted)} of the counted days and March to September {pct(TOTALS.marToSep, TOTALS.counted)}, the months in which dividends and bonus issues are declared. That pattern is what entitlements would produce. It is a consistency check on the method and not a classification of any one row.</li>
          </ul>
        </Part>

        <Part id="mechanism" title="How an entitlement shows in the list">
          <p>
            NGX&apos;s daily price list carries, for each share, the previous close (PCLOSE, the reference for the day) and the day&apos;s
            close. When the two differ and the previous day&apos;s close was on the list, the exchange moved the reference. We found no
            published rule for how it sets the new figure, so we tested it against sources: in the dividend case below the reference is the
            previous close less the declared dividend, and in every bonus case we tied to a source the reference matched the stated terms
            within 1%.
          </p>
          <p>
            Example, UBA on 3 April 2019: the previous close was ₦7.50, the reference ₦6.85, and the close ₦6.30. A final dividend of
            ₦0.65 was paid to the register as at 2 April, so the reference is the previous close less the dividend. The close sits
            8% under the reference, inside the daily limit.
          </p>
        </Part>

        <Part id="check" title="The 107 flagged events, read against the exchange's list">
          <p>
            We flagged close to close moves larger than the daily limit on ordinary shares. For each of the {CHECK.events} events we
            downloaded the price list for the day and read the share&apos;s row. {CHECK.funds} are exchange traded funds on NGX&apos;s
            fund list and are excluded, leaving {CHECK.shares} shares.
          </p>
          <Table heads={["Finding", "Events", "Detail"]} min={600}>
            <tr><td className="px-4 py-3 font-medium text-[color:var(--text)]">Exchange re-pricing of the reference price</td><td className={mono}>{CHECK.adjusted}</td><td className="px-4 py-3 text-xs leading-5">Reference differs from the previous close and the close is within the daily limit of the new reference. Factors {CHECK.factorLow} to {CHECK.factorHigh}, median {CHECK.factorMedian}.</td></tr>
            <tr><td className="px-4 py-3 font-medium text-[color:var(--text)]">Break of the limit, reference left alone</td><td className={mono}>{CHECK.unadjusted}</td><td className="px-4 py-3 text-xs leading-5">Listed below. We report them as data quality findings and do not store them as actions.</td></tr>
          </Table>
          <Table heads={["Share", "Date", "Move", "Status"]} min={620}>
            {CHECK.unadjustedBreaks.map((b) => (
              <tr key={b.symbol}>
                <td className="px-4 py-3 font-medium text-[color:var(--text)]">{b.symbol}</td>
                <td className={mono}>{day(b.date)}</td>
                <td className={mono}>{b.move}</td>
                <td className="px-4 py-3 text-xs leading-5">{b.note}</td>
              </tr>
            ))}
          </Table>
        </Part>

        <Part id="sourced" title="Eight actions tied to a source we read">
          <p>
            Each row below has a press report or an exchange or issuer notice that we read, and the price list shows the same day. The
            terms in the source give a reference price, and the table compares it with the one the exchange used.
          </p>
          <Table heads={["Share", "Ex-day", "Action and terms", "Previous close", "Reference", "Terms imply", "Difference", "Source"]} min={1040}>
            {SOURCED.map((a) => (
              <tr key={a.symbol}>
                <td className="px-4 py-3 font-medium text-[color:var(--text)]">{a.symbol}</td>
                <td className={mono}>{day(a.effective)}</td>
                <td className="px-4 py-3 text-xs leading-5"><b className="text-[color:var(--text)]">{TYPE[a.type] ?? a.type}.</b> {cap(a.terms)}</td>
                <td className={mono}>{price(a.previousClose)}</td>
                <td className={mono}>{price(a.reference)}</td>
                <td className={mono}>{price(a.impliedReference)}</td>
                <td className={mono}>{a.differencePct === null ? "none" : `${a.differencePct > 0 ? "+" : ""}${a.differencePct.toFixed(2)}%`}</td>
                <td className="px-4 py-3 text-xs leading-5">
                  <a className="text-verified hover:underline" href={a.sourceUrl} rel="noopener noreferrer" target="_blank">{a.publisher}</a>
                  <span className="block text-[color:var(--dim)]">{a.evidence === "notice" ? "Notice" : "Press report"}{a.sourceDate ? `, ${day(a.sourceDate)}` : ""}</span>
                </td>
              </tr>
            ))}
          </Table>
          <p>
            {reproduced.length} of the {SOURCED.length} reproduce the exchange&apos;s reference within 1%. {notReproduced.map((a) => a.symbol).join(" and ")}{" "}
            {notReproduced.length === 1 ? "does not" : "do not"}: the stated 1 for 10 reconstruction implies {price(notReproduced[0]?.impliedReference ?? null)} and the exchange used {price(notReproduced[0]?.reference ?? null)},
            and the previous close we hold is from 10 April, 17 days before the ex-day, after a suspension. We report the gap and do not
            adjust either figure.
          </p>
        </Part>

        <Part id="years" title="Thirteen years of price lists, one year at a time">
          <p>
            We read every daily price list we could open from July 2014 to December 2026 ({TOTALS.listsRead} of {TOTALS.listsInRange} lists in
            range) and compared each share&apos;s reference with its previous close. A year with unreadable lists is a lower bound, not a
            count, so the table shows what each year allowed.
          </p>
          <Table heads={["Year", "Lists read", "Not readable", "Mislabelled", "Days not comparable", "Counted", "Rows set aside", "Held"]} min={860}>
            {YEARS.map((y) => (
              <tr key={y.year}>
                <td className={mono}>{y.year}</td>
                <td className={mono}>{y.listsRead} of {y.listsInRange}</td>
                <td className={mono}>{y.listsUnreadable}</td>
                <td className={mono}>{y.mislabelled}</td>
                <td className={mono}>{y.gapDays + y.crowdedDays}</td>
                <td className={mono}>{y.counted}</td>
                <td className={mono}>{y.crowdedRows + y.raisedRows}</td>
                <td className={mono}>{y.heldRows}</td>
              </tr>
            ))}
            <tr className="font-medium text-[color:var(--text)]">
              <td className={mono}>All</td>
              <td className={mono}>{TOTALS.listsRead} of {TOTALS.listsInRange}</td>
              <td className={mono}>{TOTALS.listsUnreadable}</td>
              <td className={mono}>{TOTALS.mislabelled}</td>
              <td className={mono}>{notDays}</td>
              <td className={mono}>{TOTALS.counted}</td>
              <td className={mono}>{setAside}</td>
              <td className={mono}>{TOTALS.held}</td>
            </tr>
          </Table>
          <p>
            <b className="text-[color:var(--text)]">2016 is the weakest year.</b> {y16.listsUnreadable} lists could not be read,
            {" "}{spring16.length} of them between {day(spring16[0])} and {day(spring16[spring16.length - 1])}, across the end of
            March and most of April. April is the busiest month in the other years, with {MONTH_COUNTS[3]} counted days. {y16.mislabelled} library files hold other days&apos; lists, and {y16.refusedForDates} rows were refused by the table&apos;s date rule
            for that reason. The 2016 figure of {y16.counted} is a lower bound. 2022 and 2023 also lost {YEARS.find((y) => y.year === 2022)!.listsUnreadable} and {YEARS.find((y) => y.year === 2023)!.listsUnreadable} lists.
          </p>
        </Part>

        <Part id="pattern" title={`What the ${TOTALS.counted} re-pricings look like`}>
          <p>
            Each counted day is one on which the reference was lower than the previous close. Sized by the fall in the reference:
          </p>
          <Table heads={["Fall in the reference", "Counted days", "Share of the counted days"]} min={520}>
            {BANDS.map((b) => (
              <tr key={b.label}><td className="px-4 py-3 text-xs leading-5">{b.label}</td><td className={mono}>{b.rows}</td><td className={mono}>{pct(b.rows, TOTALS.counted)}</td></tr>
            ))}
          </Table>
          <p>
            The ten shares that were re-priced on the most days: {TOP_SHARES.map((t) => `${t.symbol} (${t.days})`).join(", ")}. A share that appears often
            has a reference that moves often. The list does not say whether that is dividends, bonus issues or a previous close that is
            wrong, so the figure is a count of days and nothing more.
          </p>
          <p>
            The {LARGEST.length} falls of more than 25% are listed below. A fall that large is the size of a bonus issue, a split or a reconstruction. We do not name any
            of them: each needs a source before it is called one.
          </p>
          <Table heads={["Share", "Ex-day", "Previous close", "Reference", "Reference as a multiple of the close"]} min={680}>
            {LARGEST.map((l) => (
              <tr key={l.symbol + l.effective}>
                <td className="px-4 py-3 font-medium text-[color:var(--text)]">{l.symbol}</td>
                <td className={mono}>{day(l.effective)}</td>
                <td className={mono}>{price(l.previousClose)}</td>
                <td className={mono}>{price(l.reference)}</td>
                <td className={mono}>{l.factor.toFixed(3)}</td>
              </tr>
            ))}
          </Table>
          <p>Counts by month, January to December: {MONTH_COUNTS.join(", ")}.</p>
        </Part>

        <Part id="limits" title="Every limit, and what was done about it">
          <p>
            Each row names a way the lists or the method can mislead, the figure for it, the rule applied, and what remains. The rules are in the
            engine&apos;s code and have tests.
          </p>
          <Table heads={["Limit", "What we found", "What we did", "What remains"]} min={980}>
            {[
              ["Lists we could not read", `${TOTALS.listsUnreadable} of ${TOTALS.listsInRange} lists in range, in ${unreadableYears} of the 13 years, could not be read. All downloaded. In ${TOTALS.noReferenceColumn} the file holds a price and a percent change for each share but no previous close column, so the reference price is not in it. In ${TOTALS.emptyEquityTable} the equity table is empty.`,
                `We tried to imply the reference from the price and percent change, which gave ${TOTALS.impliedCandidates} candidates split ${TOTALS.impliedFalls} falls to ${TOTALS.impliedRises} rises, which is noise. We tested the adjusted figures printed in brackets in the gainers and losers file on ${TOTALS.bracketDays} days already read: ${TOTALS.bracketMatched} of ${TOTALS.bracketFigures} matched a known reference. Neither is used. A share's change across a missing list is compared with the last list we hold, and the next three rules catch the days this distorts. Every unreadable day is in the days CSV.`, "These days are not recoverable from this part of the library. Years with unreadable lists are lower bounds. 2016 is the weakest."],
              ["Files that hold another day's list", `${TOTALS.mislabelled} library files hold a list for a different day. ${TOTALS.refusedForDates} rows (${refusedYears}) were refused by the table's rule that the previous day precedes the ex-day.`,
                "We read the date inside the list, not the file name, and treat the labelled day as having no list of its own.", "The real list for each labelled day is missing from our copy."],
              ["Days when a quarter of the board differed", `${TOTALS.gapDays} days. A real entitlement day touches a few shares, and these touched a large part of the board.`,
                "None of their rows is counted. They are unverified, not events.", "Real events on those days cannot be seen from this copy."],
              ["Days when 10 or more shares differed", `${TOTALS.crowdedDays} days with ${crowdMin} to ${crowdMax} shares each, ${TOTALS.crowdedRows} rows. No other day has more than ${TOTALS.quietDayMax}. On these days ${crowdedUp}% of the references were above the previous close, against ${raisedShare}% elsewhere.`,
                "A new rule sets aside any day with 10 or more shares re-priced. None of the rows is counted.", "The rows are still in the database table. The CSV marks them, and the table has no flag column."],
              ["References above the previous close", `${TOTALS.raised} rows, all rises of 11% or less. A dividend, bonus issue, rights issue or split lowers the reference. Only a consolidation raises it, and by a multiple (Mansard rose from ₦0.83 to ₦3.32).`,
                "A new rule sets these rows aside. A small rise looks like a previous close taken from a list that is no longer the day before.", "A genuine small rise would be missed. None is known."],
              ["Previous close far from the ex-day", `${TOTALS.held} rows had a previous close more than 7 days before the ex-day.`,
                "Held for a source, not counted and not discarded. They are listed below.", "A suspension and a hole in our copy look the same."],
              ["Very small falls", `${TOTALS.underHalfPercent} counted days fell by less than 0.5%.`,
                "Kept, because a small cash dividend produces exactly this. They have a band of their own in the table above.", "A reader who wants only larger moves can drop the band."],
              ["No type", `All ${TOTALS.counted} counted days carry the grade exchange reference and no type.`,
                "We never infer a bonus or a split from the size of the fall. Only the sourced rows carry a type.", "The type needs a source for each row."],
              ["What the scan misses", `The scan found ${TOTALS.sourcedFound} of the ${TOTALS.sourced} actions we tied to a source. ${MISSED.map((m) => `${m.symbol} on ${day(m.effective)}: ${m.why}`).join("; ")}.`,
                "We report the miss rate and do not adjust it away.", "The counted days are a lower bound on re-pricings."],
              ["Entitlements the list cannot show", "An action that leaves the reference unchanged does not appear in a price list. A share absent from the list that day is not compared.",
                "Not countable from this source, and stated.", "The register is the way to find them."],
              ["Sources can be wrong", "Press reports and notices can be wrong or late, and a source may give a record date and a closure period that disagree.",
                "We show both dates where a source gives two, and the table compares each source with the exchange's reference.", "Eight rows only."],
              ["Not the register", "This is a public source cross-check.", "It is not authoritative, and the entitlement records of the depository and the exchange take precedence.", "A comparison with the register would settle the open rows."],
            ].map(([a, b, c, d]) => (
              <tr key={a}>
                <td className="px-4 py-3 align-top text-xs font-medium leading-5 text-[color:var(--text)]">{a}</td>
                <td className="px-4 py-3 align-top text-xs leading-5">{b}</td>
                <td className="px-4 py-3 align-top text-xs leading-5">{c}</td>
                <td className="px-4 py-3 align-top text-xs leading-5">{d}</td>
              </tr>
            ))}
          </Table>
        </Part>

        <Part id="set-aside" title="Days and rows set aside, in full">
          <p>
            Nothing set aside is hidden. Each row is in the rows CSV with its status and the reason, and each day, with the lists that could
            not be read, is in the days CSV.
          </p>
          <Table heads={["Day set aside", "Shares re-priced", "Share with the reference above the previous close"]} min={620}>
            {CROWDED.map((c) => (
              <tr key={c.date}><td className={mono}>{day(c.date)}</td><td className={mono}>{c.shares}</td><td className={mono}>{Math.round(c.aboveCloseShare * 100)}%</td></tr>
            ))}
          </Table>
          <p>
            <b className="text-[color:var(--text)]">Held for a source.</b> {HELD_V2.map((h) => `${h.symbol} (${day(h.effective)}, previous close ${price(h.previousClose)} from ${h.days} days earlier, reference ${price(h.reference)})`).join("; ")}.
            The share is absent from the lists in between, so a real re-pricing and a hole in our copy look the same.
          </p>
        </Part>

        <Part id="grades" title="How each row is graded">
          <ul className="list-disc space-y-2 pl-5">
            <li><b className="text-[color:var(--text)]">Exchange reference.</b> The exchange&apos;s own list shows a reference that differs from the previous close. It proves a re-pricing took effect that day. It cannot name the type, which stays not named.</li>
            <li><b className="text-[color:var(--text)]">Press report.</b> A named press report gives the type and terms. The link is on the row.</li>
            <li><b className="text-[color:var(--text)]">Set aside.</b> A row the lists cannot support, for the reason on the row. It is not counted and not deleted.</li>
            <li><b className="text-[color:var(--text)]">Notice.</b> An exchange or issuer notice gives the type and terms.</li>
          </ul>
          <p>
            Evidence only moves up. A rescan of the price lists cannot lower a row or blank a type that a source established, and no row is
            marked confirmed or verified by hand. A rights issue is both a corporate action and a capital raise, so it keeps its row here and
            is linked to its deal record by reference, not copied.
          </p>
        </Part>

        {proposal ? (
          <Part id="proposal" title="A proposed first step with CSCS">
            <ol className="list-decimal space-y-2 pl-5">
              <li><b className="text-[color:var(--text)]">Compare a sample together.</b> CSCS names a handful of shares. We show the ex-day, the reference move and the source we hold for each, and your team tells us where the entitlement dates or terms differ.</li>
              <li><b className="text-[color:var(--text)]">Publish the result either way,</b> including every date we had wrong and the rule that changes as a result.</li>
              <li><b className="text-[color:var(--text)]">Say what a public cross-check is worth to you,</b> if anything. It complements the register and is not a replacement for it.</li>
            </ol>
            <p>No funding, data supply, endorsement or partnership is assumed. Public sources only.</p>
          </Part>
        ) : (
          <Part id="next-step" title="A practical next step">
            <p>
              The natural check on this work is the register itself. A comparison of our dates and terms with the entitlement records for a
              sample of shares would show where public sources are wrong or late, and the result should be published whatever it shows.
            </p>
          </Part>
        )}

        <Part id="method" title="Method and limitations">
          <ul className="list-disc space-y-2 pl-5">
            <li>The exchange lists are NGX&apos;s public daily price lists from its document library, read one request at a time. A reference price is compared with the previous close in our own copy of the lists, so a missing or mislabelled list creates false differences. We detect these days and set them aside, but real events on those days cannot be seen.</li>
            <li>The check of {CHECK.events} events (version 1) covers moves flagged by a close to close test. The 2014 to 2026 read compares every share on every list we could open, so it also finds re-pricings smaller than the daily limit.</li>
            <li>The counts rest on the rules in src/engines/corporate_actions.py, which have tests, and on the frozen scan in seed/ngx_scan_2014_2026.json. Rebuild them with scripts/build_corporate_actions_v2_data.py.</li>
            <li>Price history for the lists begins in July 2014. Shares that were suspended can leave a long gap between the previous close and the ex-day. Those rows are held for a source.</li>
            <li>The sourced rows rest on press reports and notices we read. Press reports can be wrong or late, and a source may give a record date and a closure period that disagree. We show both when a source does.</li>
            <li>This is not the register, and it is not authoritative. It is a public-source cross-check, and the entitlement records of the depository and the exchange take precedence.</li>
            <li>Live deal records are separate. Bonus issues, splits, reconstructions and dividends bring no new money or change of control, so they are not deals. Only a rights issue is both, and it is linked, not copied.</li>
            <li>Methodology: <a className="text-verified hover:underline" href="/methodology">deal-intelligence.app/methodology</a>.</li>
          </ul>
        </Part>

        <section className="border-t hairline pt-8">
          <p className="text-xs leading-5 text-[color:var(--dim)]">
            Citation: Deal Intelligence (2026). {REPORT_TITLE}, Version 2, prepared {REPORT_DATE_V2}.
            {proposal && " Proposal status: for discussion only; not reviewed or endorsed by CSCS."}
          </p>
        </section>
      </Container>
    </PublicPage>
  );
}
