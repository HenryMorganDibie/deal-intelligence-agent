import { PUBLICATIONS } from "../../../lib/publications";
import { rssFeed } from "../../../lib/report-feed";
import { SITE } from "../../../lib/site";

export const dynamic = "force-static";

export function GET(): Response {
  const xml = rssFeed(PUBLICATIONS, { base: SITE.url ?? "https://deal-intelligence.app", siteTitle: SITE.title });
  return new Response(xml, {
    headers: { "Content-Type": "application/rss+xml; charset=utf-8", "Cache-Control": "public, max-age=3600, stale-while-revalidate=86400" },
  });
}
