import type { MetadataRoute } from "next";
import { SITE } from "../lib/site";

export default function robots(): MetadataRoute.Robots {
  const base = (SITE.url ?? "https://deal-intelligence.app").replace(/\/$/, "");
  // Keep expensive SEO and bulk scrapers off the transaction database.
  const scrapers = ["AhrefsBot", "SemrushBot", "MJ12bot", "DotBot", "BLEXBot", "PetalBot", "Bytespider", "DataForSeoBot",
    "serpstatbot", "Barkrowler", "MegaIndex", "SeekportBot"];
  // Public shared research is intentionally crawlable. The API path is a read-only,
  // public-safe representation of a brief; it redacts contact details and audit fields.
  const researchReaders = ["GPTBot", "ChatGPT-User", "ClaudeBot", "Claude-User", "PerplexityBot",
    "GoogleOther", "Applebot-Extended"];
  return {
    rules: [
      { userAgent: scrapers, disallow: "/" },
      {
        userAgent: researchReaders,
        allow: ["/shared/research/", "/api/shared-research/"],
        disallow: "/",
      },
      {
        userAgent: "*",
        allow: ["/", "/shared/research/", "/api/shared-research/"],
        disallow: ["/admin", "/account", "/api", "/api-keys", "/companies", "/countries", "/investors",
          "/research", "/watchlists", "/elections", "/evaluation", "/briefs", "/market-briefs",
          "/markets/screener", "/markets/investments", "/markets/valuation", "/markets/portfolio"],
      },
    ],
    sitemap: `${base}/sitemap.xml`,
  };
}
