import { NextResponse, type NextFetchEvent, type NextRequest } from "next/server";
import { createRemoteJWKSet, jwtVerify, type JWTPayload } from "jose";
import { membersOnlyPath } from "./lib/members-only";
import { AUTH_STATE_COOKIE, AUTH_STATE_TTL_SECONDS, readAuthState, signAuthState } from "./lib/auth-state";

// The app lives at the site's own addresses (/deals, /markets, /companies...); its pages are files under app/app/ and
// are served there by a rewrite here. Old /app/... links redirect permanently to the short address.
//   - App-only pages (/companies, /countries, /investors...) need a signed-in account.
//   - Shared pages (/deals, /deals/<id>, /markets, /markets/compare, /coverage) have a public version too:
//     signed-in visitors get the app; everyone else (and search engines) get the public page.
// A signed-in account is checked here:
//   1. the session token's signature is verified against Supabase's published signing key (ES256);
//   2. an expired session is renewed with the refresh token;
//   3. an account with an authenticator app must have completed the second step (aal2);
//   4. an account must have chosen a username.
// Otherwise the visitor goes to the right page with a return path.

const ACCESS = "di_portfolio_access";
const REFRESH = "di_portfolio_refresh";
const SUPABASE_URL = (process.env.SUPABASE_URL || process.env.NEXT_PUBLIC_SUPABASE_URL || "").replace(/\/+$/, "");
const SUPABASE_KEY = process.env.SUPABASE_PUBLISHABLE_KEY || process.env.NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY || "";
const STATE_SECRET = process.env.AUTH_STATE_SECRET || "";
const JWKS = SUPABASE_URL ? createRemoteJWKSet(new URL(`${SUPABASE_URL}/auth/v1/.well-known/jwks.json`)) : null;

type Claims = JWTPayload & { aal?: string; sub: string };

async function verify(token: string | undefined): Promise<Claims | null> {
  if (!token || !JWKS) return null;
  try {
    const { payload } = await jwtVerify(token, JWKS, { issuer: `${SUPABASE_URL}/auth/v1`, audience: "authenticated" });
    return payload.sub ? (payload as Claims) : null;
  } catch {
    return null;
  }
}

function cookieOptions(maxAge: number) {
  return { httpOnly: true, secure: process.env.NODE_ENV === "production", sameSite: "lax" as const, path: "/", maxAge };
}

function redirectTo(request: NextRequest, pathname: string): NextResponse {
  const url = request.nextUrl.clone();
  url.pathname = pathname;
  url.search = `?next=${encodeURIComponent(request.nextUrl.pathname + request.nextUrl.search)}`;
  return NextResponse.redirect(url);
}

async function accountFacts(accessToken: string, sub: string): Promise<{ mfa: boolean; profile: boolean } | null> {
  const headers = { apikey: SUPABASE_KEY, Authorization: `Bearer ${accessToken}` };
  try {
    const [user, profile] = await Promise.all([
      fetch(`${SUPABASE_URL}/auth/v1/user`, { headers, cache: "no-store" }),
      fetch(`${SUPABASE_URL}/rest/v1/profiles?select=username&user_id=eq.${encodeURIComponent(sub)}`, { headers, cache: "no-store" }),
    ]);
    if (!user.ok || !profile.ok) return null;
    const factors = ((await user.json()) as { factors?: { status?: string }[] }).factors || [];
    const rows = (await profile.json()) as unknown[];
    return { mfa: factors.some((f) => f.status === "verified"), profile: Array.isArray(rows) && rows.length > 0 };
  } catch {
    return null;
  }
}

// Browser calls to the data API arrive at this site's /api/data/* and are forwarded to the API's /api/* with the
// web app's secret added here, on the server. The API refuses /api/* requests without it, so its internal routes
// cannot be used as a free substitute for the key-authenticated /v1. Cookies stay on this site: the API never
// sees sign-in tokens. The visitor's address travels in a header the API trusts only alongside the secret, so
// per-visitor limits keep working.
// Prefer the Docker-network address for server-side proxying. This avoids sending internal traffic
// through Cloudflare's public edge, which may challenge server-to-server requests from the app itself.
// through the public Cloudflare hostname, where bot challenges can block the request.
const API_ORIGIN = (process.env.API_INTERNAL_ORIGIN || process.env.NEXT_PUBLIC_API_URL || "").trim().replace(/\/$/, "");
const WEB_SECRET = process.env.DEAL_INTEL_WEB_SECRET || "";

