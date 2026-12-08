import { ImageResponse } from "next/og";
import { API_CONFIGURED, apiHeaders, apiUrl } from "../../../../lib/api-base";
import { briefEdition, briefTitle, researchedOn, type SharedResearch } from "../../../../lib/shared-research";

/* The link-preview card for one published edition (X, LinkedIn, WhatsApp, Telegram, Slack, iMessage, TikTok):
 * the edition's title, its period and a few facts taken from the report itself. Never fails: a slow or missing
 * report still returns a branded card so a crawler always gets an image. */

export const runtime = "edge";
export const revalidate = 3600;
export const alt = "Deal Intelligence research edition";
export const size = { width: 1200, height: 630 };
export const contentType = "image/png";

const C = { bg: "#07080a", panel: "#0e1013", line: "rgba(255,255,255,0.10)", text: "#f2efe8", muted: "#a3a39e", accent: "#6ee7c8" };

async function load(id: string): Promise<SharedResearch | null> {
  if (!API_CONFIGURED) return null;
  try {
    const r = await fetch(apiUrl(`/api/shared-research/${encodeURIComponent(id)}`), {
      headers: apiHeaders(), next: { revalidate: 3600 }, signal: AbortSignal.timeout(2500),
    });
    return r.ok ? ((await r.json()) as SharedResearch) : null;
  } catch {
    return null;
  }
}

export default async function Image({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  const brief = await load(id);
  const title = brief?.question ? briefTitle(brief.question) : "Deal Intelligence research";
  const edition = brief ? briefEdition(brief.answer) : null;
  const published = brief ? researchedOn(brief.researched_at) : null;
  const sources = brief?.evidence?.length ?? 0;
  const publishers = new Set((brief?.evidence ?? []).map((e) => e.source).filter(Boolean)).size;
  const developments = /\b(\d{1,3}) material developments\b/.exec(brief?.answer ?? "")?.[1];
  const facts: Array<[string, string]> = [];
  if (developments) facts.push([developments, "developments tracked"]);
  if (sources) facts.push([String(sources), "sources linked"]);
  if (publishers) facts.push([String(publishers), "publishers"]);
  const size2 = title.length > 48 ? 64 : 76;

  return new ImageResponse(
    (
      <div style={{ width: "100%", height: "100%", display: "flex", flexDirection: "column", justifyContent: "space-between", background: C.bg, color: C.text, padding: "64px 72px", fontFamily: "sans-serif", borderTop: `8px solid ${C.accent}` }}>
        <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", fontSize: 26, letterSpacing: 4, textTransform: "uppercase", color: C.accent }}>
          <span>Deal Intelligence</span>
          <span style={{ color: C.muted, letterSpacing: 2 }}>Research publication</span>
        </div>
        <div style={{ display: "flex", flexDirection: "column" }}>
          {edition && (
            <div style={{ display: "flex", fontSize: 32, color: C.accent, marginBottom: 20 }}>
              {edition.edition} · {edition.period}
            </div>
          )}
          <div style={{ display: "flex", fontSize: size2, fontWeight: 700, lineHeight: 1.06, letterSpacing: -2 }}>{title}</div>
        </div>
        <div style={{ display: "flex", alignItems: "flex-end", justifyContent: "space-between" }}>
          <div style={{ display: "flex", gap: 40 }}>
            {facts.map(([n, label]) => (
              <div key={label} style={{ display: "flex", flexDirection: "column" }}>
                <span style={{ fontSize: 56, fontWeight: 700 }}>{n}</span>
                <span style={{ fontSize: 22, color: C.muted }}>{label}</span>
              </div>
            ))}
          </div>
          <div style={{ display: "flex", flexDirection: "column", alignItems: "flex-end", fontSize: 24, color: C.muted }}>
            {published && <span>Published {published}</span>}
            <span>deal-intelligence.app</span>
          </div>
        </div>
      </div>
    ),
    { ...size },
  );
}
