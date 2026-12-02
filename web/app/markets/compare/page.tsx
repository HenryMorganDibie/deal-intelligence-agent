import type { Metadata } from "next";
import { PublicPage } from "../../../components/PublicPage";
import CompareCompanies, { type Row } from "../../app/markets/compare/page";
import { decodeEntries, encodeEntries, type EntryRef, type CompareProfile, type DirectoryFacts } from "../../../lib/compare";
import type { Directory, DirectoryRow } from "../../../lib/markets-data";
import { API_CONFIGURED, apiUrl, apiHeaders } from "../../../lib/api-base";
import { SITE } from "../../../lib/site";

type Props = { searchParams: Promise<{ c?: string | string[] }> };

const PUBLIC_PREVIEW_REFS: EntryRef[] = [
  { name: "Guaranty Trust Holding Company Plc", exchange: "ngx", symbol: "GTCO" },
  { name: "First HoldCo Plc", exchange: "ngx", symbol: "FIRSTHOLDCO" },
  { name: "Zenith Bank Plc", exchange: "ngx", symbol: "ZENITHBANK" },
];

const sameRef = (a: EntryRef, b: EntryRef) => (a.exchange && a.symbol
  ? a.exchange === b.exchange && a.symbol === b.symbol
  : !b.symbol && a.name.trim().toLowerCase() === b.name.trim().toLowerCase());

function refOf(r: DirectoryRow): EntryRef {
  return r.kind === "listed" && r.exchange && r.symbol
    ? { name: r.name, exchange: r.exchange, symbol: r.symbol, country: r.country }
    : { name: r.name, country: r.country };
}

function factsOf(r: DirectoryRow): DirectoryFacts {
  return { kind: r.kind, exchange: r.exchange, exchange_name: r.exchange_name, symbol: r.symbol, sector: r.sector,
    chg_1d: r.chg_1d, ytd_usd: r.ytd_usd, mcap_usd: r.mcap_usd, pe: r.pe, deal_count: r.deal_count,
    equity_raised_usd: r.equity_raised_usd, debt_raised_usd: r.debt_raised_usd, last_round: r.last_round,
    last_deal_date: r.last_deal_date, valuation_usd: r.valuation_usd, valuation_date: r.valuation_date };
}

async function apiGet<T>(path: string, params: Record<string, string>): Promise<T> {
  const url = new URL(apiUrl(path));
  Object.entries(params).forEach(([key, value]) => url.searchParams.set(key, value));
  const response = await fetch(url, { headers: apiHeaders(), next: { revalidate: 300 } });
  if (!response.ok) throw new Error(`Company data request failed: ${response.status}`);
  return response.json() as Promise<T>;
}

async function loadPublicRow(ref: EntryRef): Promise<Row> {
  const params: Record<string, string> = { name: ref.name };
  if (ref.exchange && ref.symbol) Object.assign(params, { exchange: ref.exchange, symbol: ref.symbol });
  else if (ref.country) params.country = ref.country;

  const [profile, directory] = await Promise.all([
    apiGet<CompareProfile>("/api/companies/profile", params),
    apiGet<Directory>("/api/companies/directory", { q: ref.name, limit: "10" }).catch(() => null),
  ]);
  const match = directory?.rows.find((row) => sameRef(ref, refOf(row)));
  return { ref, profile, facts: match ? factsOf(match) : null };
}

async function loadInitialRows(refs: EntryRef[]): Promise<Row[] | undefined> {
  if (!API_CONFIGURED) return undefined;
  const results = await Promise.allSettled(refs.map(loadPublicRow));
  const rows = results.flatMap((result) => result.status === "fulfilled" ? [result.value] : []);
  return rows.length ? rows : undefined;
}

export async function generateMetadata({ searchParams }: Props): Promise<Metadata> {
  const params = await searchParams;
  const raw = Array.isArray(params.c) ? params.c[0] : params.c;
  const refs = decodeEntries(raw ?? null);
  const comparison = refs.length > 0;
  const names = refs.map((r) => r.name);
  const title = comparison
    ? `${names.slice(0, 2).join(" vs ")}${names.length > 2 ? ` + ${names.length - 2} more` : ""} | Deal Intelligence`
    : "Compare companies | Deal Intelligence";
  const description = comparison
    ? `Compare ${names.join(", ")} using sourced financial statements, market prices and valuation metrics on Deal Intelligence.`
    : "Compare listed and private companies using sourced financial statements, market prices and valuation metrics.";
  const canonical = comparison ? `/markets/compare?c=${encodeURIComponent(encodeEntries(refs))}` : "/markets/compare";
  const image = comparison
    ? `/markets/compare/og?c=${encodeURIComponent(encodeEntries(refs))}`
    : "/markets/compare/og";
  const base = SITE.url?.replace(/\/$/, "") ?? "";
  const absolute = (path: string) => base ? `${base}${path}` : path;

  return {
    title, description, alternates: { canonical },
    openGraph: { title, description, url: absolute(canonical), type: "website", siteName: "Deal Intelligence",
      images: [{ url: absolute(image), width: 1200, height: 630, alt: comparison ? title : "Compare companies on Deal Intelligence" }] },
    twitter: { card: "summary_large_image", title, description, images: [absolute(image)] },
  };
}

export const revalidate = 300;

export default async function PublicMarketsComparePage({ searchParams }: Props) {
  const params = await searchParams;
  const raw = Array.isArray(params.c) ? params.c[0] : params.c;
  const sharedRefs = decodeEntries(raw ?? null);
  const refs = sharedRefs.length ? sharedRefs : PUBLIC_PREVIEW_REFS;
  const initialRows = await loadInitialRows(refs);

  return (
    <PublicPage>
      <div className="pt-16 lg:pt-20">
        <CompareCompanies publicPreview initialRows={initialRows} />
      </div>
    </PublicPage>
  );
}
