import { ImageResponse } from "next/og";
import { apiHeaders, apiUrl } from "../../../../../lib/api-base";
import type { SharedResearch } from "../../../../../lib/shared-research";

/* The edition's chart as a PNG a publisher can attach to a LinkedIn post. 404 when the edition has no chart. */

export const runtime = "edge";
export const revalidate = 3600;

const C = { bg: "#07080a", line: "rgba(255,255,255,0.18)", text: "#f2efe8", muted: "#a3a39e",
  Completed: "#6ee7c8", Announced: "#7aa7ff", Pending: "#f0b86e", "Financing announced": "#c58bff",
  Conditional: "#f0b86e", "Facility announced": "#c58bff", "Announced stake": "#7aa7ff", Reported: "#a3a39e", Proposed: "#ff9d8a", Prospective: "#ff9d8a" } as Record<string, string>;

/* The renderer ships one regular-weight font, so weight is added with a stroke in the text colour. */
const bold = (colour: string, px = 1.4) => ({ WebkitTextStroke: `${px}px ${colour}` });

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
  const top = Math.max(...v.counts.map((c) => c.n), 1);
  return new ImageResponse(
    (
      <div style={{ width: "100%", height: "100%", display: "flex", flexDirection: "column", background: C.bg, color: C.text, padding: "44px 56px", fontFamily: "sans-serif" }}>
        <div style={{ display: "flex", justifyContent: "space-between", alignItems: "flex-end" }}>
          <span style={{ fontSize: 54, letterSpacing: -1, ...bold(C.text, 1.2) }}>{v.title}</span>
          <span style={{ fontSize: 26, color: C.muted, fontWeight: 600 }}>{v.window}</span>
        </div>
        <div style={{ display: "flex", flex: 1, gap: 56, marginTop: 28 }}>
          <div style={{ display: "flex", flexDirection: "column", width: 470 }}>
            <div style={{ display: "flex", fontSize: 32, marginBottom: 16, color: C.Completed, ...bold(C.Completed, 0.8) }}>DEAL STATUS</div>
            {v.counts.map((c) => (
              <div key={c.status} style={{ display: "flex", flexDirection: "column", marginBottom: 16 }}>
                <div style={{ display: "flex", justifyContent: "space-between", alignItems: "flex-end" }}>
                  <span style={{ fontSize: 30, ...bold(C.text, 0.4) }}>{c.status}</span>
                  <span style={{ fontSize: 56, lineHeight: 1, color: C[c.status] ?? C.text, ...bold(C[c.status] ?? C.text, 1.5) }}>{c.n}</span>
                </div>
                <div style={{ display: "flex", height: 20, marginTop: 6, background: C.line, borderRadius: 10 }}>
                  <div style={{ display: "flex", height: 20, borderRadius: 10, width: `${(c.n / top) * 100}%`, background: C[c.status] ?? C.muted }} />
                </div>
              </div>
            ))}
          </div>
          <div style={{ display: "flex", flexDirection: "column", flex: 1 }}>
            <div style={{ display: "flex", fontSize: 32, marginBottom: 16, color: C.Completed, ...bold(C.Completed, 0.8) }}>DISCLOSED VALUE, US$</div>
            {rows.map((x, i) => {
              const col = C[x.status] ?? C.muted;
              return (
                <div key={i} style={{ display: "flex", alignItems: "center", marginBottom: 10 }}>
                  <div style={{ display: "flex", flexDirection: "column", width: 390 }}>
                    <span style={{ fontSize: 27, ...bold(C.text, 0.4) }}>{x.name.length > 27 ? `${x.name.slice(0, 26)}...` : x.name}</span>
                    <span style={{ fontSize: 20, color: C.muted }}>{x.place} | {x.status.toLowerCase()}</span>
                  </div>
                  <div style={{ display: "flex", height: 44, borderRadius: 6, width: Math.max(26, (x.usd / max) * 260), background: x.hollow ? `${col}33` : col, border: `4px ${x.hollow ? "dashed" : "solid"} ${col}` }} />
                  <span style={{ fontSize: 28, marginLeft: 14, ...bold(C.text, 0.7) }}>{x.usd_label}{x.local ? ` (${x.local})` : ""}</span>
                </div>
              );
            })}
          </div>
        </div>
        <div style={{ display: "flex", justifyContent: "space-between", fontSize: 21, color: C.muted, borderTop: `2px solid ${C.line}`, paddingTop: 14 }}>
          <span>Values measure different things and are not added up. Outlined bars are not secured capital.</span>
          <span style={{ color: C.text, ...bold(C.text, 0.8) }}>Research and data: Deal Intelligence</span>
        </div>
      </div>
    ),
    { width: 1600, height: 1000, headers: { "Content-Disposition": `inline; filename="deal-intelligence-edition-chart.png"` } },
  );
}
