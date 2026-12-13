import { ImageResponse } from "next/og";
import { apiHeaders, apiUrl } from "../../../../../lib/api-base";
import type { SharedResearch } from "../../../../../lib/shared-research";

/* The edition's chart as a PNG a publisher can attach to a LinkedIn post. 404 when the edition has no chart. */

export const runtime = "edge";
export const revalidate = 3600;

const C = { bg: "#0a0b0d", line: "rgba(255,255,255,0.12)", text: "#f2efe8", muted: "#a3a39e",
  Completed: "#5fcdb0", Announced: "#7f9fe0", Pending: "#d9a864", "Financing announced": "#b393e0",
  Conditional: "#d9a864", "Facility announced": "#b393e0", "Announced stake": "#7f9fe0", Reported: "#a3a39e", Proposed: "#e08c7d", Prospective: "#e08c7d",
  Signed: "#b393e0", Committed: "#7f9fe0", "Financial close": "#5fcdb0", "Approval reported": "#d9a864" } as Record<string, string>;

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
      <div style={{ width: "100%", height: "100%", display: "flex", flexDirection: "column", background: C.bg, color: C.text, padding: "52px 64px", fontFamily: "sans-serif" }}>
        <div style={{ display: "flex", justifyContent: "space-between", alignItems: "flex-end" }}>
          <span style={{ fontSize: 40, ...bold(C.text, 0.8) }}>{v.title}</span>
          <span style={{ fontSize: 22, color: C.muted }}>{v.window}</span>
        </div>
        <div style={{ display: "flex", flex: 1, gap: 72, marginTop: 36 }}>
          <div style={{ display: "flex", flexDirection: "column", flex: 1 }}>
            <div style={{ display: "flex", fontSize: 20, marginBottom: 18, color: C.muted, letterSpacing: 3 }}>DEAL STATUS</div>
            <div style={{ display: "flex", flexDirection: "column", flex: 1, justifyContent: "space-between", paddingBottom: 28 }}>
              {v.counts.map((c) => (
                <div key={c.status} style={{ display: "flex", alignItems: "center" }}>
                  <div style={{ display: "flex", flexDirection: "column", width: 340 }}>
                    <span style={{ fontSize: 23 }}>{c.status}</span>
                    <span style={{ fontSize: 16, color: C.muted }}>{c.n === 1 ? "1 deal" : `${c.n} deals`}</span>
                  </div>
                  <div style={{ display: "flex", height: 22, borderRadius: 3, width: Math.max(18, (c.n / top) * 170), background: C[c.status] ?? C.muted, opacity: 0.9 }} />
                  <span style={{ fontSize: 22, marginLeft: 14, color: C[c.status] ?? C.text }}>{c.n}</span>
                </div>
              ))}
            </div>
          </div>
          <div style={{ display: "flex", flexDirection: "column", flex: 1 }}>
            <div style={{ display: "flex", fontSize: 20, marginBottom: 18, color: C.muted, letterSpacing: 3 }}>DISCLOSED VALUE, US$</div>
            <div style={{ display: "flex", flexDirection: "column", flex: 1, justifyContent: "space-between", paddingBottom: 28 }}>
              {rows.map((x, i) => {
                const col = C[x.status] ?? C.muted;
                return (
                  <div key={i} style={{ display: "flex", alignItems: "center" }}>
                    <div style={{ display: "flex", flexDirection: "column", width: 340 }}>
                      <span style={{ fontSize: 23 }}>{x.name.length > 24 ? `${x.name.slice(0, 23)}...` : x.name}</span>
                      <span style={{ fontSize: 16, color: C.muted }}>{x.place} | {x.status.toLowerCase()}</span>
                    </div>
                    <div style={{ display: "flex", height: 22, borderRadius: 3, width: Math.max(18, (x.usd / max) * 170), background: x.hollow ? "transparent" : col, border: `2px ${x.hollow ? "dashed" : "solid"} ${col}`, opacity: 0.9 }} />
                    <span style={{ fontSize: 22, marginLeft: 14 }}>{x.usd_label}{x.local ? ` (${x.local})` : ""}</span>
                  </div>
                );
              })}
            </div>
          </div>
        </div>
        <div style={{ display: "flex", justifyContent: "space-between", fontSize: 17, color: C.muted, borderTop: `1px solid ${C.line}`, paddingTop: 16 }}>
          <span>Values measure different things and are not added up.{v.values.some((x) => x.hollow) ? " Outlined bars are not secured capital." : ""}</span>
          <span>Research and data: Deal Intelligence</span>
        </div>
      </div>
    ),
    { width: 1600, height: 1000, headers: { "Cache-Control": "public, max-age=60, s-maxage=3600, stale-while-revalidate=14400", "Content-Disposition": `inline; filename="deal-intelligence-edition-chart.png"` } },
  );
}