async function proxyToSiteSettingsEdge(request: NextRequest): Promise<NextResponse> {
  if (!SUPABASE_URL || !SUPABASE_KEY) {
    return NextResponse.json({ detail: "Site settings Edge Function is not configured." }, { status: 503 });
  }
  if (request.method !== "GET") {
    return NextResponse.json({ detail: "Method not allowed." }, { status: 405 });
  }

  try {
    const upstream = await fetch(`${SUPABASE_URL}/functions/v1/site-settings`, {
      method: "GET",
      headers: { apikey: SUPABASE_KEY },
      cache: "no-store",
    });
    return new NextResponse(upstream.body, {
      status: upstream.status,
      headers: {
        "content-type": upstream.headers.get("content-type") || "application/json",
        "cache-control": upstream.headers.get("cache-control") || "public, max-age=60",
      },
    });
  } catch {
    return NextResponse.json({ detail: "Settings are unavailable." }, {
      status: 502,
      headers: { "cache-control": "no-store" },
    });
  }
}

async function proxyToTrackingEdge(request: NextRequest): Promise<NextResponse> {
  if (!SUPABASE_URL || !SUPABASE_KEY || !WEB_SECRET) {
    return NextResponse.json({ detail: "Tracking Edge Function is not configured." }, { status: 503 });
  }
  if (request.method !== "POST") {
    return NextResponse.json({ detail: "Method not allowed." }, { status: 405 });
  }

  const headers = new Headers({
    apikey: SUPABASE_KEY,
    "content-type": request.headers.get("content-type") || "text/plain",
    "x-deal-intel-client": WEB_SECRET,
  });
  const ip = (
    request.headers.get("cf-connecting-ip") ||
    request.headers.get("x-real-ip") ||
    (request.headers.get("x-forwarded-for") || "").split(",")[0]
  ).trim();
  if (ip) headers.set("x-deal-intel-client-ip", ip);

  try {
    const upstream = await fetch(`${SUPABASE_URL}/functions/v1/track`, {
      method: "POST",
      headers,
      body: await request.arrayBuffer(),
      cache: "no-store",
    });
    return new NextResponse(upstream.body, {
      status: upstream.status,
      headers: {
        "content-type": upstream.headers.get("content-type") || "application/json",
        "cache-control": "no-store",
        ...(upstream.headers.get("retry-after") ? { "retry-after": upstream.headers.get("retry-after")! } : {}),
      },
    });
  } catch {
    return NextResponse.json({ ok: false }, { status: 502, headers: { "cache-control": "no-store" } });
  }
}

async function proxyToResultFeedbackEdge(request: NextRequest): Promise<NextResponse> {
  if (!SUPABASE_URL || !SUPABASE_KEY || !WEB_SECRET) {
    return NextResponse.json({ detail: "Feedback Edge Function is not configured." }, { status: 503 });
  }
  if (request.method !== "POST") {
    return NextResponse.json({ detail: "Method not allowed." }, { status: 405 });
  }

  const headers = new Headers({
    apikey: SUPABASE_KEY,
    "content-type": request.headers.get("content-type") || "application/json",
    "x-deal-intel-client": WEB_SECRET,
  });
  const ip = (
    request.headers.get("cf-connecting-ip") ||
    request.headers.get("x-real-ip") ||
    (request.headers.get("x-forwarded-for") || "").split(",")[0]
  ).trim();
  if (ip) headers.set("x-deal-intel-client-ip", ip);

  try {
    const upstream = await fetch(`${SUPABASE_URL}/functions/v1/result-feedback`, {
      method: "POST",
      headers,
      body: await request.arrayBuffer(),
      cache: "no-store",
    });
    return new NextResponse(upstream.body, {
      status: upstream.status,
      headers: {
        "content-type": upstream.headers.get("content-type") || "application/json",
        "cache-control": "no-store",
        ...(upstream.headers.get("retry-after") ? { "retry-after": upstream.headers.get("retry-after")! } : {}),
      },
    });
  } catch {
    return NextResponse.json({ detail: "Feedback could not be saved." }, {
      status: 502,
      headers: { "cache-control": "no-store" },
    });
  }
}

