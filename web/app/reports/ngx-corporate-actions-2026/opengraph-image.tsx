import { ImageResponse } from "next/og";
import { TOTALS } from "../../../lib/corporate-actions-v2-data";

/* The link-preview card for the corporate actions report (LinkedIn, X, WhatsApp, Slack). Every figure is read from the
 * report's own frozen data, so the card cannot disagree with the page. */

export const runtime = "edge";
export const alt = "Corporate actions on Nigerian shares: what the exchange's own daily price lists show";
export const size = { width: 1200, height: 630 };
export const contentType = "image/png";

const SITE_URL = process.env.NEXT_PUBLIC_SITE_URL?.trim().replace(/^https?:\/\//, "").replace(/\/$/, "") || "deal-intelligence.app";
const C = { bg: "#07080a", line: "rgba(255,255,255,0.09)", text: "#f2efe8", muted: "#9a9a96", accent: "#6ee7c8" };

export default function Image() {
  const tiles: [string, string][] = [
    [String(TOTALS.counted), "days the reference price fell"],
    [String(TOTALS.shares), "shares"],
    [String(TOTALS.sourced), "actions tied to a source"],
    [String(TOTALS.inTable - TOTALS.stored), "rows set aside"],
  ];
  return new ImageResponse(
    (
      <div style={{ width: "100%", height: "100%", display: "flex", flexDirection: "column", justifyContent: "space-between", background: C.bg,
        color: C.text, padding: "56px 64px", backgroundImage: "radial-gradient(circle at 80% -10%, rgba(110,231,200,0.16), transparent 55%)" }}>
        <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between" }}>
          <div style={{ display: "flex", alignItems: "center", gap: 14, fontSize: 28, fontWeight: 700 }}>
            <div style={{ display: "flex", width: 12, height: 12, borderRadius: 6, background: C.accent }} />
            Deal Intelligence
          </div>
          <div style={{ display: "flex", fontSize: 24, color: C.muted }}>{SITE_URL}</div>
        </div>
        <div style={{ display: "flex", flexDirection: "column" }}>
          <div style={{ display: "flex", fontSize: 24, color: C.accent, letterSpacing: 2 }}>NIGERIA, JULY 2014 TO DECEMBER 2026</div>
          <div style={{ display: "flex", flexDirection: "column", marginTop: 16, fontSize: 74, fontWeight: 700, lineHeight: 1.04, letterSpacing: -2 }}>
            <span>Corporate actions on</span>
            <span>Nigerian shares</span>
          </div>
          <div style={{ display: "flex", marginTop: 22, fontSize: 30, color: C.muted, width: 960 }}>
            What the exchange&apos;s own daily price lists show, with every limit stated.
          </div>
        </div>
        <div style={{ display: "flex", borderTop: `1px solid ${C.line}`, paddingTop: 22 }}>
          <div style={{ display: "flex", gap: 48 }}>
            {tiles.map(([n, label]) => (
              <div key={label} style={{ display: "flex", flexDirection: "column" }}>
                <div style={{ display: "flex", fontSize: 48, fontWeight: 700 }}>{n}</div>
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
