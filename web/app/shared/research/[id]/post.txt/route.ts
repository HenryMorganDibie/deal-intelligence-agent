import { apiHeaders, apiUrl } from "../../../../../lib/api-base";
import type { SharedResearch } from "../../../../../lib/shared-research";

export const revalidate = 300;

/** The edition's ready-to-paste LinkedIn post, as plain text. 404 when the edition has none. */
export async function GET(_req: Request, { params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  try {
    const r = await fetch(apiUrl(`/api/shared-research/${encodeURIComponent(id)}`), { headers: apiHeaders(), next: { revalidate: 300 } });
    const brief = r.ok ? ((await r.json()) as SharedResearch) : null;
    if (brief?.post_text) return new Response(brief.post_text, { headers: { "content-type": "text/plain; charset=utf-8" } });
  } catch { /* fall through */ }
  return new Response("No post text for this edition.", { status: 404, headers: { "content-type": "text/plain; charset=utf-8" } });
}
