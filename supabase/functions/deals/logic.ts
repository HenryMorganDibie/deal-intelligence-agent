export type Deal = Record<string, unknown>;

const investmentOpportunity = /\b(?:investment\s+opportunit(?:y|ies)|project\s+seeking\s+(?:an?\s+)?investors?|seeking\s+(?:a\s+)?strategic\s+investor|(?:woos|courts|seeks?|seeking|invites?|urges?|calls?\s+on)\b.{0,120}\b(?:invest(?:ment|or|ors)?|capital|funding)\b)/i;
const completedOrLegal = /\b(?:raises?|raised|secures?|secured|closes?|closed|acquires?|acquired|completes?|completed|bags?|lands?|nets?|injects?|invested|commits?|committed|backs|backed|lawsuit|suit|injunction|ruling|rules|ruled|orders?|blocks?|halts?)\b/i;
const wireSource = /\b(reuters|bloomberg|afp|apo\s+group|business\s+wire|pr\s+newswire|globe\s*newswire)\b/i;
const stopWords = new Set(["the", "and", "for", "with", "from", "that", "this", "its", "des", "les", "pour", "dans", "une", "sur"]);

export function isVisibleDeal(deal: Deal): boolean {
  return !deal.merged_into && !deal.excluded;
}

export function isInvestmentOpportunity(deal: Deal): boolean {
  if (deal.record_type === "investment_opportunity") return true;
  if (deal.record_type === "transaction") return false;
  return investmentOpportunity.test(String(deal.headline ?? "")) &&
    !completedOrLegal.test(String(deal.headline ?? ""));
}

export function normaliseName(value: unknown): string {
  if (!value) return "";
  return String(value)
    .replaceAll("’", "'")
    .normalize("NFKD")
    .replace(/[\u0300-\u036f]/g, "")
    .replace(/[^\x00-\x7F]/g, "")
    .toLowerCase()
    .replace(/\b(ltd|limited|plc|inc|sa|holdings?|group|company|corp(?:oration)?)\b\.?/g, "")
    .replace(/[^a-z0-9]+/g, " ")
    .trim();
}

function sourceTokens(title: string): Set<string> {
  const tokens = title.toLowerCase().match(/[\p{L}\p{N}]{3,}/gu) ?? [];
  return new Set(tokens.filter((token) => !stopWords.has(token)));
}

function isWireSource(source: Record<string, unknown>): boolean {
  return wireSource.test(String(source.publisher ?? "") + " " + String(source.title ?? ""));
}

export function countIndependentStories(sourcesValue: unknown): number {
  const sources = Array.isArray(sourcesValue)
    ? sourcesValue.filter((source): source is Record<string, unknown> => !!source && typeof source === "object")
    : [];
  const groups: Array<{ tokens: Set<string>; members: Record<string, unknown>[] }> = [];

  for (const source of sources) {
    const tokens = sourceTokens(String(source.title ?? ""));
    const wire = isWireSource(source);
    let joined = false;

    for (const group of groups) {
      const sameWire = wire && group.members.some(isWireSource);
      let intersection = 0;
      for (const token of tokens) if (group.tokens.has(token)) intersection++;
      const union = new Set([...tokens, ...group.tokens]).size;
      const similar = tokens.size > 0 && group.tokens.size > 0 && union > 0 && intersection / union >= 0.6;

      if (similar || sameWire) {
        for (const token of tokens) group.tokens.add(token);
        group.members.push(source);
        joined = true;
        break;
      }
    }

    if (!joined) groups.push({ tokens: new Set(tokens), members: [source] });
  }
  return groups.length;
}

function pythonInt(value: unknown, fallback = 0): number | null {
  if (value === undefined || value === null) return fallback;
  if (typeof value === "number" && Number.isInteger(value)) return value;
  if (typeof value === "string" && /^[+-]?\d+$/.test(value.trim())) return Number(value.trim());
  return null;
}

