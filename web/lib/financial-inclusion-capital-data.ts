/**
 * Dated evidence register for "The last-mile proof gap", version 2.
 *
 * Ten disclosed financing commitments for SME and business lending: seven in Nigeria and three comparison cases
 * elsewhere in Africa. Each row records what the press reported, what the lender (or, where it exists, the
 * borrower) discloses itself, and the point where the public evidence trail stops.
 *
 * Trace depth:
 *   0  press announcement only, no lender or borrower statement identified
 *   1  lender or borrower statement confirms terms
 *   2  lender project page gives amounts, status and intended results
 *   3  disbursement or onward-lending figures disclosed for this facility
 *   4  end-borrower reach disclosed for this facility
 */
export type TraceDepth = 0 | 1 | 2 | 3 | 4;

export type EvidenceLink = { label: string; url: string };

export type InclusionCapitalRow = {
  id: string;
  group: "nigeria" | "comparison";
  country: string;
  reported: string;
  borrower: string;
  capitalProvider: string;
  usdM: number;
  amountNote?: string;
  useOfProceeds: string;
  status: string;
  depth: TraceDepth;
  trailStops: string;
  lender: EvidenceLink | null;
  press: EvidenceLink;
};

export const INCLUSION_CAPITAL_ROWS: InclusionCapitalRow[] = [
  {
    id: "6dc750c5af498a7f",
    group: "nigeria",
    country: "Nigeria",
    reported: "2026-11-17",
    borrower: "Sterling Bank",
    capitalProvider: "African Development Bank",
    usdM: 102,
    useOfProceeds:
      "A $102M package of four instruments: a $50M line of credit for eligible businesses (at least 30 percent, about $15M, reserved for women-owned, women-led and youth-owned enterprises), a $20M sustainable loan, a $2M concessional agricultural microlending loan and a $30M trade-finance guarantee.",
    status: "Approved, not described as signed. The facilities are not yet operational.",
    depth: 1,
    trailStops:
      "Approval and projected outputs. The AfDB expects the package to support at least 200 businesses, up to 6,000 jobs and more than 5,000 smallholder farmers. These are expectations, not results.",
    lender: {
      label: "AfDB press release, 17 Nov 2026",
      url: "https://www.afdb.org/en/news-and-events/press-releases/nigeria-afdb-provides-us102-million-through-98641",
    },
    press: {
      label: "Nigeria Startup News, 17 Nov 2026",
      url: "https://www.nigeriastartupact.ng/sterling-bank-secures-102-million-for-nigerian-business-owners-see-who-can-benefit/",
    },
  },
  {
    id: "fc2569d5141df730",
    group: "nigeria",
    country: "Nigeria",
    reported: "2026-05-17",
    borrower: "Bank of Industry",
    capitalProvider: "African Development Bank",
    usdM: 200,
    useOfProceeds:
      "A financing facility for the Bank of Industry to support SMEs in infrastructure, transportation, agro-processing, healthcare, pharmaceuticals and green sectors.",
    status: "Approved by the AfDB, announced in a statement on the AfDB website. No signing or drawdown reported.",
    depth: 1,
    trailStops: "Approval. The press report gives no disbursement information and no count of SMEs to be reached.",
    lender: null,
    press: {
      label: "ThisDay, 17 May 2026",
      url: "https://www.thisdaylive.com/2026/05/17/afdb-approves-200m-financing-facility-for-boi-to-boost-nigerian-smes/",
    },
  },
  {
    id: "c718e032ad9813d3",
    group: "nigeria",
    country: "Nigeria",
    reported: "2026-11-11",
    borrower: "Development Bank of Nigeria",
    capitalProvider: "Afreximbank",
    usdM: 75,
    useOfProceeds:
      "Financing for eligible SMEs, including creative-economy businesses, routed through DBN's participating financial institutions for working capital, asset acquisition, pre-export, post-export and supply-chain activities.",
    status: "Commitment announced after a ceremonial signing at Creative Africa Nexus Weekend, Lagos. One outlet reports it as secured.",
    depth: 1,
    trailStops:
      "The announcement and headline terms. DBN publishes lending through its 84 participating institutions in aggregate (about N1.4 trillion disbursed by December 2025), not by funder or facility.",
    lender: null,
    press: { label: "Nairametrics, 11 Nov 2026", url: "https://nairametrics.com/2026/11/11/afreximbank-commits-75-million-to-dbn-to-finance-nigerian-smes/" },
  },
  {
    id: "8b7b8e5cbac5c3e0",
    group: "nigeria",
    country: "Nigeria",
    reported: "2026-11-07",
    borrower: "Nigerian Export-Import Bank",
    capitalProvider: "Afreximbank",
    usdM: 30,
    useOfProceeds: "Improving access to funding for export-oriented SMEs: a $20M revolving working-capital facility and a $10M medium-to-long-term loan.",
    status: "Approved and formalised at a signing ceremony in Lagos. A 19 November headline appears to report the same facility.",
    depth: 1,
    trailStops: "Signed terms. No amount drawn, no onward lending and no count of SMEs. Any SME outcomes in the press are projections.",
    lender: null,
    press: {
      label: "ThisDay, 8 Nov 2026",
      url: "https://www.thisdaylive.com/2026/11/08/nexim-secures-30m-afreximbank-facility-to-finance-export-oriented-smes/",
    },
  },
  {
    id: "c20a3342cea0d079",
    group: "nigeria",
    country: "Nigeria",
    reported: "2026-10-30",
    borrower: "Bank of Industry and Sterling Bank",
    capitalProvider: "AFD Group (AFD and its private-sector arm Proparco)",
    usdM: 60,
    useOfProceeds:
      "Two loans of $30M each. Bank of Industry: businesses in the cultural and creative industries. Sterling Bank, from Proparco: renewable energy projects and SMEs in agriculture, among other areas.",
    status: "Two loan agreements signed during an AFD Group visit to Nigeria on 26 to 28 October 2026.",
    depth: 1,
    trailStops: "Signed terms in AFD's release. No AFD or Proparco project page was found for either loan, and the release states no onward-lending figures.",
    lender: {
      label: "AFD press release, 30 Oct 2026",
      url: "https://www.afd.fr/fr/commmuniques-de-presse/le-groupe-afd-renforce-son-partenariat-strategique-avec-le-nigeria-au",
    },
    press: {
      label: "Nairametrics, 5 Nov 2026",
      url: "https://nairametrics.com/2026/11/05/afd-signs-60-million-loan-deals-with-boi-sterling-bank-to-support-nigerian-businesses/",
    },
  },
  {
    id: "a7d2bd7c56fb3549",
    group: "nigeria",
    country: "Nigeria",
    reported: "2026-11-04",
    borrower: "Bank of Industry",
    capitalProvider: "International Finance Corporation",
    usdM: 50,
    amountNote: "The $50M senior loan only. IFC's package is up to $100M and also includes up to $50M as an anchor investment in a BOI bond issue, which is not counted here.",
    useOfProceeds:
      "A senior loan of up to $50M for up to seven years, with at least 25 percent of proceeds earmarked for women-owned or women-led micro, small and medium enterprises.",
    status:
      "IFC's disclosure portal records approval on 10 September 2026, signing on 14 September and investment on 25 September. Press reported a signing at a November summit, with BOI saying it would continue working with IFC towards the definitive documentation.",
    depth: 2,
    trailStops:
      "IFC's project page states terms, status, earmarks and intended impact (up to $383M of private capital to be mobilised). It shows no amount drawn, no onward lending and no count of MSMEs.",
    lender: { label: "IFC Disclosure Portal, project 48263", url: "https://disclosures.ifc.org/project-detail/SII/48263/boi-investment" },
    press: {
      label: "Premium Times, 4 Nov 2026",
      url: "https://www.premiumtimesng.com/business/business-news/922643-boi-ifc-sign-50-million-loan-to-expand-finance-for-nigerias-msmes.html",
    },
  },
  {
    id: "3564f2084d3aa321",
    group: "nigeria",
    country: "Nigeria",
    reported: "2026-06-22",
    borrower: "Wema Bank",
    capitalProvider: "EIB Global",
    usdM: 54.35,
    amountNote: "EUR 50M, converted to US dollars at the rate used in the Deal Intelligence database.",
    useOfProceeds:
      "A EUR 50M credit line for SMEs, with at least 50 percent targeting businesses owned, run, employing or primarily serving women, and at least 50 percent contributing to youth employment and entrepreneurship.",
    status: "The EIB project page lists the loan as signed on 16 October 2025, approved on 16 October 2024. The EIB press release and press coverage followed on 22 June 2026, which it describes as the first transaction between EIB Global and Wema.",
    depth: 2,
    trailStops:
      "The EIB project page states the amount, status and allocation targets. It gives no quantified results, no amount disbursed and no count of SMEs.",
    lender: { label: "EIB project 20220605", url: "https://www.eib.org/en/projects/pipelines/all/20220605" },
    press: {
      label: "EIB press release, 22 Jun 2026",
      url: "https://www.eib.org/en/press/all/2026-216-eib-global-and-wema-bank-sign-eur50-million-sme-youth-gender-focused-investment-agreement",
    },
  },
  {
    id: "82ff91f086ea9071",
    group: "comparison",
    country: "South Africa",
    reported: "2026-07-31",
    borrower: "Standard Bank Group",
    capitalProvider: "African Development Bank",
    usdM: 332,
    amountNote: "ZAR 5.4 billion. This is an AfDB investment in a bank-issued security, not a loan.",
    useOfProceeds:
      "An AfDB investment in a security issued by Standard Bank as a social bond listed on the Johannesburg Stock Exchange. Standard Bank commits the full amount to SMEs, including women-led businesses.",
    status: "Issued and listed. Both Standard Bank and the AfDB published releases on 31 July 2026.",
    depth: 1,
    trailStops:
      "For the 2026 issue: the issuance and the commitment to lend the full amount to SMEs. The same releases report that a 2024 predecessor facility was fully used by December 2025, supporting 5,425 SMEs against a target of 4,000. That is the only end-borrower figure in the sample, and it is a claim by the parties themselves.",
    lender: {
      label: "Standard Bank Group press release, 31 Jul 2026",
      url: "https://www.standardbank.com/sbg/standard-bank-group/newsroom/press-releases/a-usd-332-million-deal-with-african-development-bank-for-smes",
    },
    press: {
      label: "Standard Bank Group press release, 31 Jul 2026",
      url: "https://www.standardbank.com/sbg/standard-bank-group/newsroom/press-releases/a-usd-332-million-deal-with-african-development-bank-for-smes",
    },
  },
  {
    id: "5516d60ef03f85a9",
    group: "comparison",
    country: "Ghana",
    reported: "2026-04-08",
    borrower: "Growth Investment Partners Ghana",
    capitalProvider: "Norfund and Axis Pension Trust",
    usdM: 20,
    useOfProceeds:
      "New capital for a lending platform that provides flexible local-currency loans to Ghanaian SMEs. Norfund states that its investments are structured as debt.",
    status: "Norfund and Axis Pension Trust joining as co-investors with a combined commitment of $20M.",
    depth: 1,
    trailStops:
      "Norfund reports platform results to date (over 3,600 jobs sustained, 533 created), but nothing traces the new $20M to any borrower.",
    lender: { label: "Norfund, 13 Apr 2026", url: "https://www.norfund.no/closing-the-financing-gap-for-ghanaian-smes/" },
    press: {
      label: "MyJoyOnline, 8 Apr 2026",
      url: "https://www.myjoyonline.com/gip-secures-20m-boost-from-norfund-axis-pensions-to-deepen-sme-financing-in-ghana/",
    },
  },
  {
    id: "e53b6bb877cc8988",
    group: "comparison",
    country: "Cote d'Ivoire",
    reported: "2026-06-19",
    borrower: "NSIA Banque Cote d'Ivoire",
    capitalProvider: "British International Investment",
    usdM: 32.61,
    amountNote: "EUR 30M, converted to US dollars at the rate used in the Deal Intelligence database.",
    useOfProceeds: "A EUR 30M loan to NSIA Banque to support SMEs, with funds directed to businesses that meet the 2X Challenge criteria for women's economic empowerment.",
    status: "Loan agreement signed on 17 June 2026 in Abidjan, as reported.",
    depth: 0,
    trailStops:
      "The press report. BII's own pages could not be read in full in this review, and no NSIA statement on the loan was found.",
    lender: null,
    press: { label: "AllAfrica (French), June 2026", url: "https://fr.allafrica.com/stories/202606230606.html" },
  },
];

