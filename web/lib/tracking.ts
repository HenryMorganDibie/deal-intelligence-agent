import { API_CONFIGURED, apiUrl } from "./api-base";

export type ProductAction =
  | "deals_loaded"
  | "investors_loaded"
  | "events_loaded"
  | "risk_data_loaded"
  | "company_data_loaded"
  | "watchlists_used"
  | "brief_opened"
  | "performance_data_loaded"
  | "deal_search_submitted"
  | "deal_opened"
  | "research_submitted"
  | "market_brief_opened"
  | "deal_impression";

export function browserVisitorId(): string | null {
  if (typeof window === "undefined") return null;
  try {
    let id = localStorage.getItem("di_v");
    if (!id) {
      id = (crypto.randomUUID?.() ?? `${Date.now()}${Math.random()}`)
        .replace(/[^a-z0-9]/gi, "")
        .toLowerCase()
        .slice(0, 32);
      localStorage.setItem("di_v", id);
    }
    return id;
  } catch {
    return null;
  }
}

// Crawlers, link previews and automated browsers run the page script too; they are not visitors.
const BOT_AGENT = /bot|crawl|spider|slurp|preview|headless|lighthouse|pagespeed|facebookexternalhit|embedly|whatsapp|curl|python|axios|playwright|puppeteer/i;

function isAutomated(): boolean {
  try {
    return Boolean(navigator.webdriver) || BOT_AGENT.test(navigator.userAgent || "");
  } catch {
    return false;
  }
}

function visitorId(): string | null {
  try {
    if (typeof window === "undefined" || localStorage.getItem("di_owner") || isAutomated()) return null;
    return browserVisitorId();
  } catch {
    return null;
  }
}

function send(payload: Record<string, string>) {
  if (!API_CONFIGURED) return;
  const body = new Blob([JSON.stringify(payload)], { type: "text/plain" });
  if (navigator.sendBeacon?.(apiUrl("/api/track"), body)) return;
  void fetch(apiUrl("/api/track"), { method: "POST", body, keepalive: true })
    .catch((error: unknown) => console.warn("Could not send anonymous usage tracking.", error));
}

/** Where this session landed from, sent once per browser session: the referring site's host (never the
 * full URL) and any utm_source, utm_medium and utm_campaign tags on the landing address. */
function landingSource(): Record<string, string> {
  try {
    if (sessionStorage.getItem("di_src")) return {};
    sessionStorage.setItem("di_src", "1");
    const source: Record<string, string> = {};
    if (document.referrer) {
      const host = new URL(document.referrer).hostname.toLowerCase();
      if (host && host !== window.location.hostname) source.r = host;
    }
    const params = new URLSearchParams(window.location.search);
    for (const [param, key] of [["utm_source", "us"], ["utm_medium", "um"], ["utm_campaign", "uc"]]) {
      const value = params.get(param);
      if (value) source[key] = value.slice(0, 60);
    }
    // A partner link (?ref=boardlot) is counted as a visit from that partner unless a campaign tag says otherwise.
    const ref = partnerTag();
    if (ref && !source.us) { source.us = ref; source.um = source.um || "partner"; }
    return source;
  } catch {
    return {};
  }
}

const PARTNER_TAG = /^[a-z0-9][a-z0-9_-]{0,39}$/;

/** The partner tag on the landing address (?ref=boardlot), lowercased, or null. */
function partnerTag(): string | null {
  try {
    const ref = (new URLSearchParams(window.location.search).get("ref") || "").trim().toLowerCase();
    return PARTNER_TAG.test(ref) ? ref : null;
  } catch {
    return null;
  }
}

/** First touch wins: the first partner whose link brought this browser is kept, so the account that signs up
 * later can be credited to them. Held in this browser only until it is sent once to the signed-in account. */
function rememberPartner() {
  try {
    const ref = partnerTag();
    if (ref && !localStorage.getItem("di_ref")) localStorage.setItem("di_ref", ref);
  } catch { /* storage blocked: the visit is still counted, the account link is not */ }
}

/** Once a person is signed in, tell the API which partner brought this browser. Sent once, then forgotten. */
export function linkPartnerToAccount() {
  try {
    const ref = localStorage.getItem("di_ref");
    if (!ref || localStorage.getItem("di_ref_sent") === ref || !API_CONFIGURED) return;
    void fetch(apiUrl("/api/account/referral"), {
      method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ partner: ref }),
    }).then((r) => { if (r.ok) localStorage.setItem("di_ref_sent", ref); }).catch(() => undefined);
  } catch { /* nothing to link */ }
}

export function trackPageView(path: string) {
  const id = visitorId();
  rememberPartner();
  if (id) send({ v: id, p: path, ...landingSource() });
}

export function trackProductAction(
  action: ProductAction,
  targetId?: string,
  context?: Record<string, string | number | boolean | null | undefined>,
) {
  const id = visitorId();
  if (!id) return;
  const payload: Record<string, string> = { v: id, a: action };
  if (targetId) payload.t = targetId.slice(0, 160);
  if (action === "deal_search_submitted" || action === "deal_opened" || action === "research_submitted" || action === "market_brief_opened" || action === "deal_impression") {
    payload.e = typeof crypto !== "undefined" && crypto.randomUUID
      ? crypto.randomUUID()
      : "xxxxxxxx-xxxx-4xxx-yxxx-xxxxxxxxxxxx".replace(/[xy]/g, (ch) => {
          const n = Math.random() * 16 | 0;
          return (ch === "x" ? n : (n & 3 | 8)).toString(16);
        });
  }
  if (context) {
    const safeContext = Object.fromEntries(
      Object.entries(context)
        .filter(([key, value]) => /^[a-z_]{1,32}$/.test(key) && value !== undefined && value !== null)
        .map(([key, value]) => [key, typeof value === "string" ? value.slice(0, 80) : value]),
    );
    payload.c = JSON.stringify(safeContext).slice(0, 900);
  }
  send(payload);
}


// The app is served at the site's own addresses (/deals, /markets...), where some pages also have a public
// version. The app's layout marks itself while it is shown, so its page views are recorded as /app/... as before
// and the admin page can tell app use from public visits.
let inApp = false;
export function setInApp(value: boolean) {
  inApp = value;
}
export function recordedPath(path: string): string {
  return inApp ? (path === "/briefs" ? "/app" : `/app${path}`) : path;    // the app home was /app
}