async function proxyToPlanEventEdge(request: NextRequest): Promise<NextResponse> {
  if (!SUPABASE_URL || !SUPABASE_KEY || !WEB_SECRET) {
    return NextResponse.json({ detail: "Plan event Edge Function is not configured." }, { status: 503 });
  }
  if (request.method !== "POST") {
    return NextResponse.json({ detail: "Method not allowed." }, { status: 405 });
  }

  const headers = new Headers({
    apikey: SUPABASE_KEY,
    "content-type": request.headers.get("content-type") || "application/json",
    "x-deal-intel-client": WEB_SECRET,
  });
  // Only a JWT verified against Supabase's published signing keys can supply the account ID.
  const claims = await verify(request.cookies.get(ACCESS)?.value);
  if (claims?.sub) headers.set("x-deal-intel-user", claims.sub);

  const ip = (
    request.headers.get("cf-connecting-ip") ||
    request.headers.get("x-real-ip") ||
    (request.headers.get("x-forwarded-for") || "").split(",")[0]
  ).trim();
  if (ip) headers.set("x-deal-intel-client-ip", ip);

  try {
    const upstream = await fetch(`${SUPABASE_URL}/functions/v1/plan-event`, {
      method: "POST",
      headers,
      body: await request.arrayBuffer(),
      cache: "no-store",
    });
    return new NextResponse(upstream.body, {
      status: upstream.status,
      headers: {
        "content-type": upstream.headers.get("content-type") || "application/json",
        "cache-control": "no-store",
        ...(upstream.headers.get("retry-after") ? { "retry-after": upstream.headers.get("retry-after")! } : {}),
      },
    });
  } catch {
    // Plan-funnel analytics must not break the plans page.
    return NextResponse.json({ ok: true }, { status: 200, headers: { "cache-control": "no-store" } });
  }
}

async function proxyToPublicReadEdge(
  request: NextRequest,
  functionName: "market-briefs" | "briefs" | "deals",
  routePrefix: "market-briefs" | "briefs" | "deals",
): Promise<NextResponse> {
  if (!SUPABASE_URL || !SUPABASE_KEY) {
    return NextResponse.json({ detail: "Public data Edge Function is not configured." }, { status: 503 });
  }
  if (request.method !== "GET") {
    return NextResponse.json({ detail: "Method not allowed." }, { status: 405 });
  }

  if (functionName === "deals" && !WEB_SECRET) {
    return NextResponse.json({ detail: "Deals Edge Function is not configured." }, { status: 503 });
  }

  const rest = request.nextUrl.pathname.slice("/api/data/".length);
  const suffix = rest.slice(routePrefix.length);
  const headers = new Headers({ apikey: SUPABASE_KEY });
  if (functionName === "deals") {
    headers.set("x-deal-intel-client", WEB_SECRET);
    const ip = (
      request.headers.get("cf-connecting-ip") ||
      request.headers.get("x-real-ip") ||
      (request.headers.get("x-forwarded-for") || "").split(",")[0]
    ).trim();
    if (ip) headers.set("x-deal-intel-client-ip", ip);
  }
  try {
    const upstream = await fetch(
      `${SUPABASE_URL}/functions/v1/${functionName}${suffix}${request.nextUrl.search}`,
      { method: "GET", headers, cache: "no-store" },
    );
    return new NextResponse(upstream.body, {
      status: upstream.status,
      headers: {
        "content-type": upstream.headers.get("content-type") || "application/json",
        "cache-control": upstream.headers.get("cache-control") || "no-store",
      },
    });
  } catch {
    return NextResponse.json({ detail: "Public data is unavailable." }, {
      status: 502,
      headers: { "cache-control": "no-store" },
    });
  }
}

async function proxyToApi(request: NextRequest): Promise<NextResponse> {
  if (!API_ORIGIN) return NextResponse.json({ detail: "The API is not configured." }, { status: 503 });
  const rest = request.nextUrl.pathname.slice("/api/data/".length);
  const target = new URL(`${API_ORIGIN}/api/${rest}${request.nextUrl.search}`);
  const headers = new Headers(request.headers);
  // The signed-in account, from a verified session token only; whatever a browser sends in this header is dropped.
  headers.delete("x-deal-intel-user");
  const claims = await verify(request.cookies.get(ACCESS)?.value);
  if (claims?.sub) headers.set("x-deal-intel-user", claims.sub);
  headers.delete("cookie");
  headers.delete("authorization");
  if (WEB_SECRET) headers.set("x-deal-intel-client", WEB_SECRET);
  // Cloudflare supplies CF-Connecting-IP at its edge. Keep Vercel's headers as the fallback
  // for deployments that still run there. The API trusts this only alongside WEB_SECRET.
  const ip = (
    request.headers.get("cf-connecting-ip") ||
    request.headers.get("x-real-ip") ||
    (request.headers.get("x-forwarded-for") || "").split(",")[0]
  ).trim();
  if (ip) headers.set("x-deal-intel-client-ip", ip);
  else headers.delete("x-deal-intel-client-ip");
  return NextResponse.rewrite(target, { request: { headers } });
}

