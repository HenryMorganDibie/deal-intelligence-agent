import type { ReactNode } from "react";
import { PublicPage } from "../PublicPage";
import { Container } from "../primitives";
import { CHECK, HELD, REPORT_DATE, SCAN_2024, SOURCED } from "../../lib/corporate-actions-report-data";

export const REPORT_TITLE = "Corporate actions on Nigerian shares: what the exchange's own daily price lists show";
export const REPORT_DESCRIPTION =
  "Every price event we flagged on the Nigerian Exchange was read against the exchange's own daily price list. 103 of 105 are re-pricings of the reference price, which is how the exchange treats an entitlement, and 2 are unexplained breaks of the daily limit. Eight actions are tied to a press report or notice we read. A further 79 re-pricings in 2024 rest on the exchange list alone and are not independently verified. With the data.";

const csvPath = "/reports/ngx-corporate-actions-2026-v1.csv";
const pdfStandard = "/reports/ngx-corporate-actions-2026-v1.pdf";
const pdfProposal = "/reports/ngx-corporate-actions-cscs-v1.pdf";

const MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"];
const day = (iso: string) => {
  const [y, m, d] = iso.split("-").map(Number);
  return `${d} ${MONTHS[m - 1]} ${y}`;
};
const price = (n: number | null) => (n === null ? "none" : n.toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 4 }));
const cap = (t: string | null) => (t ? t.charAt(0).toUpperCase() + t.slice(1) : "");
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

const mono = "px-4 py-3 font-mono text-xs tabular-nums print:px-2 print:py-2";

