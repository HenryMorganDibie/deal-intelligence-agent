/**
 * Dated pilot sample for "The last-mile proof gap". The entries are the four
 * Nigerian records in the 18 December 2026 Deal Intelligence evidence snapshot
 * that describe SME, export-SME or broader business-support lending.
 */
export type InclusionCapitalRow = {
  id: string;
  announced: string;
  channel: string;
  capitalProvider: string;
  usdM: number;
  useOfProceeds: string;
  evidence: string;
  outlets: number;
  article: string;
};

export const INCLUSION_CAPITAL_ROWS: InclusionCapitalRow[] = [
  {
    id: "6dc750c5af498a7f",
    announced: "2026-11-17",
    channel: "Sterling Bank",
    capitalProvider: "African Development Bank",
    usdM: 102,
    useOfProceeds: "On-lending line for SMEs",
    evidence: "Signed; downstream disbursements and end-borrower reach not reported",
    outlets: 5,
    article: "https://www.nigeriastartupact.ng/sterling-bank-secures-102-million-for-nigerian-business-owners-see-who-can-benefit/",
  },
  {
    id: "c718e032ad9813d3",
    announced: "2026-11-11",
    channel: "Development Bank of Nigeria",
    capitalProvider: "Afreximbank",
    usdM: 75,
    useOfProceeds: "On-lending facility for SMEs",
    evidence: "Signed; downstream disbursements and end-borrower reach not reported",
    outlets: 5,
    article: "https://businesspost.ng/economy/creative-economy-dbn-gets-75m-afreximbank-loan-for-eligible-nigerian-smes/",
  },
  {
    id: "c20a3342cea0d079",
    announced: "2026-11-05",
    channel: "Bank of Industry and Sterling Bank",
    capitalProvider: "Agence Française de Développement",
    usdM: 60,
    useOfProceeds: "Business support; the source combines two loans and does not allocate amounts by bank",
    evidence: "Signed; SME eligibility, allocation by bank and downstream disbursements not reported",
    outlets: 2,
    article: "https://nairametrics.com/2026/11/05/afd-signs-60-million-loan-deals-with-boi-sterling-bank-to-support-nigerian-businesses/",
  },
  {
    id: "8b7b8e5cbac5c3e0",
    announced: "2026-11-07",
    channel: "Nigerian Export-Import Bank",
    capitalProvider: "Afreximbank",
    usdM: 30,
    useOfProceeds: "Financing for export-oriented SMEs",
    evidence: "Signed; downstream disbursements and end-borrower reach not reported",
    outlets: 10,
    article: "https://www.thisdaylive.com/2026/11/08/nexim-secures-30m-afreximbank-facility-to-finance-export-oriented-smes/",
  },
];

export const INCLUSION_CAPITAL_TOTAL_USD_M = INCLUSION_CAPITAL_ROWS.reduce((sum, row) => sum + row.usdM, 0);
export const EXPLICIT_SME_CAPITAL_USD_M = INCLUSION_CAPITAL_ROWS
  .filter((row) => /SME/i.test(row.useOfProceeds))
  .reduce((sum, row) => sum + row.usdM, 0);
