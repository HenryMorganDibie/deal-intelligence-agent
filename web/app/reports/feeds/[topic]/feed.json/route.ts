import { PUBLICATIONS } from "../../../../../lib/publications";
import { TOPICS, topicBySlug, jsonFeed } from "../../../../../lib/report-feed";
import { SITE } from "../../../../../lib/site";

export const dynamic = "force-static";
export const dynamicParams = false;

export function generateStaticParams() {
  return TOPICS.map((t) => ({ topic: t.slug }));
}

export async function GET(_req: Request, ctx: { params: Promise<{ topic: string }> }): Promise<Response> {
  const topic = topicBySlug((await ctx.params).topic);
  if (!topic) return new Response("Not found", { status: 404 });
  const body = jsonFeed(PUBLICATIONS, { base: SITE.url ?? "https://deal-intelligence.app", siteTitle: SITE.title, topic });
  return new Response(body, {
    headers: { "Content-Type": "application/feed+json; charset=utf-8", "Cache-Control": "public, max-age=3600, stale-while-revalidate=86400" },
  });
}