export function CorporateActionsReport({ variant }: { variant: "proposal" | "standard" }) {
  const proposal = variant === "proposal";
  const reproduced = SOURCED.filter((a) => a.differencePct !== null && Math.abs(a.differencePct) <= 1);
  const notReproduced = SOURCED.filter((a) => a.differencePct !== null && Math.abs(a.differencePct) > 1);
  const stored = SOURCED.length + SCAN_2024.stored;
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

        <p className={proposal ? "eyebrow mt-14" : "eyebrow"}>Deal Intelligence research · Nigeria · Version 1</p>
        <h1 className="h2 mt-5 !text-[clamp(1.9rem,1.2rem+2.6vw,3rem)]">{REPORT_TITLE}</h1>
        <p className="lede mt-4 max-w-3xl">
          A bonus issue, a dividend or a reconstruction changes what a share is worth on the day it goes ex-entitlement, and the
          exchange publishes the new reference price in its daily list. This note reads those lists against the price events we
          flagged, ties eight actions to a source we read, and shows where the lists themselves go wrong. It states what it cannot prove.
        </p>
        <dl className="mt-6 grid gap-x-8 gap-y-2 text-sm sm:grid-cols-2">
          <div className="flex gap-2"><dt className="text-[color:var(--dim)]">Prepared</dt><dd>{REPORT_DATE}, version 1</dd></div>
          <div className="flex gap-2"><dt className="text-[color:var(--dim)]">Basis</dt><dd>NGX daily price lists, 2014 to 2026; press reports and notices as linked</dd></div>
          {proposal && <div className="flex gap-2"><dt className="text-[color:var(--dim)]">Status</dt><dd>Discussion proposal; not endorsed</dd></div>}
        </dl>

        <div className="mt-8 grid gap-3 sm:grid-cols-3">
          <div className="rounded-xl border hairline p-4">
            <p className="h3 text-[1.75rem] tabular-nums">{CHECK.adjusted} of {CHECK.shares}</p>
            <p className="mt-1 text-xs leading-5 text-[color:var(--muted)]">flagged share events had the exchange change the reference price that day, which is how it treats an entitlement. The cause is inferred, not confirmed, unless a source is linked.</p>
          </div>
          <div className="rounded-xl border hairline p-4">
            <p className="h3 text-[1.75rem] tabular-nums">{CHECK.unadjusted}</p>
            <p className="mt-1 text-xs leading-5 text-[color:var(--muted)]">moves broke the 10% daily limit with the reference left alone. Neither has a notice we could find.</p>
          </div>
          <div className="rounded-xl border hairline p-4">
            <p className="h3 text-[1.75rem] tabular-nums">{SOURCED.length} sourced</p>
            <p className="mt-1 text-xs leading-5 text-[color:var(--muted)]">corporate actions tied to a press report or notice we read. A further {SCAN_2024.stored} 2024 re-pricings are stored from the exchange list alone and are not independently verified as corporate actions ({stored} rows on {REPORT_DATE}).</p>
          </div>
        </div>

        <p className="mt-6 flex flex-wrap items-center gap-x-5 gap-y-2 text-sm print:hidden">
          <a className="btn" href={proposal ? pdfProposal : pdfStandard} download>Download the report (PDF)</a>
          <a className="btn" href={csvPath} download>Download the figures (CSV)</a>
        </p>

        <Part id="finding" title="What the evidence supports">
          <ul className="list-disc space-y-2 pl-5">
            <li><b className="text-[color:var(--text)]">The exchange adjusts the reference price, so a move beyond 10% is not an error.</b> NGX holds a share to 10% a day against its reference price. On an ex-entitlement day it adjusts that reference, and the close then moves within 10% of the new figure. Dividends and bonus issues lower it; a share reconstruction can raise it (Mansard moved from N0.83 to N3.32, Unity Bank from N0.50 to N4.52). A raw close to close change can therefore exceed 10% in either direction with nothing wrong.</li>
            <li><b className="text-[color:var(--text)]">{CHECK.adjusted} of {CHECK.shares} flagged share events are such reference-price adjustments.</b> {CHECK.dividendSized} are dividend sized (factors 0.75 to 1.00). {CHECK.closedAbove} of them closed 8.5% or more above the new reference and {CHECK.closedBelow} closed 8.5% or more below it, which is why a bonus ratio can look up to 10% out when it is checked against the first close.</li>
                      <li><b className="text-[color:var(--text)]">How to read the stored count.</b> {SOURCED.length} rows are tied to a press report or notice we read, and their terms reproduce the exchange&apos;s reference within 1% for {SOURCED.length - 1} of {SOURCED.length}. The other {SCAN_2024.stored} are observations in the exchange&apos;s own list: the reference differed from the previous close on that day, with no source read for what the entitlement was. They carry the grade &quot;exchange reference&quot; and no type, and should not be cited as verified corporate actions.</li>
<li><b className="text-[color:var(--text)]">The price list shows that a re-pricing happened, not what it was.</b> A row from the list alone carries no type. We never infer a bonus or a split from the size of the factor. A source gives the type and the terms.</li>
            <li><b className="text-[color:var(--text)]">The lists have faults of their own.</b> In 2024, {SCAN_2024.mislabelled.length} library files held another day&apos;s list, {SCAN_2024.listsUnreadable} could not be read in full in this review, and {SCAN_2024.gapDays.length} days could not be compared at all. An unchecked read of 2024 gave 986 candidate days. {SCAN_2024.adjustmentDays} remain after these checks.</li>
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
            Example, UBA on 3 April 2019: the previous close was N7.50, the reference N6.85, and the close N6.30. A final dividend of
            N0.65 was paid to the register as at 2 April, so the reference is the previous close less the dividend. The close sits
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

        <Part id="scan" title="One full year read end to end: 2024">
          <p>
            We read every price list in the library for 2024 and compared each share&apos;s reference with its previous close, then set aside
            what the lists themselves could not support.
          </p>
          <Table heads={["Step", "Count"]} min={520}>
            <tr><td className="px-4 py-3 text-xs leading-5">Price lists in the library for the period</td><td className={mono}>{SCAN_2024.listsInRange}</td></tr>
            <tr><td className="px-4 py-3 text-xs leading-5">Lists read</td><td className={mono}>{SCAN_2024.listsRead}</td></tr>
            <tr><td className="px-4 py-3 text-xs leading-5">Lists that could not be read in full in this review ({SCAN_2024.unreadableDays.map(day).join(", ")})</td><td className={mono}>{SCAN_2024.listsUnreadable}</td></tr>
            <tr><td className="px-4 py-3 text-xs leading-5">Shares compared</td><td className={mono}>{SCAN_2024.shares}</td></tr>
            <tr><td className="px-4 py-3 text-xs leading-5">Days on which a reference differed from the previous close, after setting aside {SCAN_2024.gapDays.length} unreliable days</td><td className={mono}>{SCAN_2024.adjustmentDays}</td></tr>
            <tr><td className="px-4 py-3 text-xs leading-5">Held for a source, because the previous close is more than 7 days before the ex-day</td><td className={mono}>{SCAN_2024.heldRows}</td></tr>
            <tr><td className="px-4 py-3 text-xs leading-5">Stored on the exchange list alone, type not named (the remaining {SCAN_2024.alsoSourced} is one of the eight above)</td><td className={mono}>{SCAN_2024.stored}</td></tr>
          </Table>
          <p>
            <b className="text-[color:var(--text)]">Library files that hold another day&apos;s list.</b>{" "}
            {SCAN_2024.mislabelled.map((m) => `${day(m.fileDate)} (holds ${day(m.contentDate)})`).join("; ")}. The list for the labelled day is missing from our copy, so
            the next day&apos;s reference matches no close we hold.
          </p>
          <p>
            <b className="text-[color:var(--text)]">Days we could not compare.</b> When a list is missing, a large part of the board appears
            adjusted at once. A real entitlement day touches a few shares. We set aside any day on which a quarter or more of the shares
            compared differed, and store none of its rows: they are unverified, not events.
          </p>
          <Table heads={["Day set aside", "Shares showing a difference"]} min={520}>
            {SCAN_2024.gapDays.map((g) => (
              <tr key={g.date}><td className={mono}>{day(g.date)}</td><td className={mono}>{g.shares}</td></tr>
            ))}
          </Table>
          <p>
            <b className="text-[color:var(--text)]">Held for a source.</b> {HELD.map((h) => `${h.symbol} (${day(h.effective)}, previous close ${price(h.previousClose)} from ${h.days} days earlier, reference ${price(h.reference)})`).join("; ")}.
            The share is absent from the lists in between, so a real re-pricing and a hole in our copy look the same. Real events on the
            set aside days cannot be seen from this copy until the missing lists are found.
          </p>
        </Part>

        <Part id="grades" title="How each row is graded">
          <ul className="list-disc space-y-2 pl-5">
            <li><b className="text-[color:var(--text)]">Exchange reference.</b> The exchange&apos;s own list shows a reference that differs from the previous close. It proves a re-pricing took effect that day. It cannot name the type, which stays not named.</li>
            <li><b className="text-[color:var(--text)]">Press report.</b> A named press report gives the type and terms. The link is on the row.</li>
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
            <li>The check of {CHECK.events} events covers moves flagged by a close to close test. Entitlements that move a share by less than the daily limit are not in that set. The 2024 read compares every share and every day, and covers only that year so far.</li>
            <li>Price history for the lists begins in mid 2014. Shares that were suspended can leave a long gap between the previous close and the ex-day. Those rows are held for a source.</li>
            <li>The sourced rows rest on press reports and notices we read. Press reports can be wrong or late, and a source may give a record date and a closure period that disagree. We show both when a source does.</li>
            <li>This is not the register, and it is not authoritative. It is a public-source cross-check, and the entitlement records of the depository and the exchange take precedence.</li>
            <li>Live deal records are separate. Bonus issues, splits, reconstructions and dividends bring no new money or change of control, so they are not deals. Only a rights issue is both, and it is linked, not copied.</li>
            <li>Methodology: <a className="text-verified hover:underline" href="/methodology">deal-intelligence.app/methodology</a>.</li>
          </ul>
        </Part>

        <section className="border-t hairline pt-8">
          <p className="text-xs leading-5 text-[color:var(--dim)]">
            Citation: Deal Intelligence (2026). {REPORT_TITLE}, Version 1, prepared {REPORT_DATE}.
            {proposal && " Proposal status: for discussion only; not reviewed or endorsed by CSCS."}
          </p>
        </section>
      </Container>
    </PublicPage>
  );
}