export function behaviouralInterestScores(stats: unknown): Record<string, number> {
  const scores: Record<string, number> = {};
  const rows = (stats as { top_deals?: unknown } | null)?.top_deals;
  if (!Array.isArray(rows)) return scores;

  for (const rowValue of rows) {
    if (!rowValue || typeof rowValue !== "object") continue;
    const row = rowValue as Record<string, unknown>;
    const dealId = String(row.deal_id ?? "");
    const impressions = pythonInt(row.impressions);
    const visitors = pythonInt(row.unique_impression_visitors);
    const openers = pythonInt(row.unique_openers);
    const opens = pythonInt(row.opens);
    if (impressions === null || visitors === null || openers === null || opens === null) continue;

    const safeImpressions = Math.max(0, impressions);
    const safeVisitors = Math.max(0, visitors);
    const safeOpeners = Math.max(0, openers);
    if (!dealId || safeImpressions < 5 || safeVisitors < 3 || safeOpeners < 2) continue;

    const posteriorCtr = (Math.min(safeOpeners, safeVisitors) + 1.0) / (safeVisitors + 20.0);
    scores[dealId] = Math.min(1.0, posteriorCtr / 0.20);
  }
  return scores;
}

export function rerankWithBehaviouralInterest(
  items: Deal[],
  interest: Record<string, number>,
): Deal[] {
  if (items.length < 2 || Object.keys(interest).length === 0) return items;
  const denominator = Math.max(1, items.length - 1);
  return items
    .map((item, index) => ({
      item,
      index,
      score: 0.97 * (1.0 - index / denominator) + 0.03 * (interest[String(item.id ?? "")] ?? 0),
    }))
    .sort((left, right) => right.score - left.score || left.index - right.index)
    .map(({ item }) => item);
}

export interface DealSearchOptions {
  q?: string;
  country?: string | null;
  type?: string | null;
  sector?: string | null;
  investor?: string | null;
  since?: string | null;
  until?: string | null;
  minUsd?: number | null;
  limit: number;
  offset: number;
  chronological: boolean;
  interest?: Record<string, number>;
}

export function searchDeals(rows: Deal[], options: DealSearchOptions) {
  const transactions = rows.filter((deal) => isVisibleDeal(deal) && !isInvestmentOpportunity(deal));
  const query = normaliseName(options.q ?? "");
  const queryTokens = query ? query.split(/\s+/).filter(Boolean) : [];
  const investor = options.investor ? normaliseName(options.investor) : "";

  const matching = transactions.filter((deal) => {
    if (options.country) {
      const countries = Array.isArray(deal.countries) && deal.countries.length
        ? deal.countries
        : [deal.country];
      if (!countries.some((country) => String(country ?? "").toUpperCase() === options.country)) return false;
    }
    if (options.type && deal.deal_type !== options.type) return false;
    if (options.sector && deal.sector !== options.sector) return false;
    const announced = String(deal.announced ?? "");
    if (options.since && announced < options.since) return false;
    if (options.until && (announced || "9999") > options.until) return false;
    if (options.minUsd && Number(deal.amount_usd ?? 0) < options.minUsd) return false;
    if (investor) {
      const names = [deal.buyer, ...(Array.isArray(deal.investors) ? deal.investors : [])];
      if (!names.some((name) => name && normaliseName(name).includes(investor))) return false;
    }
    if (queryTokens.length) {
      const haystack = normaliseName([
        deal.target,
        deal.buyer,
        deal.seller,
        deal.headline,
        ...(Array.isArray(deal.investors) ? deal.investors : []),
      ].filter(Boolean).join(" "));
      if (!queryTokens.every((token) => haystack.includes(token))) return false;
    }
    return true;
  });

  matching.sort((left, right) =>
    String(right.announced ?? "").localeCompare(String(left.announced ?? ""))
  );
  const ranked = options.chronological
    ? matching
    : rerankWithBehaviouralInterest(matching, options.interest ?? {});
  const page = ranked.slice(options.offset, options.offset + options.limit);
  const output: Deal[] = page.map((deal): Deal => {
    const independentStories = countIndependentStories(deal.sources);
    return {
      ...deal,
      independent_stories: independentStories,
      verification: independentStories >= 2 ? "corroborated" : "single source",
    };
  });

  return {
    total_in_database: transactions.length,
    total_matching: ranked.length,
    offset: options.offset,
    limit: options.limit,
    count: output.length,
    deals: output,
  };
}
