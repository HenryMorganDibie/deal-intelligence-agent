import { connection } from "next/server";
import type { Metadata } from "next";
import Link from "next/link";
import { PublicPage } from "../../../components/PublicPage";
import { Container } from "../../../components/primitives";
import { usd, words } from "../../../components/app/ui";
import { apiHeaders, apiUrl } from "../../../lib/api-base";
import { dealLine } from "../../../lib/deal-line";
import type { Deal } from "../../../lib/market";

/**
 * A fixed list a post can link to: the six equity rounds for stablecoin payment startups that were confirmed against
 * their source articles, August 2025 to October 2026. The deals are chosen by id and read live, so a figure shown here
 * is always the record's current figure, and a record that is later excluded or removed simply drops off the page.
 */
export const revalidate = 3600;

const IDS = [
  "4506bd18775e731f", // WalaPay
  "94d89f0a6468f495", // Yellow Card
  "35e09e6862547f68", // Daya
  "5aa11f7612f8cf22", // Kulipa
  "2b9ecfc6341b62e0", // Kredete
  "5e14cbdfe0529350", // HoneyCoin
];

const TITLE = "Stablecoin payment startups: confirmed equity rounds in Africa";
const DESCRIPTION = "Six equity rounds for stablecoin payment startups in Africa since August 2025, each confirmed against its source article and linked to its sources.";

export const metadata: Metadata = {
  title: `${TITLE} | Deal Intelligence`,
  description: DESCRIPTION,
  alternates: { canonical: "/deals/stablecoins" },
  openGraph: { title: TITLE, url: "/deals/stablecoins", type: "website", siteName: "Deal Intelligence", description: DESCRIPTION },
  twitter: { card: "summary_large_image", title: TITLE, description: DESCRIPTION },
};

async function load(id: string): Promise<Deal | null> {
  try {
    const r = await fetch(apiUrl(`/api/deals/${encodeURIComponent(id)}?comparables=false`), { headers: apiHeaders(), next: { revalidate } });
    if (!r.ok) return null;
    const body = (await r.json()) as { deal?: Deal };
    return body.deal ?? null;
  } catch {
    return null;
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

export default async function StablecoinRounds() {
  await connection();
  const loaded = await Promise.all(IDS.map(load));
  const deals = loaded
    .filter((d): d is Deal => d !== null && Boolean(d.target) && d.deal_type === "equity_funding")
    .sort((a, b) => (b.announced ?? "").localeCompare(a.announced ?? ""));
  const total = deals.reduce((sum, d) => sum + (d.amount_usd ?? 0), 0);
  return (
    <PublicPage>
      <Container className="max-w-4xl pb-16 pt-28">
        <p className="eyebrow">Deals</p>
        <h1 className="h2 mt-3 text-[2rem] sm:text-[2.5rem]">Stablecoin payment startups: confirmed equity rounds</h1>
        <p className="mt-4 text-[1rem] leading-relaxed text-[color:var(--muted)]">
          {deals.length} equity rounds for stablecoin payment startups in Africa, announced between August 2025 and October 2026
          {total > 0 ? `, about ${usd(total)} in total` : ""}. Each was checked against the article it came from, and each links to its sources.
        </p>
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
        <div className="mt-8 space-y-3 text-sm text-[color:var(--muted)]">
          <p>
            How this list was chosen: equity rounds whose headlines name stablecoins, with a country and an amount, that were
            confirmed against the source article. It is not every stablecoin deal in Africa, and it leaves out regional or global
            companies that name no African country.
          </p>
          <p>
            See all recent deals on the <Link href="/deals" className="text-verified hover:underline">public list</Link>, or{" "}
            <Link href="/account?next=%2Fdeals" className="text-verified hover:underline">open the deal database</Link> to search every deal.
          </p>
        </div>
      </Container>
    </PublicPage>
  );
}