// /deals/stablecoins is a public-only page, not a deal id: signed-in visitors must reach it too.
const SHARED = [/^\/deals$/, /^\/deals\/(?!stablecoins$)[^/]+$/, /^\/markets$/, /^\/markets\/compare$/, /^\/coverage$/];
const APP_ONLY = [
  /^\/api-keys$/, /^\/briefs$/, /^\/briefs\/[^/]+$/, /^\/companies$/, /^\/countries(\/[^/]+)?$/, /^\/elections(\/.*)?$/, /^\/evaluation$/,
  /^\/investors(\/[^/]+)?$/, /^\/market-briefs\/.+$/, /^\/research$/, /^\/watchlists(\/[^/]+)?$/,
  /^\/markets\/(investments|monitoring|portfolio|portfolio\/cloud|screener|week|ngx-week|nse-week|valuation|model)$/,
];

/** Which kind of page a path is: one only the app has, one with a public version too, or neither. */
function pageKind(path: string): "app" | "shared" | "members" | null {
  if (membersOnlyPath(path) === "page") return "members";    // a research page only a signed-in account may read
  if (APP_ONLY.some((re) => re.test(path))) return "app";
  if (SHARED.some((re) => re.test(path))) return "shared";
  return null;
}

function appRewrite(request: NextRequest): NextResponse {
  const url = request.nextUrl.clone();
  // /briefs is the app's home page (app/app/page.tsx); every other page sits at /app + its address.
  url.pathname = request.nextUrl.pathname === "/briefs" ? "/app" : `/app${request.nextUrl.pathname}`;
  return NextResponse.rewrite(url);
}

