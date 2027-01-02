// Feeds for the research reports: RSS 2.0 and JSON Feed 1.1, for all reports or for one topic.
// Pure functions over a list of reports, so the same code serves every feed and the tests need no site imports.

export type FeedReport = {
  title: string;
  description: string;
  publishedAt: string; // YYYY-MM-DD
  version: string;
  href: string;
  pdf?: string;
};

export type Topic = { slug: string; label: string; description: string };

// Each topic is a plain reading list. A report can sit in more than one.
export const TOPICS: Topic[] = [
  { slug: "nigeria", label: "Nigeria", description: "Reports centred on Nigeria: financing, education, the 2027 manifestos, shares and child nutrition." },
  { slug: "financing", label: "Financing and capital", description: "Disclosed financing, fund managers and capital flows, with the evidence behind each figure." },
  { slug: "markets", label: "Markets", description: "Reports built from exchange data." },
  { slug: "health", label: "Health and nutrition", description: "Public and private financing for health and nutrition programmes." },
  { slug: "policy", label: "Policy and elections", description: "What political promises cost and how they are funded." },
];

export const REPORT_TOPICS: Record<string, string[]> = {
  "/reports/africa-health-finance-context-2026": ["nigeria", "health"],
  "/reports/africa-fund-managers-2027": ["financing"],
  "/reports/financial-inclusion-capital-trace-2026": ["nigeria", "financing"],
  "/reports/nigeria-capital-evidence-2026": ["nigeria", "financing"],
  "/reports/african-energy-capital-flows-2026": ["financing"],
  "/reports/nigeria-education-deals-2026": ["nigeria", "financing"],
  "/reports/african-creative-economy-register-2026": ["financing"],
  "/reports/african-deal-data-quality-2026": ["financing"],
  "/reports/ngx-corporate-actions-2026": ["nigeria", "markets"],
  "/reports/nigeria-2027-economic-promises": ["nigeria", "policy"],
  "/reports/nigeria-child-nutrition-fund-2026": ["nigeria", "health"],
};

export const topicBySlug = (slug: string): Topic | undefined => TOPICS.find((t) => t.slug === slug);

/** Newest first; reports published on the same day keep their listed order. */
export function newestFirst<T extends { publishedAt: string }>(reports: readonly T[]): T[] {
  return reports
    .map((r, i) => ({ r, i }))
    .sort((a, b) => (a.r.publishedAt < b.r.publishedAt ? 1 : a.r.publishedAt > b.r.publishedAt ? -1 : a.i - b.i))
    .map((x) => x.r);
}

export function forTopic<T extends { href: string }>(reports: readonly T[], slug?: string): T[] {
  if (!slug) return [...reports];
  return reports.filter((r) => (REPORT_TOPICS[r.href] ?? []).includes(slug));
}

export function escapeXml(value: string): string {
  return value.replace(/[<>&'"]/g, (c) => ({ "<": "&lt;", ">": "&gt;", "&": "&amp;", "'": "&apos;", '"': "&quot;" })[c] ?? c);
}

const at = (date: string) => new Date(`${date}T00:00:00Z`);
const join = (base: string, path: string) => `${base.replace(/\/$/, "")}${path}`;

export type FeedOptions = { base: string; siteTitle: string; topic?: Topic };

const feedTitle = (o: FeedOptions) => `${o.siteTitle}: ${o.topic ? `${o.topic.label} research reports` : "Research reports"}`;
const feedDescription = (o: FeedOptions) =>
  o.topic ? `Deal Intelligence research reports on ${o.topic.label.toLowerCase()}, with source-level evidence.` : "Published Deal Intelligence research reports with source-level evidence.";
const feedPath = (o: FeedOptions, kind: "rss" | "json") =>
  o.topic ? `/reports/feeds/${o.topic.slug}/${kind === "rss" ? "rss.xml" : "feed.json"}` : kind === "rss" ? "/reports/feed.xml" : "/reports/feed.json";

export function rssFeed(reports: readonly FeedReport[], o: FeedOptions): string {
  const list = newestFirst(forTopic(reports, o.topic?.slug));
  const latest = list[0]?.publishedAt;
  const items = list
    .map((r) => {
      const url = join(o.base, r.href);
      return `    <item>
      <title>${escapeXml(r.title)}</title>
      <link>${escapeXml(url)}</link>
      <guid isPermaLink="true">${escapeXml(url)}</guid>
      <description>${escapeXml(r.description)}</description>
      <pubDate>${at(r.publishedAt).toUTCString()}</pubDate>
    </item>`;
    })
    .join("\n");
  return `<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0" xmlns:atom="http://www.w3.org/2005/Atom">
  <channel>
    <title>${escapeXml(feedTitle(o))}</title>
    <link>${escapeXml(join(o.base, "/reports"))}</link>
    <atom:link href="${escapeXml(join(o.base, feedPath(o, "rss")))}" rel="self" type="application/rss+xml"/>
    <description>${escapeXml(feedDescription(o))}</description>
    <language>en</language>
    ${latest ? `<lastBuildDate>${at(latest).toUTCString()}</lastBuildDate>` : ""}
${items}
  </channel>
</rss>`;
}

/** JSON Feed 1.1 (https://www.jsonfeed.org/version/1.1/). */
export function jsonFeed(reports: readonly FeedReport[], o: FeedOptions): string {
  const list = newestFirst(forTopic(reports, o.topic?.slug));
  const feed = {
    version: "https://jsonfeed.org/version/1.1",
    title: feedTitle(o),
    home_page_url: join(o.base, "/reports"),
    feed_url: join(o.base, feedPath(o, "json")),
    description: feedDescription(o),
    language: "en",
    items: list.map((r) => ({
      id: join(o.base, r.href),
      url: join(o.base, r.href),
      title: r.title,
      summary: r.description,
      date_published: `${r.publishedAt}T00:00:00Z`,
      _version: r.version,
      ...(r.pdf ? { attachments: [{ url: join(o.base, r.pdf), mime_type: "application/pdf" }] } : {}),
      tags: REPORT_TOPICS[r.href] ?? [],
    })),
  };
  return JSON.stringify(feed, null, 2);
}

/** Every feed a reader can subscribe to, for the subscribe panel. */
export function feedLinks(): { label: string; rss: string; json: string }[] {
  return [
    { label: "All reports", rss: "/reports/feed.xml", json: "/reports/feed.json" },
    ...TOPICS.map((t) => ({ label: t.label, rss: `/reports/feeds/${t.slug}/rss.xml`, json: `/reports/feeds/${t.slug}/feed.json` })),
  ];
}
