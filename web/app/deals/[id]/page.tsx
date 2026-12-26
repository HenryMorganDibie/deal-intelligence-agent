import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import { PublicPage } from "../../../components/PublicPage";
import { PublicDealCta } from "../../../components/PublicDealCta";
import { Container } from "../../../components/primitives";
import { Stat, usd, words } from "../../../components/app/ui";
import { apiHeaders, apiUrl } from "../../../lib/api-base";
import { distinctSources, type Deal, type FieldAccuracy, type Verification } from "../../../lib/market";
import { sourceHeadline, truncate } from "../../../lib/source-headline";
import { VerificationPanel } from "../../../components/app/Verification";

/**
 * Public, read-only view of one deal: the facts and their sources, readable without an account, so links shared
 * on LinkedIn or X open to the deal instead of a sign-in form, and search engines can index it. Comparables,
 * investor histories and alerts stay in the app behind sign-in.
 */
// A published deal rarely changes. Crawlers walk thousands of these pages, and each render runs a function here and
// another in the API, so a page is rebuilt at most every six hours (a correction shows within that time).
export const revalidate = 21600;

type DealResponse = { deal: Deal; parties: { name: string; role: string; evidence?: { sentence: string; url: string | null } }[]; verification?: Verification; field_accuracy?: FieldAccuracy | null };

function hostOf(u: string): string {
  try {
    return new URL(u).hostname.replace(/^www\./, "");
  } catch {
    return "source";
  }
}

