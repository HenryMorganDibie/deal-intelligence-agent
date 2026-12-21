/**
 * Dated pilot sample for "The last-mile proof gap". The entries are the four
 * Nigerian records in the 18 December 2026 Deal Intelligence evidence snapshot
 * that describe SME, export-SME or broader business lending.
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
    useOfProceeds:
      "A $102M package of four instruments: a $50M line of credit for eligible businesses (at least 30%, about $15M, reserved for women-owned, women-led and youth-owned enterprises), a $20M sustainable loan for green and social investments, a $2M concessional agricultural microlending loan, and a $30M trade finance guarantee. The article says the initiative targets SMEs, women and youth-owned businesses, and farmers",
    evidence: "Approved, not described as signed; facilities not yet operational; no drawdown or onward lending reported. One reported instrument, $30M, is a guarantee and not funding",
    outlets: 5,
    article: "https://www.nigeriastartupact.ng/sterling-bank-secures-102-million-for-nigerian-business-owners-see-who-can-benefit/",
  },
  {
    id: "c718e032ad9813d3",
    announced: "2026-11-11",
    channel: "Development Bank of Nigeria",
    capitalProvider: "Afreximbank",
    usdM: 75,
    useOfProceeds:
      "Financing for eligible SMEs, including creative-economy businesses, routed through DBN's partner financial institutions for working capital, asset acquisition, pre-export, post-export and supply chain activities",
    evidence: "Reported as secured; no signing details, amounts per partner institution or drawdown reported",
    outlets: 5,
    article: "https://businesspost.ng/economy/creative-economy-dbn-gets-75m-afreximbank-loan-for-eligible-nigerian-smes/",
  },
  {
    id: "c20a3342cea0d079",
    announced: "2026-11-05",
    channel: "Bank of Industry and Sterling Bank",
    capitalProvider: "AFD Group (AFD and its private sector arm Proparco)",
    usdM: 60,
    useOfProceeds:
      "Two loans of $30M each. Bank of Industry: businesses in the cultural and creative industries. Sterling Bank, from Proparco: renewable energy projects and SMEs in agriculture, among other areas",
    evidence: "Signed during a Lagos visit; no tenor, disbursement schedule or onward lending reported. The article does not make clear which AFD Group entity contracted the Sterling loan",
    outlets: 2,
    article: "https://nairametrics.com/2026/11/05/afd-signs-60-million-loan-deals-with-boi-sterling-bank-to-support-nigerian-businesses/",
  },
  {
    id: "8b7b8e5cbac5c3e0",
    announced: "2026-11-07",
    channel: "Nigerian Export-Import Bank",
    capitalProvider: "Afreximbank",
    usdM: 30,
    useOfProceeds: "Improving access to funding for export-oriented SMEs: a $20M revolving working capital facility and a $10M medium-to-long-term loan",
    evidence: "Approved and signed at a ceremony in Lagos; SME outcomes are projections in the article; no drawdown or onward lending reported",
    outlets: 10,
    article: "https://www.thisdaylive.com/2026/11/08/nexim-secures-30m-afreximbank-facility-to-finance-export-oriented-smes/",
  },
];

export const GUARANTEE_USD_M = 30;
export const WOMEN_YOUTH_RESERVED_USD_M = 15;
export const SME_TARGETED_ANNOUNCEMENT_USD_M = 207;

export const INCLUSION_CAPITAL_TOTAL_USD_M = INCLUSION_CAPITAL_ROWS.reduce((sum, row) => sum + row.usdM, 0);
