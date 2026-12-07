/** A shared research brief as the public link serves it (/api/shared-research/{id}): contacts redacted, excerpts
 * cleaned and internal audit fields left out by the API. */
import type { ResearchResult } from "./market";

export type SharedResearch = Omit<ResearchResult, "validation" | "query_plan" | "query_execution"> & {
  researched_at?: string;
  validation?: { grounded_share: number | null; needs_review: boolean };
};

const EVENT = /^investigate this recent market event:\s*["“](.+?)["”]/i;

/** The heading a reader sees: the company or topic asked about, or the event a market-event brief covers. */
export function briefTitle(question: string): string {
  const q = (question || "").trim();
  const event = EVENT.exec(q);
  if (event) return event[1].trim();
  const first = q.split(/(?<=[.?!])\s/)[0] ?? q;
  const t = first.length > 140 ? `${first.slice(0, 137).replace(/\s+\S*$/, "")}…` : first;
  return t.charAt(0).toUpperCase() + t.slice(1);
}

/** "Research brief" or "Market event brief", for the eyebrow and the link preview. */
export function briefKind(question: string): string {
  return EVENT.test((question || "").trim()) ? "Market event brief" : "Research brief";
}

/** One-sentence summary for link previews: the answer's first sentence without its citation markers. */
export function briefSummary(answer: string, max = 200): string {
  const text = (answer || "").replace(/\s*\[\d{1,3}\]/g, "").replace(/\*\*/g, "").replace(/\s+/g, " ").trim();
  const first = text.split(/(?<=[.!?])\s/)[0] ?? text;
  return first.length > max ? `${first.slice(0, max - 1).replace(/\s+\S*$/, "")}…` : first;
}

export function researchedOn(iso?: string): string | null {
  if (!iso) return null;
  const d = new Date(iso);
  return Number.isNaN(d.getTime()) ? null : d.toLocaleDateString("en-GB", { day: "numeric", month: "long", year: "numeric", timeZone: "UTC" });
}

export type Block =
  | { kind: "heading"; text: string }
  | { kind: "paragraph"; text: string }
  | { kind: "list"; items: string[] }
  | { kind: "table"; headers: string[]; rows: string[][] };

const CITE = /\[\d{1,3}\]/;

/** The answer as headings, paragraphs and lists. A short line with no citation and no closing punctuation is a section
 * heading ("Grants and Awards"); markdown headings and bullet lists are honoured. */
export function answerBlocks(answer: string): Block[] {
  const out: Block[] = [];
  for (const raw of (answer || "").split(/\n\s*\n/)) {
    const para = raw.trim();
    if (!para) continue;
    const lines = para.split("\n").map((l) => l.trim()).filter(Boolean);
    // Convert Markdown pipe tables into semantic table blocks for accessible HTML rendering.
    if (lines.length >= 2 && lines[0].includes("|") && /^\|?\s*:?-{3,}/.test(lines[1])) {
      const cells = (line: string) => line.replace(/^\|/, "").replace(/\|$/, "").split("|").map((cell) => cell.trim());
      const headers = cells(lines[0]);
      const rows = lines.slice(2).filter((line) => line.includes("|")).map(cells);
      if (headers.length > 1 && rows.length) {
        out.push({ kind: "table", headers, rows });
        continue;
      }
    }
    if (lines.length > 0 && lines.every((l) => /^[-*•]\s+/.test(l))) {
      out.push({ kind: "list", items: lines.map((l) => l.replace(/^[-*•]\s+/, "")) });
      continue;
    }
    const md = /^#{1,4}\s+(.+)$/.exec(para);
    if (md) { out.push({ kind: "heading", text: md[1].replace(/\*\*/g, "").trim() }); continue; }
    const words = para.split(/\s+/).length;
    const bold = /^\*\*([^*]+)\*\*:?$/.exec(para);
    if (bold) { out.push({ kind: "heading", text: bold[1].trim() }); continue; }
    if (lines.length === 1 && words <= 8 && para.length <= 70 && !CITE.test(para) && !/[.:;!?,]$/.test(para)) {
      out.push({ kind: "heading", text: para });
      continue;
    }
    out.push({ kind: "paragraph", text: para });
  }
  return out;
}

export type Inline = { kind: "text"; text: string } | { kind: "bold"; text: string } | { kind: "cite"; refs: number[] };

/** A paragraph's text with runs of citation markers grouped ("[12][13] [15]" -> one group of 12, 13, 15). */
export function inlineParts(text: string): Inline[] {
  const out: Inline[] = [];
  for (const piece of text.split(/((?:\s*\[\d{1,3}\])+|\*\*[^*]+\*\*)/g)) {
    if (!piece) continue;
    if (/^(?:\s*\[\d{1,3}\])+$/.test(piece)) {
      out.push({ kind: "cite", refs: [...piece.matchAll(/\[(\d{1,3})\]/g)].map((m) => Number(m[1])) });
    } else if (/^\*\*[^*]+\*\*$/.test(piece)) {
      out.push({ kind: "bold", text: piece.slice(2, -2) });
    } else {
      out.push({ kind: "text", text: piece });
    }
  }
  return out;
}
