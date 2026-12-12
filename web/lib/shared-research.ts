/** A shared research brief as the public link serves it (/api/shared-research/{id}): contacts redacted, excerpts
 * cleaned and internal audit fields left out by the API. */
import type { ResearchResult } from "./market";

/** The data behind an edition's two charts, built by the API from the same deal records as the report. */
export type EditionVisual = {
  title: string; window: string; published: string; total: number; completed: number;
  counts: { status: string; n: number; names: string[] }[];
  values: { name: string; place: string; status: string; usd: number; usd_label: string; local: string | null; hollow: boolean }[];
  undisclosed: string[]; evidence: number; publishers: number; note: string;
};

export type SharedResearch = Omit<ResearchResult, "validation" | "query_plan" | "query_execution"> & {
  researched_at?: string;
  visual?: EditionVisual;
  post_text?: string;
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

const HEADER_LINE = /\s\|\s/;

/** Link-preview text: the first real paragraph, skipping the report's title block ("Deal Intelligence | Monitor",
 * "Second edition | dates") and headings, without citation markers, cut at a sentence end within `max` characters. */
export function socialSummary(answer: string, max = 230): string {
  const paragraphs = (answer || "").replace(/\r\n/g, "\n").split(/\n\s*\n/).map((part) => part.trim()).filter(Boolean);
  const body = paragraphs.find((part) => {
    const lines = part.split("\n");
    if (lines.every((line) => line.startsWith("#") || (HEADER_LINE.test(line) && line.length < 140))) return false;
    if (/^[-*•|]/.test(part)) return false;
    return part.replace(/\[\d{1,3}\]/g, "").trim().length >= 60;
  });
  const text = (body ?? "").replace(/\s*\[\d{1,3}\]/g, "").replace(/\*\*/g, "").replace(/\s+/g, " ").trim();
  if (!text) return "";
  let out = "";
  for (const sentence of text.split(/(?<=[.!?])\s+/)) {
    const next = out ? `${out} ${sentence}` : sentence;
    if (next.length > max) break;
    out = next;
  }
  if (out) return out;
  return `${text.slice(0, max - 1).replace(/\s+\S*$/, "")}…`;
}

/** "Second edition" and its period from the report's title block, when it has one. */
export function briefEdition(answer: string): { edition: string; period: string } | null {
  for (const line of (answer || "").split("\n").slice(0, 6)) {
    const m = /^(.{3,40}?\bedition)\s*\|\s*(.{3,60})$/i.exec(line.trim());
    if (m) return { edition: m[1].trim(), period: m[2].trim() };
  }
  return null;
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
  const lines = (answer || "").replace(/\r\n/g, "\n").split("\n");
  const cells = (line: string) => line.trim().replace(/^\|/, "").replace(/\|$/, "").split("|").map((cell) => cell.trim());
  const isPipeRow = (line: string) => line.includes("|") && cells(line).length > 1;
  const isSeparator = (line: string) => isPipeRow(line) && cells(line).every((cell) => /^:?-{3,}:?$/.test(cell));

  let i = 0;
  while (i < lines.length) {
    while (i < lines.length && !lines[i].trim()) i++;
    if (i >= lines.length) break;

    // Detect tables line-by-line, even if the source has inconsistent blank lines.
    if (i + 1 < lines.length && isPipeRow(lines[i]) && isSeparator(lines[i + 1])) {
      const headers = cells(lines[i]);
      i += 2;
      const rows: string[][] = [];
      while (i < lines.length && isPipeRow(lines[i]) && !isSeparator(lines[i])) {
        rows.push(cells(lines[i]));
        i++;
      }
      if (headers.length > 1 && rows.length) {
        out.push({ kind: "table", headers, rows });
        continue;
      }
    }

    const paragraphLines: string[] = [];
    while (i < lines.length && lines[i].trim()) {
      // Stop before a table so it is parsed as its own block on the next pass.
      if (paragraphLines.length > 0 && i + 1 < lines.length && isPipeRow(lines[i]) && isSeparator(lines[i + 1])) break;
      paragraphLines.push(lines[i].trim());
      i++;
    }
    if (!paragraphLines.length) continue;

    const para = paragraphLines.join("\n");
    if (paragraphLines.every((line) => /^[-*•]\s+/.test(line))) {
      out.push({ kind: "list", items: paragraphLines.map((line) => line.replace(/^[-*•]\s+/, "")) });
      continue;
    }
    const md = /^#{1,4}\s+(.+)$/.exec(para);
    if (md) { out.push({ kind: "heading", text: md[1].replace(/\*\*/g, "").trim() }); continue; }
    const words = para.split(/\s+/).length;
    const bold = /^\*\*([\s\S]+)\*\*:?$/.exec(para);
    if (bold && words <= 12 && para.length <= 120) { out.push({ kind: "heading", text: bold[1].trim() }); continue; }
    const displayPara = bold ? bold[1].trim() : para;
    if (paragraphLines.length === 1 && words <= 8 && para.length <= 70 && !CITE.test(para) && !/[.:;!?,]$/.test(para)) {
      out.push({ kind: "heading", text: para });
      continue;
    }
    out.push({ kind: "paragraph", text: displayPara });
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

// Shared-research consumers may also need the evidence record type.
export type { EvidenceItem } from "./market";
