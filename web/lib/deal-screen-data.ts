/** Frozen figures for the deal data quality report. Counted from the Deal Intelligence database on 27 December 2026 and
 * not recomputed on page load, so the page, the PDFs and the CSV always agree. A record is live when it is neither
 * excluded nor merged into another record; excluded and merged are counted separately and add up to the total. */

export const SCREEN_DATE = "27 December 2026";

export const SCREEN_TOTAL = 6757;

export const SCREEN_OUTCOMES: { label: string; records: number }[] = [
  { label: "Live after screening (not independently audited)", records: 4603 },
  { label: "Excluded by rules or review (not merged)", records: 1481 },
  { label: "Merged into another record as a duplicate", records: 673 },
];

/** Groupings of the recorded exclusion reasons by keyword. A record falls in the first family whose words match. */
export const SCREEN_FAMILIES: { family: string; records: number; detail: string }[] = [
  { family: "No identifiable company counterparty", records: 760, detail: "The named target is a phrase, a place, an asset, a person, a figure or a sentence." },
  { family: "Not a transaction", records: 315, detail: "Spending, a grant or programme, commentary, a market total, a pledge or a fund target size." },
  { family: "Not an African deal", records: 224, detail: "No African company, investor, market or party in the report." },
  { family: "Public or sovereign finance, not a company deal", records: 112, detail: "A loan to a government, a state or a sector-level programme." },
  { family: "Other", records: 70, detail: "Reasons that fit none of the groups above." },
];

/** The most common single reasons, as recorded, with dates removed. */
export const SCREEN_REASONS: { reason: string; records: number }[] = [
  { reason: "The target is not a company (phrases)", records: 326 },
  { reason: "The target names no company (a place, a project, an asset or a sentence)", records: 315 },
  { reason: "No African market in the headline or its source", records: 83 },
  { reason: "Asset purchase, not a company transaction", records: 77 },
  { reason: "The target is not a company (people)", records: 45 },
  { reason: "No African country or market in the report", records: 37 },
  { reason: "No African company, investor or market in the transaction", records: 36 },
  { reason: "No transaction stated", records: 35 },
  { reason: "Grant, aid or programme, not a transaction", records: 28 },
  { reason: "Public or institutional finance, not a company transaction", records: 27 },
  { reason: "No African party", records: 24 },
  { reason: "Loan to a government, not a private-market deal", records: 19 },
  { reason: "A sentence, not a named party", records: 19 },
  { reason: "Capital spending, not a transaction between parties", records: 18 },
  { reason: "Fund launch or target size, not a reported capital raise or close", records: 15 },
  { reason: "A development programme for unnamed businesses", records: 13 },
];

/** Early audit of a random sample, run on 27 December 2026. 50 live and 50 excluded records (neither merged) were drawn
 * with a fixed hash seed, shuffled, and judged from the headline and extracted fields with the screening status hidden.
 * One reviewer, an AI assistant used by the team, so not independent of the system's design. Source pages were not read.
 * "Decidable" excludes the records judged unclear. Intervals are 95% Wilson intervals. */
export const AUDIT = {
  date: "27 December 2026",
  liveSample: 50, liveDeal: 36, liveNotDeal: 10, liveUnclear: 4, liveFieldsRight: 28,
  excludedSample: 50, excludedNotDeal: 34, excludedDeal: 12, excludedUnclear: 4,
  liveRate: "78.3%", liveInterval: "64.4% to 87.7%",
  wrongExclusionRate: "26.1%", wrongExclusionInterval: "15.6% to 40.3%",
  fieldsRate: "77.8%", fieldsInterval: "61.9% to 88.3%",
} as const;

/** Live records that state an amount, for the limits section. */
export const SCREEN_LIVE_WITH_AMOUNT = 2386;

export const pct = (n: number, of: number) => `${((100 * n) / of).toFixed(1)}%`;
export const num = (n: number) => n.toLocaleString("en-US");
