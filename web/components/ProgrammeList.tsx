import { EQUITY_LABELS, KIND_LABELS, programmeSlug, type Programme } from "../lib/programmes";

function pageCheckLine(check: Programme["review"]["page_check"]): string {
  if (!check || !check.last_read) return "The official page has not been read automatically yet.";
  if (check.status === "ok") {
    return check.changed_on
      ? `Official page read ${check.last_read}; its text changed on ${check.changed_on}.`
      : `Official page read ${check.last_read}; its text matches what was recorded.`;
  }
  if (check.status === "blocked") return `Official page read ${check.last_read}, but it could not be read in full in this review.`;
  if (check.status === "gone") return `Official page read ${check.last_read}; it no longer exists at this address.`;
  if (check.status === "moved") return `Official page read ${check.last_read}; it now redirects to a different site.`;
  return `Official page read ${check.last_read}, but it could not be reached.`;
}

function provenance(p: Programme): { badge: string | null; line: string } {
  if (p.origin === "auto") {
    return { badge: "Read automatically",
      line: `Read from the official page on ${p.checked_on}. The wording is copied from the page and was not reviewed by a person.` };
  }
  if (p.origin === "auto_refreshed") {
    return { badge: "Updated automatically",
      line: `Wording re-read from the official page on ${p.refreshed_on ?? p.checked_on} after the page changed. It was not reviewed by a person.` };
  }
  return { badge: null, line: `Reviewed ${p.checked_on} (${p.review.reviewed_days_ago} days ago).` };
}

/** The directory of programmes. Plain markup with no hooks, so the public page renders it on the server and the
 * signed-in page renders it on the client. */
export function ProgrammeList({ programmes }: { programmes: Programme[] }) {
  return (
    <ul className="grid gap-4">
      {programmes.map((p) => {
        const source = provenance(p);
        return (
          <li key={p.name} id={programmeSlug(p.name)} className="panel scroll-mt-24 p-4">
            <div className="flex flex-wrap items-baseline justify-between gap-2">
              <h2 className="text-base font-medium">
                {p.name}
                {source.badge && (
                  <span className="ml-2 rounded-full border border-[color:var(--border)] px-2 py-0.5 align-middle text-[0.65rem] font-normal text-[color:var(--muted)]">
                    {source.badge}
                  </span>
                )}
                {p.review.state === "reverify" && (
                  <span className="ml-2 rounded-full border border-[color:var(--border)] px-2 py-0.5 align-middle text-[0.65rem] font-normal text-[color:var(--muted)]">
                    Being re-verified
                  </span>
                )}
              </h2>
              <span className="text-xs text-[color:var(--muted)]">{KIND_LABELS[p.kind]} · {p.run_by}</span>
            </div>
            <dl className="mt-3 grid gap-3 text-sm sm:grid-cols-2">
              <div className="sm:col-span-2">
                <dt className="text-xs text-[color:var(--dim)]">Offer, as the programme states it</dt>
                <dd>{p.offer_text}</dd>
              </div>
              <div>
                <dt className="text-xs text-[color:var(--dim)]">Equity</dt>
                <dd>{EQUITY_LABELS[p.equity_taken]}</dd>
              </div>
              <div>
                <dt className="text-xs text-[color:var(--dim)]">Who can apply</dt>
                <dd>{p.who_can_apply}</dd>
              </div>
              <div className="sm:col-span-2">
                <dt className="text-xs text-[color:var(--dim)]">How to apply</dt>
                <dd>
                  <a href={p.url} target="_blank" rel="noreferrer" className="text-verified hover:underline">Official page ↗</a>
                  <span className="block text-xs text-[color:var(--muted)]">{p.note} {source.line}</span>
                </dd>
              </div>
            </dl>
            <p className="mt-3 text-[0.7rem] text-[color:var(--dim)]">{p.evidence_note}</p>
            <p className="mt-1 text-[0.7rem] text-[color:var(--muted)]">
              {pageCheckLine(p.review.page_check)}
              {p.review.reasons.length > 0 && <> Re-verification due: {p.review.reasons.join(" ")}</>}
            </p>
            <p className="mt-1 flex flex-wrap gap-x-3 text-[0.7rem]">
              {p.sources.map((s) => (
                <a key={s.url} href={s.url} target="_blank" rel="noreferrer" className="text-verified hover:underline">{s.label} ↗</a>
              ))}
            </p>
          </li>
        );
      })}
    </ul>
  );
}
