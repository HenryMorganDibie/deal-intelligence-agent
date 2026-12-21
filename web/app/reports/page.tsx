import type { Metadata } from "next";
import { PublicPage } from "../../components/PublicPage";
import { Container } from "../../components/primitives";
import { PUBLICATIONS } from "../../lib/publications";

export const metadata: Metadata = {
  title: "Research reports | Deal Intelligence",
  description: "Published Deal Intelligence research, with permanent report pages, versioned downloads, methods and source-level evidence.",
  robots: { index: true, follow: true },
  alternates: { types: { "application/rss+xml": "/reports/feed.xml" } },
};

export default function ReportsPage() {
  return (
    <PublicPage>
      <Container className="max-w-5xl pb-24 pt-16 sm:pt-24">
        <p className="eyebrow">Deal Intelligence research</p>
        <h1 className="h2 mt-4">Reports and evidence</h1>
        <p className="lede mt-4 max-w-3xl">
          Published research with permanent reading links, dated versions, downloadable registers, methods and source links.
          New editions are added here when published; no fixed publication cadence is promised.
        </p>
        <p className="mt-4 text-sm">
          <a className="text-verified hover:underline" href="/reports/feed.xml">Subscribe to new reports via RSS</a>
        </p>
        <div className="mt-10 grid gap-4">
          {PUBLICATIONS.map((report) => (
            <article key={report.href} className="panel p-5 sm:p-6">
              <div className="flex flex-wrap items-baseline justify-between gap-2">
                <p className="eyebrow">{new Date(`${report.publishedAt}T00:00:00Z`).toLocaleDateString("en-GB", { day: "numeric", month: "long", year: "numeric", timeZone: "UTC" })} · {report.version}</p>
                <p className="text-xs text-[color:var(--dim)]">{report.coverage}</p>
              </div>
              <h2 className="h3 mt-3 text-xl">
                <a className="hover:underline" href={report.href}>{report.title}</a>
              </h2>
              <p className="mt-2 text-sm leading-relaxed text-[color:var(--muted)]">{report.description}</p>
              <div className="mt-4 flex flex-wrap gap-4 text-sm">
                <a className="text-verified hover:underline" href={report.href}>Read report</a>
                {report.pdf && <a className="text-verified hover:underline" href={report.pdf} download>Download PDF</a>}
                <a className="text-verified hover:underline" href={report.csv} download>Download evidence register (CSV)</a>
                {report.previousVersions.map((previous) => (
                  <span key={previous.label} className="text-xs text-[color:var(--muted)]">
                    {previous.label}: <a className="text-verified hover:underline" href={previous.pdf} download>PDF</a>
                    {" · "}
                    <a className="text-verified hover:underline" href={previous.csv} download>CSV</a>
                  </span>
                ))}
              </div>
            </article>
          ))}
        </div>
        <p className="mt-6 text-xs leading-relaxed text-[color:var(--dim)]">
          Each report describes its own snapshot date, inclusion rules and limitations. Reported amounts are not necessarily
          committed or disbursed capital; open each report for source-level evidence and methodology.
        </p>
      </Container>
    </PublicPage>
  );
}
