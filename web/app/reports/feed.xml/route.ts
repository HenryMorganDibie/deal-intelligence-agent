import { PUBLICATIONS } from "../../../lib/publications";
import { SITE } from "../../../lib/site";

export const dynamic = "force-static";

function escapeXml(value: string): string {
  return value.replace(/[<>&'"]/g, (char) => ({
    "<": "&lt;",
    ">": "&gt;",
    "&": "&amp;",
    "'": "&apos;",
    '"': "&quot;",
  })[char] ?? char);
}

export function GET(): Response {
  const base = (SITE.url ?? "https://deal-intelligence.app").replace(/\/$/, "");
  const latest = PUBLICATIONS[0]?.publishedAt;
  const items = PUBLICATIONS.map((publication) => {
    const url = `${base}${publication.href}`;
    const pubDate = new Date(`${publication.publishedAt}T00:00:00Z`).toUTCString();
    return `    <item>
      <title>${escapeXml(publication.title)}</title>
      <link>${escapeXml(url)}</link>
      <guid isPermaLink="true">${escapeXml(url)}</guid>
      <description>${escapeXml(publication.description)}</description>
      <pubDate>${pubDate}</pubDate>
    </item>`;
  }).join("\n");
  const xml = `<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0">
  <channel>
    <title>${escapeXml(`${SITE.title} — Research reports`)}</title>
    <link>${escapeXml(`${base}/reports`)}</link>
    <description>Published Deal Intelligence research reports with source-level evidence.</description>
    <language>en</language>
    ${latest ? `<lastBuildDate>${new Date(`${latest}T00:00:00Z`).toUTCString()}</lastBuildDate>` : ""}
${items}
  </channel>
</rss>`;
  return new Response(xml, {
    headers: {
      "Content-Type": "application/rss+xml; charset=utf-8",
      "Cache-Control": "public, max-age=3600, stale-while-revalidate=86400",
    },
  });
}
