import { ImageResponse } from "next/og";
import { C, Frame, OG_SIZE, SITE, ogFonts } from "./og";
import { EDU_COMPANIES, EDU_COUNTED_RAISES, EDU_FINANCINGS, EDU_SIGNALS, EDU_TOTAL_COUNTED_M } from "./nigeria-education-register-data";
import {
  CE_COUNTED_RAISES,
  CE_FINANCINGS,
  CE_NOT_IN_THEIR_DB,
  CE_OUR_DATABASE,
  CE_OWNERSHIP,
  CE_TOTAL_COUNTED_M,
} from "./creative-economy-register-data";

/* Link-preview cards (1200x630) for the published research reports. The figures are fixed with the report, so a card
 * never depends on the API. Proposal pages show a "proposal for discussion" pill and no counterparty name. */

type Kind = "education" | "creative-economy" | "nigeria" | "energy" | "financial-inclusion" | "fund-managers" | "inclusion" | "health-finance";

const CARDS: Record<Kind, { title: string; sub: string; version: string; path: string; tiles: [string, string][] }> = {
  education: {
    title: "Nigeria's Education Sector Register",
    sub: "Companies, financings and expansion signals, kept as three separate datasets",
    version: "Version 2, 21 Dec 2026",
    path: "/reports/nigeria-education-deals-2026",
    tiles: [
      [String(EDU_COMPANIES.length), "companies operating in Nigeria"],
      [`$${EDU_TOTAL_COUNTED_M.toFixed(1)}M`, `counted across ${EDU_COUNTED_RAISES} disclosed raises`],
      [`${EDU_FINANCINGS.length} + ${EDU_SIGNALS.length}`, "financings, expansion signals"],
    ],
  },
  "creative-economy": {
    title: "Africa's Creative Economy Register",
    sub: "Financings and ownership changes, labelled by source count, corroboration and conflicts",
    version: "Version 1, 21 Dec 2026",
    path: "/reports/african-creative-economy-register-2026",
    tiles: [
      [`$${CE_TOTAL_COUNTED_M.toFixed(2)}M`, `counted across ${CE_COUNTED_RAISES} disclosed raises`],
      [String(CE_OUR_DATABASE.of), `${CE_FINANCINGS.length} financings, ${CE_OWNERSHIP.length} ownership changes`],
      [`${CE_NOT_IN_THEIR_DB} of ${CE_OUR_DATABASE.of}`, "unmatched in public data"],
    ],
  },
  "financial-inclusion": {
    title: "Nigeria SME Credit: The Last-Mile Proof Gap",
    sub: "Following disclosed SME-credit facilities to what the public record can, and cannot, prove",
    version: "Version 2, 23 Dec 2026",
    path: "/reports/financial-inclusion-capital-trace-2026",
    tiles: [["10", "disclosed commitments traced"], ["0 of 10", "publish drawdown or borrower reach"], ["2 of 10", "reach a lender project page"]],
  },
  "health-finance": {
    title: "Health Financing Context for Africa",
    sub: "Debt, trade, risk and screened private health funding, Nigeria in depth and 54 countries compared",
    version: "Version 1, 23 Dec 2026",
    path: "/reports/africa-health-finance-context-2026",
    tiles: [["3.3x", "Nigeria external debt service, 2020 to 2025"], ["54", "African countries compared"], ["32", "screened health funding rounds"]],
  },
  nigeria: {
    title: "Nigeria Capital Evidence Report",
    sub: "What disclosed financing can support, graded by the evidence behind each deal",
    version: "Version 1, 18 Dec 2026",
    path: "/reports/nigeria-capital-evidence-2026",
    tiles: [["$3.97bn", "counted across 54 deals"], ["$8.13bn", "headline sum of 71 records"], ["90%", "of counted dollars are debt"]],
  },
  inclusion: {
    title: "Inclusive Finance Capital Evidence Report",
    sub: "What disclosed investment and debt into African financial service providers can support, graded by evidence",
    version: "Version 1, 19 Dec 2026",
    path: "/reports/inclusive-finance-capital-evidence-2026",
    tiles: [["$1.34bn", "counted across 54 deals"], ["$2.76bn", "headline sum of 75 records"], ["75%", "of counted dollars are debt"]],
  },
  energy: {
    title: "African Energy and Infrastructure Capital Flows",
    sub: "Where disclosed financing went, transition and adjacent, deal by deal",
    version: "Version 3, 17 Dec 2026",
    path: "/reports/african-energy-capital-flows-2026",
    tiles: [["$3.24bn", "across 21 checked deals"], ["90%", "of dollars are debt"], ["43%", "directly transition related"]],
  },
  "fund-managers": {
    title: "The Capital Is Back. The Easy Money Isn't.",
    sub: "Documented capital channels for African managers—not confirmed 2027 openings—and a path to first close",
    version: "Version 5, revised 20 Dec 2026",
    path: "/reports/africa-fund-managers-2027",
    tiles: [["$2.1bn", "raised across Q1–Q3 2026"], ["64%", "of 2025 commitments from DFIs"], ["21%", "of 2025 commitments from African investors"]],
  },
};

export async function reportCard(kind: Kind, proposal: boolean) {
  const c = CARDS[kind];
  const path = proposal ? c.path.replace(/-2026$/, "") : c.path;
  const fonts = await ogFonts();
  return new ImageResponse(
    (
      <Frame
        pill={proposal ? "Proposal for discussion" : "Research report"}
        title={c.title}
        kicker={c.version}
        foot={`${SITE}${path}`}
        body={
          <div style={{ display: "flex", flexDirection: "column", flexGrow: 1 }}>
            <div style={{ display: "flex", fontSize: 26, color: C.muted, lineHeight: 1.3 }}>{c.sub}</div>
            <div style={{ display: "flex", marginTop: "auto", marginBottom: 18 }}>
              {c.tiles.map(([v, l]) => (
                <div key={v} style={{ display: "flex", flexDirection: "column", flexGrow: 1, marginRight: 18, padding: "18px 22px", borderRadius: 14, border: `1px solid ${C.line}`, background: C.panel }}>
                  <div style={{ display: "flex", fontFamily: "Display", fontSize: 54, fontWeight: 600, color: C.accent }}>{v}</div>
                  <div style={{ display: "flex", fontSize: 20, color: C.muted, marginTop: 4 }}>{l}</div>
                </div>
              ))}
            </div>
          </div>
        }
      />
    ),
    { ...OG_SIZE, fonts },
  );
}
