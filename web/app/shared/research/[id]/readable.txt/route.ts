import { apiHeaders, apiUrl } from "../../../../../lib/api-base";
import { answerBlocks, briefKind, briefTitle, researchedOn, type SharedResearch } from "../../../../../lib/shared-research";

export const revalidate = 300;

function plainText(brief: SharedResearch): string {
  const lines: string[] = [
    briefTitle(brief.question),
    briefKind(brief.question),
    `Published: ${researchedOn(brief.researched_at) ?? "Date not supplied"}`,
    "",
  ];

  for (const block of answerBlocks(brief.answer)) {
    if (block.kind === "heading") {
      lines.push("", block.text, "");
    } else if (block.kind === "paragraph") {
      lines.push(block.text.replace(/\\*\\*/g, ""));
    } else if (block.kind === "list") {
      for (const item of block.items) lines.push(`- ${item}`);
    } else {
      lines.push("", block.headers.join(" | "));
      lines.push("-".repeat(Math.min(120, block.headers.join(" | ").length)));
      block.rows.forEach((row, index) => {
        lines.push(`Record ${index + 1}`);
        block.headers.forEach((header, column) => {
          lines.push(`  ${header}: ${row[column] ?? "Not stated"}`);
        });
      });
      lines.push("");
    }
  }

  lines.push("", `Sources (${brief.evidence.length})`);
  for (const item of brief.evidence) {
    lines.push(
      "",
      `[${item.n}] ${item.title}`,
      [item.source, item.date, item.kind?.replace(/_/g, " ")].filter(Boolean).join(" | "),
    );
    if (item.url) lines.push(item.url);
    if (item.text && item.text !== item.title) lines.push(item.text);
  }

  if (brief.limitations?.length) {
    lines.push("", "Coverage and research limitations");
    for (const limitation of brief.limitations) lines.push(`- ${limitation}`);
  }

  lines.push("", "Prepared by Deal Intelligence.", "This is a public, source-linked research brief. Verify material claims against the cited original sources.");
  return lines.join("\\n");
}

export async function GET(_request: Request, { params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  if (!/^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i.test(id)) {
    return new Response("Shared research not found.", { status: 404, headers: { "Content-Type": "text/plain; charset=utf-8" } });
  }

  try {
    const response = await fetch(apiUrl(`/api/shared-research/${encodeURIComponent(id)}`), {
      headers: apiHeaders(),
      next: { revalidate: 300 },
    });
    if (response.status === 404) {
      return new Response("Shared research not found or its link has expired.", {
        status: 404,
        headers: { "Content-Type": "text/plain; charset=utf-8", "Cache-Control": "public, max-age=60" },
      });
    }
    if (!response.ok) {
      return new Response("Shared research is temporarily unavailable.", {
        status: 503,
        headers: { "Content-Type": "text/plain; charset=utf-8", "Cache-Control": "no-store" },
      });
    }
    const brief = (await response.json()) as SharedResearch;
    return new Response(plainText(brief), {
      status: 200,
      headers: {
        "Content-Type": "text/plain; charset=utf-8",
        "Cache-Control": "public, s-maxage=300, stale-while-revalidate=60",
        "X-Content-Type-Options": "nosniff",
      },
    });
  } catch {
    return new Response("Shared research is temporarily unavailable.", {
      status: 503,
      headers: { "Content-Type": "text/plain; charset=utf-8", "Cache-Control": "no-store" },
    });
  }
}