async function load(id: string): Promise<DealResponse | null> {
  try {
    const r = await fetch(apiUrl(`/api/deals/${encodeURIComponent(id)}?comparables=false`), { headers: apiHeaders(), next: { revalidate: 21600 } });
    return r.ok ? ((await r.json()) as DealResponse) : null;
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

/** One plain sentence, from the stored fields only. */
function sentence(d: Deal): string {
  const amount = d.amount_usd ? usd(d.amount_usd) : null;
  const who = d.investors.slice(0, 3).join(", ");
  switch (d.deal_type) {
    case "equity_funding":
      return `${d.target} raised ${amount ?? "new funding"}${d.round ? ` (${words(d.round)})` : ""}${who ? ` from ${who}` : ""}.`;
    case "debt_financing":
      return `${d.target} secured ${amount ? `${amount} in ` : ""}debt financing${who ? ` from ${who}` : ""}.`;
    case "acquisition": {
      // Only a completed deal is described as done; an announced one is not yet an acquisition.
      const done = d.stage === "completed";
      const verb = done ? "acquired" : d.stage === "rumoured" ? "was reported to be pursuing" : "agreed to acquire";
      return `${d.buyer ?? "A buyer"} ${verb} ${d.stake_pct && d.stake_pct < 100 ? `a ${d.stake_pct}% stake in ` : ""}${d.target}${amount ? ` for ${amount}` : ""}.`;
    }
    case "exit": {
      const done = d.stage === "completed";
      const verb = done ? "sold" : d.stage === "rumoured" ? "was reported to be selling" : "agreed to sell";
      return `${d.seller ?? "A seller"} ${verb} its stake in ${d.target}${d.buyer ? ` to ${d.buyer}` : ""}${amount ? ` for ${amount}` : ""}.`;
    }
    default:
      return d.headline;
  }
}

export async function generateMetadata(props: { params: Promise<{ id: string }> }): Promise<Metadata> {
  const params = await props.params;
  const data = await load(params.id);
  if (!data) return { title: "Deal not found | Deal Intelligence", robots: { index: false } };
  const d = data.deal;
  const where = country(d.country);
  const title = `${d.target ?? d.headline}${d.amount_usd ? `: ${usd(d.amount_usd)}` : ""} ${words(d.deal_type).toLowerCase()} | Deal Intelligence`;
  const reported = sourceHeadline(d.sources);
  const description = reported
    ? `${sentence(d)}${where ? ` ${where}.` : ""} ${reported.publisher ?? "Source"}: “${truncate(reported.title, 120)}”${reported.more ? ` and ${reported.more} more` : ""}.`
    : `${sentence(d)}${where ? ` ${where}.` : ""} Reported ${d.announced ?? ""}, with ${d.sources.length} source${d.sources.length === 1 ? "" : "s"}.`;
  const image = `/deals/${d.id}/opengraph-image`;
  return {
    title,
    description,
    alternates: { canonical: `/deals/${d.id}` },
    openGraph: {
      title,
      description,
      type: "article",
      url: `/deals/${d.id}`,
      siteName: "Deal Intelligence",
      images: [{ url: image, width: 1200, height: 630, alt: `Deal Intelligence: ${d.target ?? d.headline}` }],
    },
    twitter: { card: "summary_large_image", title, description },
  };
}

export default async function PublicDealPage(props: { params: Promise<{ id: string }> }) {
  const params = await props.params;
  const data = await load(params.id);
  if (!data) notFound();
  const { deal: d, parties, verification: v, field_accuracy } = data;
  const where = country(d.country);
  const tier = v?.tier ?? d.verification ?? ((d.independent_stories ?? 0) >= 2 ? "corroborated" : "single source");
  const stories = v?.independent_stories ?? d.independent_stories;
  const sources = distinctSources(d.sources).sort((a, b) => (a.date ?? "").localeCompare(b.date ?? ""));
  return (
    <PublicPage>
      <Container className="max-w-4xl pb-20 pt-28 sm:pt-32">
        <p className="eyebrow">
          {words(d.deal_type)}
          {where ? ` · ${where}` : ""}
          {d.sector ? ` · ${words(d.sector)}` : ""}
        </p>
        <h1 className="h2 mt-3">{d.target ?? d.headline}</h1>
        <p className="lede mt-4 max-w-2xl">{sentence(d)}</p>
        {d.sector_basis ? (
          <p className="mt-2 max-w-2xl text-xs text-[color:var(--muted)]">
            Sector: {d.sector_basis}. No source states it, so treat it as an editorial label.
          </p>
        ) : null}
        {d.stage_note ? (
          <p className="mt-4 max-w-2xl text-[0.9375rem] text-[color:var(--muted)]">
            <span className="eyebrow mr-2">Status</span>
            {d.stage_note}
          </p>
        ) : null}

        <div className="mt-8 grid gap-3 sm:grid-cols-4">
          <Stat label="Amount" value={usd(d.amount_usd)} note={d.amount && d.currency && d.currency !== "USD" ? `${d.amount.toLocaleString()} ${d.currency}` : undefined} />
          <Stat label="Round or stake" value={d.round ? words(d.round) : d.stake_pct ? `${d.stake_pct}%` : "n/a"} />
          <Stat label="First reported" value={d.announced ?? "n/a"} />
          <Stat
            label="Verification"
            value={tier === "official" ? "Official host match" : tier === "corroborated" ? "Corroborated" : "Single source"}
            note={tier === "official" ? "The URL host is on the official-source registry; page contents are not independently verified"
              : tier === "corroborated" ? `${stories ?? "Several"} independent reports`
              : "One report so far; treat figures with care"}
          />
        </div>

        {parties.length > 0 && (
          <>
            <h2 className="eyebrow mt-10">Parties</h2>
            <ul className="mt-3 space-y-3">
              {parties.map((p) => (
                <li key={p.name + p.role} className="text-[0.875rem]">
                  <span className="inline-flex rounded-full border hairline px-3 py-1.5 text-[0.8125rem]">
                    {p.name} <span className="ml-2 text-[color:var(--dim)]">{p.role}</span>
                  </span>
                  {p.evidence ? (
                    <p className="mt-1.5 max-w-2xl text-[color:var(--muted)]">
                      &ldquo;{p.evidence.sentence}&rdquo;
                      {p.evidence.url ? (
                        <>
                          {" "}
                          <a href={p.evidence.url} target="_blank" rel="noopener noreferrer nofollow" className="text-[color:var(--dim)] hover:underline">
                            {hostOf(p.evidence.url)}
                          </a>
                        </>
                      ) : null}
                    </p>
                  ) : null}
                </li>
              ))}
            </ul>
          </>
        )}

        {v ? <VerificationPanel v={v} accuracy={field_accuracy ?? null} /> : (
          <>
            <h2 className="eyebrow mt-10">Sources ({sources.length})</h2>
            <ul id="sources" className="mt-3 space-y-2 text-[0.875rem]">
              {sources.map((s, i) => (
                <li key={i}>
                  <a href={s.url} target="_blank" rel="noopener noreferrer nofollow" className="hover:underline">
                    {s.title || s.publisher || "Source"}
                  </a>
                  <span className="text-[color:var(--dim)]">
                    {" "}
                    · {s.publisher || "Publisher n/a"}
                    {s.date ? ` · ${s.date}` : ""}
                  </span>
                </li>
              ))}
            </ul>
          </>
        )}

        <div className="panel mt-12 p-6">
          <p className="font-display text-lg font-semibold tracking-tight">See the full picture</p>
          <p className="mt-2 max-w-2xl text-[0.9375rem] text-[color:var(--muted)]">
            Comparable deals and valuations, every investor&apos;s track record, the company&apos;s history and alerts when
            something changes, across all 54 African countries. Free to start.
          </p>
          <PublicDealCta id={d.id} />
        </div>
        <p className="mt-6 text-[0.75rem] text-[color:var(--dim)]">
          Built from public reports. Figures are as reported and may be revised; report a correction to info@deal-intelligence.app.
        </p>
      </Container>
    </PublicPage>
  );
}
