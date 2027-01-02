import { PUBLICATIONS } from "../../../lib/publications";
import { jsonFeed } from "../../../lib/report-feed";
import { SITE } from "../../../lib/site";

export const dynamic = "force-static";

export function GET(): Response {
  const body = jsonFeed(PUBLICATIONS, { base: SITE.url ?? "https://deal-intelligence.app", siteTitle: SITE.title });
  return new Response(body, {
    headers: { "Content-Type": "application/feed+json; charset=utf-8", "Cache-Control": "public, max-age=3600, stale-while-revalidate=86400" },
  });
}
