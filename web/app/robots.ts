import type { MetadataRoute } from "next";
import { SITE } from "../lib/site";

export default function robots(): MetadataRoute.Robots {
  const base = (SITE.url ?? "https://deal-intelligence.app").replace(/\/$/, "");
  // SEO-tool and bulk scrapers add nothing for a research product and walk every deal page, each costing function time.
  const scrapers = ["AhrefsBot", "SemrushBot", "MJ12bot", "DotBot", "BLEXBot", "PetalBot", "Bytespider", "DataForSeoBot",
    "serpstatbot", "Barkrowler", "MegaIndex", "SeekportBot"];
  return { rules: [{ userAgent: scrapers, disallow: "/" }, { userAgent: "*", allow: "/", disallow: ["/admin", "/account", "/api", "/api-keys", "/companies", "/countries", "/investors", "/research", "/watchlists", "/elections", "/evaluation", "/briefs", "/market-briefs", "/markets/screener", "/markets/investments", "/markets/valuation", "/markets/portfolio"] }], sitemap: `${base}/sitemap.xml` };
}
