export const visitorPattern = /^[a-z0-9]{8,40}$/;
export const referrerPattern = /^[a-z0-9.-]{1,100}$/;
export const utmPattern = /^[A-Za-z0-9._+-]{1,60}$/;
export const eventIdPattern = /^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}$/;

export const productActions = new Set([
  "deals_loaded", "investors_loaded", "events_loaded", "risk_data_loaded",
  "company_data_loaded", "watchlists_used", "brief_opened", "performance_data_loaded",
  "deal_search_submitted", "deal_opened", "research_submitted", "market_brief_opened", "deal_impression",
]);

export const behavioralActions = new Set([
  "deal_search_submitted", "deal_opened", "research_submitted", "market_brief_opened", "deal_impression",
]);

export interface TrackPayload {
  visitor: string;
  path: string;
  action: string;
  targetId: string;
  eventId: string;
  referrer: string;
  utmSource: string;
  utmMedium: string;
  utmCampaign: string;
  context: Record<string, unknown>;
}

export type TrackParseResult =
  | { ok: true; value: TrackPayload }
  | { ok: false; status: 400 | 413 };

export function parseTrackPayload(raw: string): TrackParseResult {
  if (new TextEncoder().encode(raw).byteLength > 1000) return { ok: false, status: 413 };

  let body: Record<string, unknown>;
  try {
    const parsed: unknown = JSON.parse(raw || "{}");
    if (!parsed || typeof parsed !== "object" || Array.isArray(parsed)) return { ok: false, status: 400 };
    body = parsed as Record<string, unknown>;
  } catch {
    return { ok: false, status: 400 };
  }

  const visitor = String(body.v ?? "");
  const path = String(body.p ?? "");
  const action = String(body.a ?? "");
  const targetId = String(body.t ?? "").slice(0, 160);
  const eventId = String(body.e ?? "");
  const referrer = String(body.r ?? "").toLowerCase();
  const utmSource = String(body.us ?? "");
  const utmMedium = String(body.um ?? "");
  const utmCampaign = String(body.uc ?? "");

  let context: unknown = body.c ?? {};
  try {
    if (typeof context === "string") context = JSON.parse(context);
  } catch {
    return { ok: false, status: 400 };
  }

  if (!visitorPattern.test(visitor)) return { ok: false, status: 400 };
  if (path && !(path.startsWith("/") && path.length <= 200)) return { ok: false, status: 400 };
  if (action && !productActions.has(action)) return { ok: false, status: 400 };
  if (!path && !action) return { ok: false, status: 400 };
  if (!context || typeof context !== "object" || Array.isArray(context) ||
      new TextEncoder().encode(JSON.stringify(context)).byteLength > 1200) return { ok: false, status: 400 };
  if ([...targetId].some((char) => char.charCodeAt(0) < 32)) return { ok: false, status: 400 };

  return {
    ok: true,
    value: { visitor, path, action, targetId, eventId, referrer, utmSource, utmMedium, utmCampaign,
      context: context as Record<string, unknown> },
  };
}

export function validSource(value: unknown, pattern: RegExp): string | null {
  const candidate = String(value ?? "");
  return pattern.test(candidate) ? candidate : null;
}
