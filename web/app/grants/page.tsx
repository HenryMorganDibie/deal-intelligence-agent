import type { Metadata } from "next";
import Link from "next/link";
import { Container } from "../../components/primitives";
import { PublicPage } from "../../components/PublicPage";
import { ProgrammeList } from "../../components/ProgrammeList";
import { ShareButtons } from "../../components/ShareButtons";
import { loadProgrammes, summarise } from "../../lib/programmes";
import { SITE } from "../../lib/site";

/** Public and shareable: grants, accelerators and prizes for African founders, each read from the programme's own page.
 * The page is rebuilt hourly from the API, which the weekly page check and discovery jobs keep current. */
export const revalidate = 3600;

const PATH = "/grants";
const TITLE = "Grants, accelerators and prizes for African founders";
const BASE = (SITE.url ?? "https://deal-intelligence.app").replace(/\/$/, "");

export async function generateMetadata(): Promise<Metadata> {
  const data = await loadProgrammes();
  const make = data?.programmes.length ? summarise(data.programmes) : "";
  const description = make
    ? `${make}, each described from the programme's own page with a link to apply. Updated weekly, and nothing is shown that the page does not say.`
    : "Grants, accelerators, fellowships and prizes open to African founders, each described from the programme's own page with a link to apply.";
  return {
    title: `${TITLE} | Deal Intelligence`,
    description,
    alternates: { canonical: PATH },
    robots: { index: true, follow: true },
    openGraph: { title: TITLE, description, url: PATH, type: "website", siteName: "Deal Intelligence" },
    twitter: { card: "summary_large_image", title: TITLE, description },
  };
}

export default async function GrantsPage() {
  const data = await loadProgrammes();
  const programmes = data?.programmes ?? [];
  const shareText = programmes.length
    ? `${programmes.length} grants, accelerators and prizes for African founders, each read from the programme's own page.`
    : `${TITLE}, each read from the programme's own page.`;
  return (
    <PublicPage>
      <Container className="max-w-5xl py-10 lg:py-14">
        <header className="mb-6">
          <p className="eyebrow">Funding beyond equity rounds</p>
          <h1 className="h2 mt-3 text-[1.875rem] sm:text-[2.25rem]">{TITLE}</h1>
          <p className="mt-3 max-w-3xl text-[0.9375rem] leading-relaxed text-[color:var(--muted)]">
            Each entry is described from the programme&apos;s own pages, with the wording copied from them. Deadlines and whether a
            call is open are not recorded because they change, so check the programme&apos;s page before you apply.
          </p>
          <div className="mt-5">
            <ShareButtons title={TITLE} text={shareText} url={`${BASE}${PATH}`} />
          </div>
        </header>
        {!programmes.length && (
          <p className="panel p-4 text-sm text-[color:var(--muted)]" role="status">
            The programmes could not be loaded just now. Try again in a few minutes.
          </p>
        )}
        {programmes.length > 0 && (
          <>
            <p className="mb-4 text-xs leading-relaxed text-[color:var(--muted)]">
              {data?.note} Entries marked as read or updated automatically were taken from the official page by the weekly job and were
              not reviewed by a person. This is a growing list, not every programme.{" "}
              Looking for investors instead? <Link href="/deals" className="text-verified hover:underline">See reported deals</Link>.
            </p>
            <ProgrammeList programmes={programmes} />
          </>
        )}
        <div className="mt-8 border-t hairline pt-5">
          <ShareButtons title={TITLE} text={shareText} url={`${BASE}${PATH}`} />
        </div>
      </Container>
    </PublicPage>
  );
}
