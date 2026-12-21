"use client";

import { REPORTS, REPORT_RECIPE } from "../../lib/reports-catalog";

const link = "text-verified underline-offset-4 hover:underline";

/** Every research report published on the site, with the pages, downloads and source files to reuse. */
export function ReportsPanel() {
  return (
    <div className="space-y-8">
      <ul className="space-y-5">
        {REPORTS.map((r) => (
          <li key={r.id} className="rounded-xl border hairline p-5">
            <p className="text-xs uppercase tracking-[0.12em] text-[color:var(--dim)]">
              {r.topic}, {r.version}, {r.published}{r.status ? ` · ${r.status}` : ""}
            </p>
            <h3 className="mt-1 text-base font-medium">{r.title}</h3>
            <p className="mt-2 text-sm text-[color:var(--muted)]">{r.headline}</p>
            <dl className="mt-4 grid gap-3 text-sm sm:grid-cols-2">
              {r.proposal && (
                <div>
                  <dt className="text-[color:var(--dim)]">Proposal version: {r.proposal.label}</dt>
                  <dd className="mt-1 flex flex-wrap gap-x-4 gap-y-1">
                    <a className={link} href={r.proposal.path} target="_blank" rel="noreferrer">Open page</a>
                    {r.proposal.pdf && <a className={link} href={r.proposal.pdf} target="_blank" rel="noreferrer">PDF</a>}
                  </dd>
                </div>
              )}
              <div>
                <dt className="text-[color:var(--dim)]">{r.proposal ? "Standard report, no names" : "Standard report"}</dt>
                <dd className="mt-1 flex flex-wrap gap-x-4 gap-y-1">
                  <a className={link} href={r.standard.path} target="_blank" rel="noreferrer">Open page</a>
                  {r.standard.pdf && <a className={link} href={r.standard.pdf} target="_blank" rel="noreferrer">PDF</a>}
                  <a className={link} href={r.csv} target="_blank" rel="noreferrer">CSV register</a>
                </dd>
              </div>
            </dl>
            <ul className="mt-4 list-disc space-y-1 pl-5 text-sm text-[color:var(--muted)]">
              {r.notes.map((n) => <li key={n}>{n}</li>)}
            </ul>
            <details className="mt-4 text-sm">
              <summary className="cursor-pointer text-[color:var(--muted)]">Source files to reuse</summary>
              <ul className="mt-2 space-y-1 font-mono text-xs text-[color:var(--muted)]">
                {r.files.map((f) => <li key={f}>{f}</li>)}
              </ul>
            </details>
          </li>
        ))}
      </ul>
      <div className="rounded-xl border hairline p-5">
        <h3 className="text-sm font-medium">How a new report is made</h3>
        <ol className="mt-3 list-decimal space-y-1 pl-5 text-sm text-[color:var(--muted)]">
          {REPORT_RECIPE.map((s) => <li key={s}>{s}</li>)}
        </ol>
      </div>
    </div>
  );
}