export async function proxy(request: NextRequest, event: NextFetchEvent) {
  const path = request.nextUrl.pathname;
  if (path === "/api/data/site-settings" && process.env.SUPABASE_SITE_SETTINGS_EDGE_ENABLED === "1") {
    return await proxyToSiteSettingsEdge(request);
  }
  if (path === "/api/data/track" && process.env.SUPABASE_TRACKING_EDGE_ENABLED === "1") {
    return await proxyToTrackingEdge(request);
  }
  if (path === "/api/data/feedback" && process.env.SUPABASE_FEEDBACK_EDGE_ENABLED === "1") {
    return await proxyToResultFeedbackEdge(request);
  }
  if (path === "/api/data/plan-event" && process.env.SUPABASE_PLAN_EVENT_EDGE_ENABLED === "1") {
    return await proxyToPlanEventEdge(request);
  }
  if (
    (path === "/api/data/market-briefs" || path.startsWith("/api/data/market-briefs/")) &&
    process.env.SUPABASE_MARKET_BRIEFS_EDGE_ENABLED === "1"
  ) {
    return await proxyToPublicReadEdge(request, "market-briefs", "market-briefs");
  }
  if (
    path.startsWith("/api/data/briefs/") &&
    process.env.SUPABASE_BRIEFS_EDGE_ENABLED === "1"
  ) {
    return await proxyToPublicReadEdge(request, "briefs", "briefs");
  }
  const dealsCountry = request.nextUrl.searchParams.get("country")?.trim() || "";
  const dealsCountrySupported = !dealsCountry || /^[A-Za-z]{2}$/.test(dealsCountry);
  if (
    path === "/api/data/deals" &&
    !request.nextUrl.searchParams.has("since") &&
    dealsCountrySupported &&
    process.env.SUPABASE_DEALS_EDGE_ENABLED === "1"
  ) {
    return await proxyToPublicReadEdge(request, "deals", "deals");
  }
  if (membersOnlyPath(path) === "data") {                      // the page's data: a verified session or nothing
    const claims = await verify(request.cookies.get(ACCESS)?.value);
    if (!claims) return NextResponse.json({ detail: "Sign in to read this page." }, { status: 401, headers: { "cache-control": "no-store" } });
  }
  if (path.startsWith("/api/data/")) return await proxyToApi(request);
  if (path === "/app" || path.startsWith("/app/")) {             // old links: the short address, permanently
    const url = request.nextUrl.clone();
    url.pathname = path.slice(4) || "/deals";              // the app opens on Deals
    return NextResponse.redirect(url, 308);
  }
  const kind = pageKind(path);
  if (!kind) return NextResponse.next();
  // Browser tests run against a local production build without an account; never in a Vercel production deploy.
  if (process.env.DI_E2E_AUTH_BYPASS === "1" && process.env.VERCEL_ENV !== "production") {
    return kind === "members" ? NextResponse.next() : appRewrite(request);
  }
  // A visitor with no session at all sees a shared page's public version straight away.
  if (kind === "shared" && !request.cookies.get(ACCESS)?.value && !request.cookies.get(REFRESH)?.value) return NextResponse.next();
  if (!SUPABASE_URL || !SUPABASE_KEY) return kind === "shared" ? NextResponse.next() : redirectTo(request, "/account");

  let accessToken = request.cookies.get(ACCESS)?.value;
  let claims = await verify(accessToken);
  const renewed: { access_token?: string; refresh_token?: string; expires_in?: number } = {};

  if (!claims) {
    const refreshToken = request.cookies.get(REFRESH)?.value;
    if (refreshToken) {
      try {
        const r = await fetch(`${SUPABASE_URL}/auth/v1/token?grant_type=refresh_token`, {
          method: "POST",
          headers: { apikey: SUPABASE_KEY, "Content-Type": "application/json" },
          body: JSON.stringify({ refresh_token: refreshToken }),
          cache: "no-store",
        });
        if (r.ok) Object.assign(renewed, await r.json());
      } catch { /* treated as signed out */ }
      accessToken = renewed.access_token;
      claims = await verify(accessToken);
    }
  }
  if (!claims || !accessToken) {
    const response = kind === "shared" ? NextResponse.next() : redirectTo(request, "/account");
    response.cookies.set(ACCESS, "", cookieOptions(0));
    response.cookies.set(REFRESH, "", cookieOptions(0));
    return response;
  }

  let stateCookie: string | null = null;
  let state = await readAuthState(request.cookies.get(AUTH_STATE_COOKIE)?.value, STATE_SECRET, claims.sub);
  if (!state) {
    const facts = await accountFacts(accessToken, claims.sub);
    if (!facts) return kind === "shared" ? NextResponse.next() : redirectTo(request, "/account");
    state = { sub: claims.sub, ...facts, exp: 0 };
    // Record that this account used the app today (for the owner's admin page). This runs only when the
    // 30-minute account check is renewed, never per page, and never delays the response.
    event.waitUntil(
      fetch(`${SUPABASE_URL}/rest/v1/rpc/touch_my_activity`, {
        method: "POST",
        headers: { apikey: SUPABASE_KEY, Authorization: `Bearer ${accessToken}`, "Content-Type": "application/json" },
        body: "{}",
        cache: "no-store",
      }).catch(() => undefined),
    );
    if (STATE_SECRET) stateCookie = await signAuthState({ sub: claims.sub, ...facts }, STATE_SECRET);
  }

  let response: NextResponse;
  if (state.mfa && claims.aal !== "aal2") response = redirectTo(request, "/account/mfa");
  else if (!state.profile) response = redirectTo(request, "/account/profile");
  else response = kind === "members" ? NextResponse.next() : appRewrite(request);   // a members page is served where it is

  if (renewed.access_token && renewed.refresh_token) {
    response.cookies.set(ACCESS, renewed.access_token, cookieOptions(Math.max(60, renewed.expires_in || 3600)));
    response.cookies.set(REFRESH, renewed.refresh_token, cookieOptions(60 * 60 * 24 * 60));
  }
  if (stateCookie) response.cookies.set(AUTH_STATE_COOKIE, stateCookie, cookieOptions(AUTH_STATE_TTL_SECONDS));
  return response;
}

export const config = {
  matcher: ["/app", "/app/:path*", "/api/data/:path*", "/api-keys", "/briefs/:path*", "/companies", "/countries/:path*",
            "/coverage", "/deals/:path*", "/elections/:path*", "/evaluation", "/investors/:path*", "/market-briefs/:path*",
            "/markets/:path*", "/research", "/shared/research/:path*", "/watchlists/:path*"],
};
