import { connection } from "next/server";
import type { Metadata } from "next";
import Link from "next/link";
import { PublicPage } from "../../components/PublicPage";
import { Container } from "../../components/primitives";
import { usd, words } from "../../components/app/ui";
import { apiHeaders, apiUrl } from "../../lib/api-base";
import { dealLine } from "../../lib/deal-line";
import type { Deal } from "../../lib/market";

/**
 * The latest deals, public: what a link in a roundup post opens to, readable without an account, with each deal
 * linking to its own public page. Search, filters, investors and alerts stay in the app.
 */
export const revalidate = 1800;

export const metadata: Metadata = {
  title: "Latest African deals | Deal Intelligence",
  description: "The newest private-market deals across Africa: funding rounds, debt, acquisitions, exits and fund closes, each with its sources.",
  alternates: { canonical: "/deals" },
  openGraph: { title: "Latest African deals", url: "/deals", type: "website", siteName: "Deal Intelligence",
    description: "The newest private-market deals across Africa: funding rounds, debt, acquisitions, exits and fund closes, each with its sources." },
  twitter: { card: "summary_large_image", title: "Latest African deals",
    description: "The newest private-market deals across Africa: funding rounds, debt, acquisitions, exits and fund closes, each with its sources." },
};

async function latest(): Promise<Deal[]> {
  try {
    const r = await fetch(apiUrl("/api/deals?limit=60&sort_by=newest"), { headers: apiHeaders(), next: { revalidate } });
    return r.ok ? (((await r.json()) as { deals?: Deal[] }).deals ?? []) : [];
  } catch {
    return [];
  }
}

function country(code: string | null): string | null {
  if (!code) return null;
  if (code === "CD") return "DR Congo";
  if (code === "CG") return "Republic of the Congo";
  try {
    return new Intl.DisplayNames(["en"], { type: "region" }).of(code) ?? code;
  } catch {
    return code;
  }
}

export default async function LatestDeals() {
  await connection();
  const deals = (await latest()).filter((d) => d.target);
  return (
    <PublicPage>
      <Container className="max-w-4xl pb-16 pt-28">
        <p className="eyebrow">Deals</p>
        <h1 className="h2 mt-3 text-[2rem] sm:text-[2.5rem]">Latest African deals</h1>
        <p className="mt-4 text-[1rem] leading-relaxed text-[color:var(--muted)]">
          Funding rounds, debt, acquisitions, exits and fund closes across all 54 countries, newest first. Each links to its sources.
        </p>
        <div className="mt-5 flex flex-wrap items-center gap-3 rounded-xl border hairline px-4 py-3 text-sm">
          <span className="text-[color:var(--muted)]">This is the public list. Search, filters, briefs, alerts and the rest of the app open after you sign in.</span>
          <Link href="/account?next=%2Fdeals" className="btn btn-primary h-9 px-3.5 text-sm">Open the app</Link>
        </div>
        <ul className="mt-8 divide-y divide-white/[0.06] border-y hairline">
          {deals.map((d) => (
            <li key={d.id}>
              <Link href={`/deals/${d.id}`} className="flex items-baseline justify-between gap-4 py-4 hover:bg-white/[0.02]">
                <span>
                  <span className="font-medium">{d.target}</span>{" "}
                  <span className="text-[color:var(--muted)]">{dealLine(d, usd)}</span>
                  <span className="block text-xs text-[color:var(--dim)]">
                    {[words(d.deal_type), country(d.country), d.announced].filter(Boolean).join(" · ")}
                  </span>
                </span>
                {d.amount_usd ? <span className="shrink-0 font-display text-lg">{usd(d.amount_usd)}</span> : null}
              </Link>
            </li>
          ))}
        </ul>
        <p className="mt-8 text-sm text-[color:var(--muted)]">
          Search every deal, follow investors and set alerts in the app.{" "}
          <Link href="/account?next=%2Fdeals" className="text-verified hover:underline">Open the deal database</Link>
        </p>
      </Container>
    </PublicPage>
  );
}
