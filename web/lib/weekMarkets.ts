// The exchanges that have a week in review. Add an entry here once the backend serves that exchange
// (src/engines/ngx_week.py MARKETS, the route pattern in src/hosted_market.py and the market_week_data RPC);
// the week page, its selector, its URL check and the homepage "New" line all follow this list.
export type WeekMarket = "ngx" | "nse" | "jse" | "egx" | "bvc" | "brvm" | "bvmt" | "sem" | "gse";

export const WEEK_MARKET_LIST: { key: WeekMarket; label: string; short: string }[] = [
  { key: "ngx", label: "Nigeria (NGX)", short: "NGX" },
  { key: "nse", label: "Kenya (NSE)", short: "NSE" },
  { key: "jse", label: "South Africa (JSE)", short: "JSE" },
  { key: "egx", label: "Egypt (EGX)", short: "EGX" },
  { key: "bvc", label: "Morocco (BVC)", short: "BVC" },
  { key: "brvm", label: "West Africa (BRVM)", short: "BRVM" },
  { key: "bvmt", label: "Tunisia (BVMT)", short: "BVMT" },
  { key: "sem", label: "Mauritius (SEM)", short: "SEM" },
  { key: "gse", label: "Ghana (GSE)", short: "GSE" },
];

export const isWeekMarket = (v: string | null): v is WeekMarket => WEEK_MARKET_LIST.some((m) => m.key === v);

export function weekCoverageText(): string {
  const names = WEEK_MARKET_LIST.map((m) => m.short);
  if (names.length === 1) return `Week in review for the ${names[0]}`;
  if (names.length <= 3) return `Week in review for the ${names.slice(0, -1).join(", ")} and ${names[names.length - 1]}`;
  return `Week in review for ${names.length} African exchanges`;
}
