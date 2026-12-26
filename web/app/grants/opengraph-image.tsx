import { ImageResponse } from "next/og";
import { API_CONFIGURED, apiHeaders, apiUrl } from "../../lib/api-base";

/* The link-preview card for /grants (WhatsApp, X, LinkedIn, Facebook, Telegram, Slack): the headline and the live
 * make-up of the directory. Only counts read from the API are shown, and the fetch has a short timeout so a crawler
 * always gets an image. */

export const runtime = "edge";
export const revalidate = 3600;
export const alt = "Grants, accelerators and prizes for African founders, each read from the programme's own page";
export const size = { width: 1200, height: 630 };
export const contentType = "image/png";

const SITE_URL = process.env.NEXT_PUBLIC_SITE_URL?.trim().replace(/^https?:\/\//, "").replace(/\/$/, "") || "deal-intelligence.app";
const C = { bg: "#07080a", panel: "#0e1013", line: "rgba(255,255,255,0.09)", text: "#f2efe8", muted: "#9a9a96", accent: "#6ee7c8" };

type Row = { kind: string };

async function kinds(): Promise<Record<string, number>> {
  if (!API_CONFIGURED) return {};
  try {
    const r = await fetch(apiUrl("/api/founder-programmes"), { headers: apiHeaders(), next: { revalidate: 3600 }, signal: AbortSignal.timeout(4000) });
    if (!r.ok) return {};
    const rows = ((await r.json()) as { programmes?: Row[] }).programmes ?? [];
    return rows.reduce<Record<string, number>>((acc, p) => ({ ...acc, [p.kind]: (acc[p.kind] ?? 0) + 1 }), {});
  } catch {
    return {};
  }
}

const LABELS: [string, string][] = [
  ["accelerator", "Accelerators"], ["grant", "Grants"], ["competition", "Prizes and competitions"],
  ["fellowship", "Fellowships"], ["fund", "Funds"],
];

export default async function Image() {
  const counts = await kinds();
  const total = Object.values(counts).reduce((a, b) => a + b, 0);
  const tiles = LABELS.filter(([k]) => counts[k]).map(([k, label]) => [String(counts[k]), label] as [string, string]);
  return new ImageResponse(
    (
      <div style={{ width: "100%", height: "100%", display: "flex", flexDirection: "column", justifyContent: "space-between", background: C.bg,
        color: C.text, padding: "56px 64px", backgroundImage: "radial-gradient(circle at 80% -10%, rgba(110,231,200,0.16), transparent 55%)" }}>
        <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between" }}>
          <div style={{ display: "flex", alignItems: "center", gap: 14, fontSize: 28, fontWeight: 700 }}>
            <div style={{ display: "flex", width: 12, height: 12, borderRadius: 6, background: C.accent }} />
            Deal Intelligence
          </div>
          <div style={{ display: "flex", fontSize: 24, color: C.muted }}>{`${SITE_URL}/grants`}</div>
        </div>
        <div style={{ display: "flex", flexDirection: "column" }}>
          <div style={{ display: "flex", fontSize: 24, color: C.accent, letterSpacing: 2 }}>FUNDING BEYOND EQUITY ROUNDS</div>
          <div style={{ display: "flex", flexDirection: "column", marginTop: 16, fontSize: 78, fontWeight: 700, lineHeight: 1.04, letterSpacing: -2 }}>
            <span>Grants, accelerators</span>
            <span>and prizes for African founders</span>
          </div>
          <div style={{ display: "flex", marginTop: 22, fontSize: 28, color: C.muted, width: 900 }}>
            {total ? `${total} programmes, each read from its own official page.` : "Each read from the programme's own official page."}
          </div>
        </div>
        <div style={{ display: "flex", borderTop: `1px solid ${C.line}`, paddingTop: 22 }}>
          <div style={{ display: "flex", gap: 44 }}>
            {tiles.map(([n, label]) => (
              <div key={label} style={{ display: "flex", flexDirection: "column" }}>
                <div style={{ display: "flex", fontSize: 44, fontWeight: 700 }}>{n}</div>
                <div style={{ display: "flex", fontSize: 20, color: C.muted, marginTop: 2 }}>{label}</div>
              </div>
            ))}
          </div>
        </div>
      </div>
    ),
    { ...size },
  );
}
