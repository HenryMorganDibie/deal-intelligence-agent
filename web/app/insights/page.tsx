import type { Metadata } from "next";
import { PublicPage } from "../../components/PublicPage";
import { SubscribePanel } from "../../components/reports/SubscribePanel";
import { Container } from "../../components/primitives";
import { PUBLICATIONS } from "../../lib/publications";

export const metadata: Metadata = {
  title: "Insights | Deal Intelligence",
  description:
    "Four Deal Intelligence reports built from public sources. Each states its method, its sources and its limits, and offers its data to download.",
  robots: { index: true, follow: true },
  alternates: { types: { "application/rss+xml": "/reports/feed.xml", "application/feed+json": "/reports/feed.json" } },
};

// The strongest reports, in reading order. The title, summary, date and links come from the publication list,
// so this page cannot drift from the reports themselves. The full list stays at /reports.
const FEATURED = [
  "/reports/africa-fund-managers-2027",
  "/reports/nigeria-capital-evidence-2026",
  "/reports/ngx-corporate-actions-2026",
  "/reports/african-energy-capital-flows-2026",
];

const WHY: Record<string, string> = {
  "/reports/africa-fund-managers-2027": "A 2027 outlook for African fund managers, with fundraising sequences by manager type.",
  "/reports/nigeria-capital-evidence-2026": "Checked financing deals into Nigerian companies, separating what was announced from what the evidence supports.",
  "/reports/ngx-corporate-actions-2026": "Read from the Nigerian Exchange's own daily price lists: the days it lowered a share's reference price.",
  "/reports/african-energy-capital-flows-2026": "Checked energy and infrastructure financing deals, separating transition-related financing from adjacent deals.",
};

const date = (iso: string) =>
  new Date(`${iso}T00:00:00Z`).toLocaleDateString("en-GB", { day: "numeric", month: "long", year: "numeric", timeZone: "UTC" });

export default function InsightsPage() {
  const reports = FEATURED.map((href) => PUBLICATIONS.find((p) => p.href === href)).filter(
    (p): p is (typeof PUBLICATIONS)[number] => Boolean(p),
  );
  return (
    <PublicPage>
      <Container className="max-w-5xl pb-24 pt-16 sm:pt-24">
        <p className="eyebrow">Insights</p>
        <h1 className="h2 mt-4">Research built from public evidence</h1>
        <p className="lede mt-4 max-w-3xl">
          Four reports built from public sources. Each states its method, its sources and its limits, and offers its
          data to download.
        </p>
        <div className="mt-10 grid gap-4">
          {reports.map((report) => (
            <article key={report.href} className="panel p-5 sm:p-6">
              <div className="flex flex-wrap items-baseline justify-between gap-2">
                <p className="eyebrow">{date(report.publishedAt)} · {report.version}</p>
                <p className="text-xs text-[color:var(--dim)]">{report.coverage}</p>
              </div>
              <h2 className="h3 mt-3 text-xl">
                <a className="hover:underline" href={report.href}>{report.title}</a>
              </h2>
              <p className="mt-2 text-sm font-medium">{WHY[report.href]}</p>
              <p className="mt-2 text-sm leading-relaxed text-[color:var(--muted)]">{report.description}</p>
              <div className="mt-4 flex flex-wrap gap-4 text-sm">
                <a className="text-verified hover:underline" href={report.href}>Read report</a>
                {report.pdf && <a className="text-verified hover:underline" href={report.pdf} download>Download PDF</a>}
                <a className="text-verified hover:underline" href={report.csv} download>Download evidence register (CSV)</a>
              </div>
            </article>
          ))}
        </div>
        <p className="mt-8 text-sm">
          <a className="text-verified hover:underline" href="/reports">See all research reports</a>
        </p>
        <SubscribePanel className="mt-6" />
        <p className="mt-4 text-xs leading-relaxed text-[color:var(--dim)]">
          Each report describes its own snapshot date, inclusion rules and limitations.
        </p>
      </Container>
    </PublicPage>
  );
}
