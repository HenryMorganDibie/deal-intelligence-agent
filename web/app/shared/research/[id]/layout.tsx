import type { Metadata } from "next";
import { PublicPage } from "../../../../components/PublicPage";
import { apiHeaders, apiUrl } from "../../../../lib/api-base";
import { briefEdition, briefKind, briefSummary, briefTitle, socialSummary, type SharedResearch } from "../../../../lib/shared-research";
import { SITE } from "../../../../lib/site";

type Props = { params: Promise<{ id: string }>; children: React.ReactNode };

const GENERIC: Metadata = {
  title: "Shared research | Deal Intelligence",
  description: "A source-linked research brief on African markets, shared from Deal Intelligence.",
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
  const edition = briefEdition(brief.answer);
  const name = briefTitle(brief.question);
  const title = edition
    ? `${name}, ${edition.edition.toLowerCase()} | Deal Intelligence`
    : `${name}: ${briefKind(brief.question).toLowerCase()} | Deal Intelligence`;
  const description = socialSummary(brief.answer) || briefSummary(brief.answer) || (GENERIC.description as string);
  const base = SITE.url?.replace(/\/$/, "") ?? "";
  const url = `${base}/shared/research/${encodeURIComponent(id)}`;
  // An explicit absolute image: every crawler (X, LinkedIn, WhatsApp, Telegram, Slack, TikTok, iMessage) reads these tags.
  const image = { url: `${url}/opengraph-image`, width: 1200, height: 630, type: "image/png", alt: name };
  return {
    title, description,
    alternates: { canonical: url },
    openGraph: { title, description, url, type: "article", siteName: "Deal Intelligence", locale: "en_GB", images: [image] },
    twitter: { card: "summary_large_image", title, description, images: [image.url] },
  };
}

export default function SharedResearchLayout({ children }: Props) {
  return <PublicPage>{children}</PublicPage>;
}
