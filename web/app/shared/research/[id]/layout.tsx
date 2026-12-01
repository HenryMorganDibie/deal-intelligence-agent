import type { Metadata } from "next";
import { PublicPage } from "../../../../components/PublicPage";
import { apiHeaders, apiUrl } from "../../../../lib/api-base";
import { briefKind, briefSummary, briefTitle, type SharedResearch } from "../../../../lib/shared-research";
import { SITE } from "../../../../lib/site";

type Props = { params: Promise<{ id: string }>; children: React.ReactNode };

const GENERIC: Metadata = {
  title: "Shared research | Deal Intelligence",
  description: "A source-linked research brief on African markets, shared from Deal Intelligence.",
  robots: { index: false, follow: false },
};

/** Link previews (WhatsApp, X, LinkedIn, Slack) show what the brief is about, not a generic title. */
export async function generateMetadata({ params }: Omit<Props, "children">): Promise<Metadata> {
  const { id } = await params;
  let brief: SharedResearch | null = null;
  try {
    const r = await fetch(apiUrl(`/api/shared-research/${encodeURIComponent(id)}`),
      { headers: apiHeaders(), next: { revalidate: 3600 } });
    if (r.ok) brief = (await r.json()) as SharedResearch;
  } catch {
    brief = null;
  }
  if (!brief?.question) return GENERIC;
  const title = `${briefTitle(brief.question)}: ${briefKind(brief.question).toLowerCase()} | Deal Intelligence`;
  const description = briefSummary(brief.answer) || (GENERIC.description as string);
  const base = SITE.url?.replace(/\/$/, "") ?? "";
  const url = `${base}/shared/research/${encodeURIComponent(id)}`;
  return {
    title, description, robots: { index: false, follow: false },
    openGraph: { title, description, url, type: "article", siteName: "Deal Intelligence" },
    twitter: { card: "summary", title, description },
  };
}

export default function SharedResearchLayout({ children }: Props) {
  return <PublicPage>{children}</PublicPage>;
}
