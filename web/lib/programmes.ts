import { API_CONFIGURED, apiHeaders, apiUrl } from "./api-base";

/** One grant, accelerator or prize open to African founders, as /api/founder-programmes returns it. */
export type Programme = {
  name: string;
  kind: "grant" | "accelerator" | "fellowship" | "competition" | "fund";
  run_by: string;
  offer_text: string;
  equity_taken: "yes" | "no" | "not_stated";
  who_can_apply: string;
  route: "programme_application" | "contact_page" | "not_stated";
  url: string;
  note: string;
  checked_on: string;
  sources: { label: string; url: string }[];
  evidence_note: string;
  /** "curated" (written by a person), "auto" (read from the official page by the weekly job) or "auto_refreshed"
   * (a curated entry whose wording the weekly job re-read from the page after it changed). */
  origin?: "curated" | "auto" | "auto_refreshed";
  refreshed_on?: string;
  review: {
    state: "current" | "reverify";
    reasons: string[];
    reviewed_days_ago: number;
    page_check: { status: string; last_read: string | null; changed_on: string | null } | null;
  };
};

export type ProgrammesResponse = { programmes: Programme[]; note: string };

export const KIND_LABELS: Record<Programme["kind"], string> = {
  grant: "Grant",
  accelerator: "Accelerator",
  fellowship: "Fellowship",
  competition: "Prize or competition",
  fund: "Fund",
};

export const EQUITY_LABELS: Record<Programme["equity_taken"], string> = {
  yes: "Takes equity, as the programme states",
  no: "Equity-free, as the programme states",
  not_stated: "Equity terms not stated on the page read",
};

/** A stable fragment for linking straight to one programme. */
export function programmeSlug(name: string): string {
  return name.toLowerCase().normalize("NFKD").replace(/[^a-z0-9]+/g, "-").replace(/^-+|-+$/g, "").slice(0, 60);
}

/** Server-side read of the directory, with a short timeout so a crawler or a build never waits on it. */
export async function loadProgrammes(): Promise<ProgrammesResponse | null> {
  if (!API_CONFIGURED) return null;
  try {
    const r = await fetch(apiUrl("/api/founder-programmes"), { headers: apiHeaders(), next: { revalidate: 3600 }, signal: AbortSignal.timeout(6000) });
    return r.ok ? ((await r.json()) as ProgrammesResponse) : null;
  } catch {
    return null;
  }
}

/** The directory's make-up in one line, for the page description and the share card. */
export function summarise(programmes: Programme[]): string {
  const count = (kind: Programme["kind"]) => programmes.filter((p) => p.kind === kind).length;
  const parts: [number, string, string][] = [
    [count("accelerator"), "accelerator", "accelerators"], [count("grant"), "grant", "grants"],
    [count("competition"), "prize or competition", "prizes and competitions"], [count("fellowship"), "fellowship", "fellowships"],
    [count("fund"), "fund", "funds"],
  ];
  return parts.filter(([n]) => n > 0).map(([n, one, many]) => `${n} ${n === 1 ? one : many}`).join(", ");
}
