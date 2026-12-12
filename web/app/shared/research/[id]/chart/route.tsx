import { ImageResponse } from "next/og";
import { apiHeaders, apiUrl } from "../../../../../lib/api-base";
import type { SharedResearch } from "../../../../../lib/shared-research";

/* The edition's chart as a PNG a publisher can attach to a LinkedIn post. 404 when the edition has no chart. */

export const runtime = "edge";
export const revalidate = 3600;

const C = { bg: "#07080a", line: "rgba(255,255,255,0.14)", text: "#f2efe8", muted: "#a3a39e",
  Completed: "#6ee7c8", Announced: "#7aa7ff", Pending: "#f0b86e", "Financing announced": "#c58bff",
  Conditional: "#f0b86e", "Facility announced": "#c58bff", "Announced stake": "#7aa7ff", Reported: "#a3a39e", Proposed: "#ff9d8a", Prospective: "#ff9d8a" } as Record<string, string>;

export async function GET(_req: Request, { params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  let brief: SharedResearch | null = null;
  try {
    const r = await fetch(apiUrl(`/api/shared-research/${encodeURIComponent(id)}`), { headers: apiHeaders(), next: { revalidate: 3600 }, signal: AbortSignal.timeout(4000) });
    brief = r.ok ? ((await r.json()) as SharedResearch) : null;
  } catch { brief = null; }
  const v = brief?.visual;
  if (!v) return new Response("No chart for this edition.", { status: 404 });
  const max = Math.max(...v.values.map((x) => x.usd), 1);
  const rows = v.values.slice(0, 12);
  return new ImageResponse(
    (
      <div style={{ width: "100%", height: "100%", display: "flex", flexDirection: "column", background: C.bg, color: C.text, padding: "48px 56px", fontFamily: "sans-serif" }}>
        <div style={{ display: "flex", justifyContent: "space-between", fontSize: 24, color: C.Completed, letterSpacing: 3, textTransform: "uppercase" }}>
          <span>{v.title}</span><span style={{ color: C.muted }}>{v.window}</span>
        </div>
        <div style={{ display: "flex", flex: 1, gap: 48, marginTop: 36 }}>
          <div style={{ display: "flex", flexDirection: "column", width: 420 }}>
            <div style={{ display: "flex", fontSize: 28, fontWeight: 700, marginBottom: 20 }}>Deal status</div>
            {v.counts.map((c) => (
              <div key={c.status} style={{ display: "flex", flexDirection: "column", marginBottom: 18 }}>
                <div style={{ display: "flex", justifyContent: "space-between", fontSize: 24 }}><span>{c.status}</span><span style={{ fontWeight: 700 }}>{c.n}</span></div>
                <div style={{ display: "flex", height: 12, marginTop: 6, background: C.line, borderRadius: 6 }}>
                  <div style={{ display: "flex", height: 12, borderRadius: 6, width: `${(c.n / v.total) * 100}%`, background: C[c.status] ?? C.muted }} />
                </div>
              </div>
            ))}
          </div>
          <div style={{ display: "flex", flexDirection: "column", flex: 1 }}>
            <div style={{ display: "flex", fontSize: 28, fontWeight: 700, marginBottom: 20 }}>Disclosed value, US$</div>
            {rows.map((x, i) => (
              <div key={i} style={{ display: "flex", alignItems: "center", marginBottom: 12 }}>
                <div style={{ display: "flex", flexDirection: "column", width: 300 }}>
                  <span style={{ fontSize: 22 }}>{x.name.length > 24 ? `${x.name.slice(0, 23)}...` : x.name}</span>
                  <span style={{ fontSize: 16, color: C.muted }}>{x.place}</span>
                </div>
                <div style={{ display: "flex", height: 26, borderRadius: 4, width: Math.max(8, (x.usd / max) * 360), background: x.hollow ? "transparent" : C[x.status] ?? C.muted, border: `2px ${x.hollow ? "dashed" : "solid"} ${C[x.status] ?? C.muted}` }} />
                <span style={{ fontSize: 22, fontWeight: 700, marginLeft: 12 }}>{x.usd_label}{x.local ? ` (${x.local})` : ""}</span>
              </div>
            ))}
          </div>
        </div>
        <div style={{ display: "flex", justifyContent: "space-between", fontSize: 18, color: C.muted, borderTop: `1px solid ${C.line}`, paddingTop: 16 }}>
          <span>Values measure different things and are not added up. Outlined bars are not secured capital.</span>
          <span>Research and data: deal-intelligence.app</span>
        </div>
      </div>
    ),
    { width: 1600, height: 1000, headers: { "Content-Disposition": `inline; filename="deal-intelligence-edition-chart.png"` } },
  );
}
