"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { Container } from "../../../components/primitives";
import { ErrorNote, Loading, PageHeader, Pill, Stat, Table, Td, usd } from "../../../components/app/ui";
import { ApiError } from "../../../lib/api";
import { get, type CoverageRow } from "../../../lib/market";

type Matrix = {
  countries: CoverageRow[];
  summary: { countries: number; by_tier: Record<string, number>; national_news_editions: number; full_country_risk_coverage: number; with_deals: number; with_events: number };
  tiers: Record<string, string>;
  year?: number | null;
  by_year?: { year: number; deals: number; with_amount: number; value_usd: number; countries: number }[];
  history_start?: string;
};

// Below this many deals in a year, totals and medians for that year are too thin to compare.
const THIN_YEAR = 50;

export default function CoveragePage() {
  const [m, setM] = useState<Matrix | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [year, setYear] = useState<number | null>(null);        // null: every year
  const [usableOnly, setUsableOnly] = useState(false);          // hide thin years from the choices
  const [loading, setLoading] = useState(false);
  useEffect(() => {
    setLoading(true);
    get<Matrix>(year ? `/api/coverage?year=${year}` : "/api/coverage")
      .then((d) => { setM(d); setError(null); })
      .catch((err) => setError(err instanceof ApiError ? err.message : "Could not load coverage."))
      .finally(() => setLoading(false));
  }, [year]);
  const years = m?.by_year ? [...m.by_year].reverse() : [];
  const visibleYears = usableOnly ? years.filter((y) => y.deals >= THIN_YEAR || y.year === year) : years;
  const picked = years.find((y) => y.year === year) ?? null;
  return (
    <Container className="py-10 lg:py-14">
      <PageHeader eyebrow="Coverage and verification" title="What the product reads in each country, and how far it can be verified.">
        Every country gets news search in its own languages, deal and event extraction, regulator detection and country
        risk. Listing data and official filings exist only where exchanges publish them in machine-readable form; the tier
        says how a signal there can be confirmed.
      </PageHeader>
      {error && <ErrorNote message={error} />}
      {!m ? (
        <Loading />
      ) : (
        <>
          <div className="grid gap-3 sm:grid-cols-4">
            <Stat label="Countries covered" value={m.summary.countries} note={`${m.summary.national_news_editions} with a national news edition`} />
            <Stat label="Tier A / B / C" value={`${m.summary.by_tier.A ?? 0} / ${m.summary.by_tier.B ?? 0} / ${m.summary.by_tier.C ?? 0}`} />
            <Stat label="Full risk-data coverage" value={m.summary.full_country_risk_coverage} note="All seven components available" />
            <Stat label="Countries with deals" value={m.summary.with_deals} note={`${m.summary.with_events} with corporate events`} />
          </div>
          <dl className="mt-6 space-y-1 text-[0.8125rem] text-[color:var(--muted)]">
            {Object.entries(m.tiers).map(([t, d]) => (
              <div key={t} className="flex gap-2">
                <dt>
                  <Pill value={t} />
                </dt>
                <dd>{d}</dd>
              </div>
            ))}
          </dl>
          <div className="mt-8 flex flex-wrap items-center gap-2" role="group" aria-label="Filter by announcement year">
            <span className="eyebrow mr-1">Year</span>
            <button type="button" onClick={() => setYear(null)} aria-pressed={year === null}
              className={`rounded-full border px-3 py-1 text-[0.8125rem] ${year === null ? "border-verified/50 text-verified" : "hairline text-[color:var(--muted)] hover:text-[color:var(--text)]"}`}>
              All years
            </button>
            {visibleYears.map((y) => (
              <button key={y.year} type="button" onClick={() => setYear(y.year)} aria-pressed={year === y.year}
                className={`rounded-full border px-3 py-1 text-[0.8125rem] ${year === y.year ? "border-verified/50 text-verified" : "hairline text-[color:var(--muted)] hover:text-[color:var(--text)]"}`}>
                {y.year}{y.deals < THIN_YEAR ? " · thin" : ""}
              </button>
            ))}
            <label className="ml-2 flex items-center gap-2 text-[0.8125rem] text-[color:var(--muted)]">
              <input type="checkbox" checked={usableOnly} onChange={(e) => setUsableOnly(e.target.checked)} />
              Hide thin years
            </label>
          </div>
          {picked ? (
            <div className="mt-4 grid gap-3 sm:grid-cols-5" aria-live="polite">
              <Stat label={`${picked.year} deals`} value={picked.deals.toLocaleString("en-US")} />
              <Stat label="With amount" value={picked.with_amount.toLocaleString("en-US")} note={`${Math.round((picked.with_amount / Math.max(picked.deals, 1)) * 100)}% of deals`} />
              <Stat label="Disclosed value" value={picked.value_usd ? usd(picked.value_usd) : "None"} />
              <Stat label="Countries" value={picked.countries} />
              <Stat label="Depth" value={picked.deals < THIN_YEAR ? "Thin" : "Usable"} note={picked.deals < THIN_YEAR ? `fewer than ${THIN_YEAR} deals` : undefined} />
            </div>
          ) : null}
          <p className="mt-3 text-[0.75rem] text-[color:var(--dim)]" aria-live="polite">
            {loading ? "Updating…" : year ? `Country deals and events below count ${year} only.` : "Country deals and events below count every year."}
          </p>
          <div className="mt-4">
            <Table head={["Country", "Tier", "Exchange", "Prices", "Statements", "Filings", "News", "Risk data", "Deals", "Events"]} minWidth="64rem">
              {m.countries.map((c) => (
                <tr key={c.iso2}>
                  <Td>
                    <Link href={`/countries/${c.iso2}`} className="hover:underline">
                      {c.country}
                    </Link>
                  </Td>
                  <Td>
                    <Pill value={c.tier} />
                  </Td>
                  <Td className="text-[color:var(--muted)]">{c.exchange ?? "None"}</Td>
                  <Td className="text-[color:var(--muted)]">{c.prices ?? "None"}</Td>
                  <Td className="text-[color:var(--muted)]">{c.statements ?? "None"}</Td>
                  <Td className="text-[color:var(--muted)]">{c.filings ?? "None"}</Td>
                  <Td className="text-[color:var(--muted)]">
                    {c.news.national_edition ? "National" : "Language"} ({c.news.languages.join(", ")})
                  </Td>
                  <Td className="kbd">{Math.round(c.country_risk.coverage * 100)}%</Td>
                  <Td>
                    {c.deals ? <Link href={`/deals?country=${c.iso2}${year ? `&since=${year}-01-01&until=${year}-12-31` : ""}`} className="hover:underline">{c.deals}</Link> : c.deals}
                    {c.deals_with_amount != null && c.deals ? <span className="ml-1 text-[0.75rem] text-[color:var(--dim)]">({c.deals_with_amount} with amount)</span> : null}
                    {c.deal_value_usd ? <span className="block text-[0.75rem] text-[color:var(--dim)]">{usd(c.deal_value_usd)}</span> : null}
                  </Td>
                  <Td>{c.events}</Td>
                </tr>
              ))}
            </Table>
          </div>
          {m.by_year?.length ? (
            <section className="mt-10" aria-labelledby="depth-title">
              <h2 id="depth-title" className="eyebrow">
                Depth by year
              </h2>
              <p className="mt-2 max-w-3xl text-[0.8125rem] leading-relaxed text-[color:var(--muted)]">
                The deal record starts in {m.history_start?.slice(0, 4) ?? "2010"}. Earlier years come from archived news, so they
                are thinner and fewer amounts were disclosed; back-filled records are kept only when an African market and a
                transaction are both stated. Years with fewer than {THIN_YEAR} deals are marked thin: read them as indicative, not
                as market totals.
              </p>
              <div className="mt-4">
                <Table head={["Year", "Deals", "With amount", "Disclosed value", "Countries", "Depth"]} minWidth="36rem">
                  {visibleYears.map((y) => (
                    <tr key={y.year} className={y.year === year ? "bg-white/[0.04]" : undefined}>
                      <Td className="kbd">
                        <button type="button" onClick={() => setYear(y.year === year ? null : y.year)} className="underline-offset-2 hover:underline">{y.year}</button>
                      </Td>
                      <Td>
                        <Link href={`/deals?since=${y.year}-01-01&until=${y.year}-12-31`} className="hover:underline" title={`Show the ${y.deals.toLocaleString("en-US")} deal records announced in ${y.year}`}>{y.deals.toLocaleString("en-US")}</Link>
                      </Td>
                      <Td>
                        {y.with_amount.toLocaleString("en-US")}
                        <span className="ml-1 text-[0.75rem] text-[color:var(--dim)]">({Math.round((y.with_amount / Math.max(y.deals, 1)) * 100)}%)</span>
                      </Td>
                      <Td>{y.value_usd ? usd(y.value_usd) : "None"}</Td>
                      <Td>{y.countries}</Td>
                      <Td className="text-[color:var(--muted)]">{y.deals < THIN_YEAR ? "Thin" : "Usable"}</Td>
                    </tr>
                  ))}
                </Table>
              </div>
            </section>
          ) : null}
        </>
      )}
    </Container>
  );
}
