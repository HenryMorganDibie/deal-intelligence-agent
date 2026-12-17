import type { MetadataRoute } from "next";
import { SITE } from "../lib/site";

export default function robots(): MetadataRoute.Robots {
  const base = (SITE.url ?? "https://deal-intelligence.app").replace(/\/$/, "");

  // Disallow crawlers whose published purpose includes model training or dataset collection.
  // Search and user-requested retrieval agents are handled separately below.
  const trainingCrawlers = [
    "GPTBot",
    "ClaudeBot",
    "Google-Extended",
    "Applebot-Extended",
    "Meta-ExternalAgent",
    "CCBot",
    "cohere-ai",
    "Bytespider",
  ];

  // Costly SEO/data scrapers are not needed to discover public research.
  const bulkScrapers = [
    "AhrefsBot", "SemrushBot", "MJ12bot", "DotBot", "BLEXBot", "PetalBot",
    "DataForSeoBot", "serpstatbot", "Barkrowler", "MegaIndex", "SeekportBot",
  ];

  // Permit AI search/indexing and user-initiated retrieval for public shared research,
  // without granting access to private app areas or model-training crawlers. Published reports and the deal
  // records they cite are included, so a person can ask an assistant to read a report and follow its evidence.
  const researchReaders = [
    "OAI-SearchBot",
    "ChatGPT-User",
    "Claude-SearchBot",
    "Claude-User",
    "PerplexityBot",
    "Perplexity-User",
    "GoogleOther",
  ];

  // Search engines index the public pages the sitemap lists (/deals, /markets, ...), so they follow the same rules
  // as every other visitor. A crawler that has its own group ignores the "*" group, so they are named in it.
  const searchEngines = ["Googlebot", "bingbot", "Applebot"];

  return {
    rules: [
      { userAgent: trainingCrawlers, disallow: "/" },
      { userAgent: bulkScrapers, disallow: "/" },
      {
        userAgent: researchReaders,
        allow: ["/shared/research/", "/api/shared-research/", "/reports/", "/deals/"],
        disallow: "/",
      },
      {
        userAgent: ["*", ...searchEngines],
        allow: ["/", "/shared/research/", "/api/shared-research/"],
        disallow: [
          "/admin", "/account", "/api", "/api-keys", "/companies", "/countries", "/investors",
          "/research", "/watchlists", "/elections", "/evaluation", "/briefs", "/market-briefs",
          "/markets/screener", "/markets/investments", "/markets/valuation", "/markets/portfolio",
        ],
      },
    ],
    sitemap: `${base}/sitemap.xml`,
  };
}
