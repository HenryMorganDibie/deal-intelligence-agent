/**
 * Research pages that are shared with account holders only.
 *
 * A normal shared research page opens for anyone holding its link. A page listed here still lives at
 * /shared/research/<id>, but the proxy lets only a signed-in account read it, and the same check covers the data
 * address its page reads from, so the link alone is not enough.
 */
export const MEMBERS_ONLY_RESEARCH = new Set<string>([
  "26c89d69-7e22-42c2-ba6e-0517c33df30f", // Regulator-Confirmed Deals: Financial Sector, Fintech and Private Equity
  "3e2af0f9-fedf-4c2e-b4da-f09114c0bb2a", // African Deal Activity Monitor, December 2026 (draft for review)
]);

/** What each members-only page is, for the owner's admin shortcut. */
export const MEMBERS_ONLY_TITLES: Record<string, { title: string; for: string }> = {
  "26c89d69-7e22-42c2-ba6e-0517c33df30f": {
    title: "Regulator-Confirmed Deals: Financial Sector, Fintech and Private Equity",
    for: "Shared with Boardlot, 10 December 2026",
  },
  "3e2af0f9-fedf-4c2e-b4da-f09114c0bb2a": {
    title: "African Deal Activity Monitor, December 2026 (draft for review)",
    for: "Draft for the owner to review, signed-in accounts only. Not yet shared with Boardlot.",
  },
};

/** Public research pages (anyone with the link can read them) that were sent to a partner, for the owner's admin shortcut. */
export const PARTNER_SHARED_PAGES: { id: string; title: string; for: string }[] = [
  {
    id: "b7f2c4a1-6d83-4e29-9a51-2c8e7f4d6103",
    title: "African Deal Activity & Property Monitor, second edition (Boardlot edition)",
    for: "Shared with Boardlot, 7 December 2026. Public link. The Boardlot-branded copy.",
  },
  {
    id: "e5d1a8c3-2f47-4b96-8c0d-7a3b9e6f1d52",
    title: "African Deal Activity & Property Monitor, second edition (Deal Intelligence edition)",
    for: "Published 7 December 2026. Public link. The Deal Intelligence-branded copy.",
  },
];

const PAGE = /^\/shared\/research\/([0-9a-f-]{36})\/?$/i;
const DATA = /^\/api\/data\/shared-research\/([0-9a-f-]{36})\/?$/i;

/** "page" or "data" when the path is a members-only research page or the data it reads, otherwise null. */
export function membersOnlyPath(path: string): "page" | "data" | null {
  const page = PAGE.exec(path);
  if (page && MEMBERS_ONLY_RESEARCH.has(page[1].toLowerCase())) return "page";
  const data = DATA.exec(path);
  if (data && MEMBERS_ONLY_RESEARCH.has(data[1].toLowerCase())) return "data";
  return null;
}
