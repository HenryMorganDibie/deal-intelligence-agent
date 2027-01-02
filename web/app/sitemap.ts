import type { MetadataRoute } from "next";
import { apiHeaders, apiUrl } from "../lib/api-base";
import { PUBLICATIONS } from "../lib/publications";
import { SITE } from "../lib/site";

// The public pages plus the public page of each recent deal, rebuilt at most daily.
export const dynamic = "force-dynamic";

const PAGES = ["", "/deals", "/markets", "/platform", "/pricing", "/how-it-works", "/attribution", "/coverage", "/insights", "/example", "/limits", "/methodology", "/reports", "/grants",
  "/contact", "/developers", "/terms", "/privacy", "/copyright"];
export default async function sitemap(): Promise<MetadataRoute.Sitemap> {
  const base = (SITE.url ?? "https://deal-intelligence.app").replace(/\/$/, "");
  const out: MetadataRoute.Sitemap = PAGES.map((p) => ({ url: `${base}${p}`, changeFrequency: "weekly", priority: p ? 0.6 : 1 }));
  out.push(...PUBLICATIONS.map((publication) => ({
    url: `${base}${publication.href}`,
    lastModified: publication.publishedAt,
    changeFrequency: "yearly" as const,
    priority: 0.7,
  })));
  try {
    for (let offset = 0; offset < 1000; offset += 100) {
      const r = await fetch(apiUrl(`/api/deals?limit=100&offset=${offset}`), { headers: apiHeaders(), next: { revalidate: 86400 } });
      if (!r.ok) break;
      const page = (await r.json()) as { deals: { id: string; announced: string | null }[] };
      for (const d of page.deals) {
        out.push({ url: `${base}/deals/${d.id}`, lastModified: d.announced ?? undefined, changeFrequency: "monthly", priority: 0.5 });
      }
      if (page.deals.length < 100) break;
    }
  } catch {
    // The static pages are still listed when the API is unreachable.
  }
  return out;
}
