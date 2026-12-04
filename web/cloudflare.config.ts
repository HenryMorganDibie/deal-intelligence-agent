import { bindings, defineConfig, defineWorker } from "cf/config";
import { createWorkersCacheConfig } from "@vinext/cloudflare/cache/config";

const cache = await createWorkersCacheConfig();

export default defineConfig({
  worker: defineWorker({
    ...cache,
    name: "deal-intelligence-frontend",
    observability: { enabled: true },
    entrypoint: "vinext/server/fetch-handler",
    compatibilityDate: "2026-12-04",
    assets: {
      htmlHandling: "none",
      notFoundHandling: "none",
      runWorkerFirst: ["/*", "!/_next/static/*", "!/*/_next/static/*"],
    },
    exports: { ...cache.exports },
    env: {
      ...cache.env,
      ASSETS: bindings.assets(),
      VINEXT_KV_CACHE: bindings.kv(),
      AUTH_STATE_SECRET: bindings.secret(),
      DEAL_INTEL_WEB_SECRET: bindings.secret(),
      SUPABASE_URL: bindings.text("https://ygvpormskihofvgntldo.supabase.co"),
      SUPABASE_PUBLISHABLE_KEY: bindings.text("sb_publishable_oEqYxYLm60MdGk5JA-QfgQ_6z7uSozn"),
      NEXT_PUBLIC_API_URL: bindings.text(process.env.NEXT_PUBLIC_API_URL || "https://api.deal-intelligence.app"),
      NEXT_PUBLIC_SITE_URL: bindings.text("https://deal-intelligence.app"),
      SUPABASE_SITE_SETTINGS_EDGE_ENABLED: bindings.text("0"),
      SUPABASE_TRACKING_EDGE_ENABLED: bindings.text("0"),
      SUPABASE_FEEDBACK_EDGE_ENABLED: bindings.text("0"),
      SUPABASE_PLAN_EVENT_EDGE_ENABLED: bindings.text("0"),
    SUPABASE_MARKET_BRIEFS_EDGE_ENABLED: bindings.text("0"),
    SUPABASE_BRIEFS_EDGE_ENABLED: bindings.text("0"),
    SUPABASE_DEALS_EDGE_ENABLED: bindings.text("0"),
    },
  }),
});