export type ExcludedCandidate = { name: string; reason: string };

export const EXCLUDED_CANDIDATES: ExcludedCandidate[] = [
  {
    name: "AfDB and Equity Bank, Kenya",
    reason: "The instrument and amount could not be confirmed from a primary page readable in this review, so it is left out rather than described from press alone.",
  },
  { name: "Sterling Bank and Proparco, $30M", reason: "The same transaction as the Sterling half of the AFD Group announcement, counted once." },
  { name: "Afreximbank and NEXIM, second headline of 19 November", reason: "The same $30M facility reported again, counted once." },
  { name: "Advans Nigeria, commercial paper", reason: "A capital-market issue, not a development-finance facility to an intermediary." },
];

export const GUARANTEE_USD_M = 30;
export const WOMEN_YOUTH_RESERVED_USD_M = 15;

const round1 = (n: number) => Math.round(n * 10) / 10;

export const INCLUSION_CAPITAL_TOTAL_USD_M = Math.round(INCLUSION_CAPITAL_ROWS.reduce((sum, row) => sum + row.usdM, 0));
export const NIGERIA_ROWS = INCLUSION_CAPITAL_ROWS.filter((row) => row.group === "nigeria");
export const COMPARISON_ROWS = INCLUSION_CAPITAL_ROWS.filter((row) => row.group === "comparison");
export const NIGERIA_TOTAL_USD_M = Math.round(NIGERIA_ROWS.reduce((sum, row) => sum + row.usdM, 0));
export const COMPARISON_TOTAL_USD_M = Math.round(COMPARISON_ROWS.reduce((sum, row) => sum + row.usdM, 0));
export const DEPTH_COUNTS = [0, 1, 2, 3, 4].map((d) => INCLUSION_CAPITAL_ROWS.filter((row) => row.depth === d).length);
export const FACILITY_COUNT = INCLUSION_CAPITAL_ROWS.length;
export const AMOUNT_WITH_LENDER_PAGE_USD_M = round1(
  INCLUSION_CAPITAL_ROWS.filter((row) => row.depth >= 2).reduce((sum, row) => sum + row.usdM, 0),
);

export const DEPTH_LABELS: Record<TraceDepth, string> = {
  0: "Press announcement only",
  1: "Lender or borrower statement confirms terms",
  2: "Lender project page gives amounts, status and intended results",
  3: "Disbursement or onward-lending figures disclosed",
  4: "End-borrower reach disclosed",
};
