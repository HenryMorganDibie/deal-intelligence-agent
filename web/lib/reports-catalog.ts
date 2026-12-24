/** Research reports published on the site, for the admin Reports section. Add an entry whenever a report ships. */
export type ReportEntry = {
  id: string;
  title: string;
  topic: string;
  published: string;
  version: string;
  status?: string;
  headline: string;
  /** The version written for a named counterparty, framed as a proposal. */
  proposal?: { label: string; path: string; pdf?: string };
  /** The same research as a plain report, no named counterparty. */
  standard: { path: string; pdf?: string };
  csv: string;
  /** Where the code and the frozen data live, for reuse. */
  files: string[];
  notes: string[];
};

export const REPORTS: ReportEntry[] = [
  {
    id: "africa-health-finance-context",
    title: "Public finance, trade and private capital context for health financing in Africa",
    topic: "Africa, sovereign debt, trade and private health funding",
    published: "23 December 2026",
    version: "Version 2",
    headline: "Nigeria in depth and 54 African countries compared on external debt, debt service, trade concentration and structural risk, with 32 screened private health funding rounds (about $230M) and 15 records left out with reasons.",
    proposal: {
      label: "BroadImpact (prepared, not sent)",
      path: "/reports/africa-health-finance-context",
      pdf: "/reports/africa-health-finance-context-v2.pdf",
    },
    standard: {
      path: "/reports/africa-health-finance-context-2026",
      pdf: "/reports/africa-health-finance-context-2026-v2.pdf",
    },
    csv: "/reports/africa-health-finance-countries-v2.csv",
    files: [
      "web/components/reports/AfricaHealthFinanceContextReport.tsx",
      "web/lib/africa-health-finance-context-standard.json",
      "web/lib/africa-health-finance-context-proposal.json",
      "web/app/reports/africa-health-finance-context/page.tsx",
      "web/app/reports/africa-health-finance-context-2026/page.tsx",
      "web/public/reports/africa-health-finance-context-v2.pdf",
      "web/public/reports/africa-health-finance-context-v1.pdf",
      "web/public/reports/africa-health-finance-context-2026-v1.pdf",
      "web/public/reports/africa-health-finance-context-2026-v2.pdf",
      "web/public/reports/africa-health-finance-nigeria-v2.csv",
      "web/public/reports/africa-health-finance-countries-v2.csv",
      "web/public/reports/africa-health-finance-latest-2026-v2.csv",
      "web/public/reports/africa-health-finance-debt-service-v2.csv",
      "web/public/reports/africa-health-finance-funding-rounds-v2.csv",
      "web/public/reports/africa-health-finance-excluded-v2.csv",
    ],
    notes: [
      "Version 2 adds the latest 2026 readings from the Africa API country signals (Nigeria in Section 3.1, other countries in Section 4.4): daily exchange rates, current inflation and policy rates, with out-of-date and inconsistent readings left out. Existing figures are unchanged and the version 1 PDFs remain archived.",
      "Built from World Bank WDI and Quarterly Public Sector Debt data, IMF World Economic Outlook, UN Comtrade, the Africa API country signals and Deal Intelligence's own deal records, all retrieved 23 December 2026, with Africa API signals fetched 17 to 22 December 2026.",
      "Trade data is loaded for 34 of 54 countries; nine have no declaration in their latest four years and 11 returned errors on the last refresh. Quarterly creditor splits exist for 10 countries. Missing figures are shown as missing, never estimated.",
      "Of the health funding records, 15 were left out after reading the headline (for example a global retail deal filed under Nigeria); each is listed with its reason. Investors are named only where the headline names them.",
      "The proposal variant adds the BroadImpact framing and a partnership section with no prices. It is not reviewed or endorsed by BroadImpact, and nothing has been sent to them. The report does not cover health budgets, disease burden or donor disbursements.",
    ],
  },
  {
    id: "nigeria-2027-economic-promises",
    title: "Nigeria 2027: Promises, Price Tags & Proof",
    topic: "Nigeria, presidential election and economic commitments",
    published: "20 December 2026",
    version: "Version 0.1",
    status: "Working draft — not cleared for publication",
    headline: "First case study: five economic commitments reported in the AAC manifesto. One ticket only; not a comparison of the presidential field.",
    standard: { path: "/reports/nigeria-2027-economic-promises" },
    csv: "/reports/nigeria-2027-economic-promises-v0.1.csv",
    files: [
      "web/components/reports/Nigeria2027PromisesReport.tsx",
      "web/lib/nigeria-2027-promises-data.ts",
      "web/app/reports/nigeria-2027-economic-promises/page.tsx",
      "web/public/reports/nigeria-2027-economic-promises-v0.1.csv",
    ],
    notes: [
      "A dated working report, not just a research proposal. Candidate claims are explicitly based on one readable secondary source, not the original manifesto.",
      "The report does not score candidates, infer missing policies, or claim that the one-ticket sample represents the field.",
      "Complete the all-ticket source review, retrieve the primary manifesto, refresh the evidence cut-off and approve the report before public listing.",
    ],
  },
  {
    id: "africa-fund-managers-2027",
    title: "The capital is back. The easy money isn't: Africa's fund managers in 2027",
    topic: "Africa, fund managers and private capital",
    published: "20 December 2026",
    version: "Version 5",
    headline: "Fundraising is recovering selectively. Version 5 distinguishes documented capital channels from open calls and clarifies DGGF and EIB eligibility.",
    standard: { path: "/reports/africa-fund-managers-2027", pdf: "/reports/africa-fund-managers-2027-v5.pdf" },
    csv: "/reports/africa-fund-managers-2027-v5.csv",
    files: [
      "web/components/reports/FundManagers2027Report.tsx",
      "web/lib/fund-managers-2027-data.ts",
      "web/app/reports/africa-fund-managers-2027/page.tsx",
      "web/public/reports/africa-fund-managers-2027-v1.csv",
      "web/public/reports/africa-fund-managers-2027-v1.pdf",
      "web/public/reports/africa-fund-managers-2027-v2.csv",
      "web/public/reports/africa-fund-managers-2027-v2.pdf",
      "web/public/reports/africa-fund-managers-2027-v3.csv",
      "web/public/reports/africa-fund-managers-2027-v3.pdf",
      "web/public/reports/africa-fund-managers-2027-v4.csv",
      "web/public/reports/africa-fund-managers-2027-v4.pdf",
      "web/public/reports/africa-fund-managers-2027-v5.csv",
      "web/public/reports/africa-fund-managers-2027-v5.pdf",
    ],
    notes: [
      "2027 outlook for African venture, PE/growth, private-credit and climate/impact fund managers.",
      "Separates a raw database screen from a 22-row example register; raw candidate amounts are not added.",
      "Version 2 adds non-AVCA fund-level evidence links and corrects selected event, structure and LP details; unresolved claims are qualified rather than assumed.",
      "Version 3 aligns Saviu's date with its linked evidence, prioritizes reported currencies for Saviu and Edge Growth, and clarifies single-source evidence limitations.",
      "Version 4 adds an evidence-backed capital-raising map and fundraising sequences tailored to different manager types, while clarifying that historical LP activity is not a 2027 allocation.",
      "Version 5 distinguishes DGGF's intermediary-fund LP path from seed-capital/business-development and investee technical-assistance facilities; it strengthens EIB geography and product eligibility caveats and labels the map as documented channels, not verified open 2027 calls.",
      "Versions 1–4 PDFs and CSVs remain archived for comparison.",
    ],
  },
  {
    id: "financial-inclusion-capital-trace",
    title: "The last-mile proof gap: Following disclosed SME-credit facilities",
    topic: "SME and business-support lending, Nigeria and comparison cases",
    published: "19 December 2026 (revised 23 December 2026)",
    version: "Version 2",
    headline: "Ten disclosed SME-credit commitments, about $956M, traced from press report to lender and borrower. None publishes drawdown, onward lending or borrower reach for the facility itself; two reach a lender project page. Revised 23 December 2026.",
    proposal: {
      label: "Center for Financial Inclusion at Accion (prepared, not sent)",
      path: "/reports/financial-inclusion-capital-trace",
      pdf: "/reports/financial-inclusion-capital-trace-v2.pdf",
    },
    standard: {
      path: "/reports/financial-inclusion-capital-trace-2026",
      pdf: "/reports/financial-inclusion-capital-trace-2026-v2.pdf",
    },
    csv: "/reports/financial-inclusion-capital-trace-v2.csv",
    files: [
      "web/components/reports/FinancialInclusionCapitalTraceReport.tsx",
      "web/lib/financial-inclusion-capital-data.ts",
      "web/app/reports/financial-inclusion-capital-trace/page.tsx",
      "web/app/reports/financial-inclusion-capital-trace-2026/page.tsx",
      "web/public/reports/financial-inclusion-capital-trace-v2.csv",
      "web/public/reports/financial-inclusion-capital-trace-v2.pdf",
      "web/public/reports/financial-inclusion-capital-trace-2026-v2.pdf",
    ],
    notes: [
      "A transaction-level complement to CFI's published discussion of sector funding shifts, not a duplicate of its macro outlook or consumer-protection research.",
      "Version 2 widens the register from four Nigerian facilities to ten commitments (seven Nigerian, three comparison cases), adds a lender and borrower evidence layer and a 0 to 4 trace-depth scale, and keeps the 21 December corrections: the AFD Group announcement is two $30M loans, the AfDB package for Sterling Bank is approved and includes a $30M guarantee, and the DBN commitment followed a ceremonial signing.",
      "Public facility announcements do not establish disbursement, end-borrower reach or client outcomes. Version 1 PDFs and CSV remain archived. The proposal is not reviewed or endorsed by CFI or Accion.",
    ],
  },
  {
    id: "inclusive-finance-capital-evidence",
    title: "Where capital reaches African financial service providers: an evidence-graded register",
    topic: "Africa, financial inclusion and fintech",
    published: "19 December 2026",
    version: "Version 1",
    headline: "$1.34bn counted across 54 deals out of a $2.76bn headline sum of 75 candidate records. 75% debt, five deals 54% of dollars, 15 of 54 countries with a counted deal.",
    standard: { path: "/reports/inclusive-finance-capital-evidence-2026", pdf: "/reports/inclusive-finance-capital-evidence-2026-v1.pdf" },
    csv: "/reports/inclusive-finance-capital-evidence-v1.csv",
    files: [
      "web/components/reports/InclusiveFinanceCapitalReport.tsx",
      "web/components/InclusionEvidenceRegister.tsx",
      "web/lib/inclusive-finance-data.ts",
      "web/app/reports/inclusive-finance-capital-evidence-2026/page.tsx",
    ],
    notes: [
      "Adds a customer-segment composition, a country coverage table and a hand-checked flag on each deal to the NESG template.",
      "Report-level exclusions (old rounds stored with new dates, duplicates, non-providers, unverified records) are disclosed in the register and were not applied to the database.",
      "The proposal variant exists in the component but its page was removed, because a different CFI report had already been sent.",
    ],
  },
  {
    id: "nigeria-capital-evidence",
    title: "What Nigeria's disclosed financing can support: an evidence-graded register",
    topic: "Nigeria, all sectors",
    published: "18 December 2026",
    version: "Version 1",
    headline: "$3.97bn counted across 54 deals out of an $8.13bn headline sum of 71 confirmed records. 90% debt, five deals 77% of dollars.",
    proposal: {
      label: "Nigerian Economic Summit Group (prepared, not sent)",
      path: "/reports/nigeria-capital-evidence",
      pdf: "/reports/nigeria-capital-evidence-v1.pdf",
    },
    standard: { path: "/reports/nigeria-capital-evidence-2026", pdf: "/reports/nigeria-capital-evidence-2026-v1.pdf" },
    csv: "/reports/nigeria-capital-evidence-v1.csv",
    files: [
      "web/components/reports/NigeriaCapitalEvidenceReport.tsx",
      "web/components/NigeriaEvidenceRegister.tsx",
      "web/lib/nigeria-evidence-data.ts",
      "web/app/reports/nigeria-capital-evidence/page.tsx",
      "web/app/reports/nigeria-capital-evidence-2026/page.tsx",
    ],
    notes: [
      "Shows the evidence ladder, the reconciliation from headline sum to counted figure, financier map and a worked claim check.",
      "Report-level exclusions are disclosed in the register and were not applied to the database.",
      "The proposal version adds a cover, a status notice and a proposed pilot section. Nothing has been sent to the counterparty.",
    ],
  },
  {
    id: "africa-infrastructure-project-development",
    title: "Where infrastructure projects get financed, and where they wait: project preparation and development evidence for Africa",
    topic: "Africa, infrastructure project preparation and PPP frameworks",
    published: "24 December 2026",
    version: "Version 2",
    headline: "49 screened financings worth $8.04bn, 24 open calls over eight weeks with no structured amount, 39% of dollars with a development finance institution named in the headline, 0.1% visibly in project preparation, set against official sources on preparation facilities and six PPP frameworks.",
    standard: { path: "/reports/africa-infrastructure-project-development-2026", pdf: "/reports/africa-infrastructure-project-development-2026-v2.pdf" },
    csv: "/reports/africa-infrastructure-project-development-financed-v2.csv",
    files: [
      "web/components/reports/ProjectDevelopmentReport.tsx",
      "web/lib/africa-infrastructure-project-development-standard.json",
      "web/app/reports/africa-infrastructure-project-development-2026/page.tsx",
      "web/public/reports/africa-infrastructure-project-development-2026-v2.pdf",
    ],
    notes: [
      "Standard version only by design: no counterparty and no proposal variant.",
      "Part B and C use only pages and documents that could be read. Section 20 lists everything that could not be read in full, and no figure from those is used.",
      "Version 2 corrects the open calls window to eight weeks (18 October to 17 December 2026) and adds financier, timing, evidence quality, a same window calls comparison, a stage crosswalk and graded findings. Part A is a hand screen of 145 candidate records. The CSV of excluded records gives a reason for each of the 72 left out. Two corrections on 24 December 2026 removed five records (a power sector arrears bond, a fund raise, a framework with ceilings, a loan that is part of the Lobito Corridor package counted once, and a memorandum of understanding with a ceiling) and added one stated amount, taking the count from 54 to 49 and the total from $9.51bn to $8.04bn.",
    ],
  },
  {
    id: "african-energy-capital-flows",
    title: "Where the money went: disclosed financing into African energy and infrastructure",
    topic: "Africa, energy and infrastructure",
    published: "17 December 2026",
    version: "Version 3",
    headline: "21 checked deals worth $3.24bn. 90% debt, five deals 83% of dollars, 43% directly transition related.",
    proposal: {
      label: "Energy Transition Africa (shared by link)",
      path: "/reports/african-energy-capital-flows",
      pdf: "/reports/african-energy-capital-flows-v3.pdf",
    },
    standard: { path: "/reports/african-energy-capital-flows-2026", pdf: "/reports/african-energy-capital-flows-2026-v3.pdf" },
    csv: "/reports/african-energy-capital-flows-v3.csv",
    files: [
      "web/components/reports/EnergyCapitalFlowsReport.tsx",
      "web/components/EnergyFlowsRegister.tsx",
      "web/lib/energy-flows-data.ts",
      "web/app/reports/african-energy-capital-flows/page.tsx",
      "web/app/reports/african-energy-capital-flows-2026/page.tsx",
    ],
    notes: [
      "The first report in the series and the template for the Nigeria one: shared body component with a proposal and a standard variant.",
      "Includes a second-outlet check and a disclosed list of hand exclusions.",
      "The one-page scope and fee draft for this report is not stored on the site, because public files are not private.",
    ],
  },
  {
    id: "nigeria-education-deals",
    title: "Nigeria's education sector: a register of companies, financings and expansion signals",
    topic: "Nigeria, education companies, financings and expansion",
    published: "21 December 2026",
    version: "Version 2",
    headline: "36 companies, 7 financing records (2 disclosed raises worth $1.9M counted; a raise with no stated Nigerian location, a pre-seed with no amount, two grants and a housing programme with no amount not counted) and 10 expansion signals, kept as three separate registers.",
    proposal: {
      label: "Opes Venit (prepared, not sent)",
      path: "/reports/nigeria-education-deals",
      pdf: "/reports/nigeria-education-deals-opes-venit-v2.pdf",
    },
    standard: { path: "/reports/nigeria-education-deals-2026", pdf: "/reports/nigeria-education-deals-2026-v2.pdf" },
    csv: "/reports/nigeria-education-deals-v1.csv",
    files: [
      "web/components/reports/NigeriaEducationDealsReport.tsx",
      "web/lib/nigeria-education-register-data.ts",
      "web/app/reports/nigeria-education-deals/page.tsx",
      "web/app/reports/nigeria-education-deals-2026/page.tsx",
      "web/public/reports/nigeria-education-deals-v1.csv",
      "web/public/reports/nigeria-education-deals-2026-v2.pdf",
      "web/public/reports/nigeria-education-deals-opes-venit-v2.pdf",
    ],
    notes: [
      "Replaces the one-record snapshot. Every row links to a page read in full on 21 December 2026; pages that could not be read in full were not used as evidence, with no mirrors.",
      "Companies, financings and expansion signals are separate datasets and are never added together. Only raises with a stated USD figure and a stated Nigerian location are counted.",
      "The evidence is thin by design: no financing was created to reach a target, and most sources are press or roundups. Weak rows are labelled as such.",
      "The Opes Venit proposal is for discussion only, not sent, reviewed or endorsed.",
    ],
  },
  {
    id: "african-creative-economy-register",
    title: "Africa's creative economy: a register of financings and ownership changes, labelled by source support",
    topic: "African music, film, media, ticketing and gaming capital transactions",
    published: "21 December 2026 (updated 22 December 2026)",
    version: "Version 3",
    headline: "14 financing records (3 disclosed raises worth $3.85M counted; the rest have no amount, a ceiling, a grant, a conflict or no established African location) and 7 ownership changes, labelled by source count.",
    proposal: {
      label: "Communique (prepared, not sent)",
      path: "/reports/african-creative-economy-register",
      pdf: "/reports/african-creative-economy-register-communique-v3.pdf",
    },
    standard: { path: "/reports/african-creative-economy-register-2026", pdf: "/reports/african-creative-economy-register-2026-v3.pdf" },
    csv: "/reports/african-creative-economy-register-v1.csv",
    files: [
      "web/components/reports/CreativeEconomyRegisterReport.tsx",
      "web/lib/creative-economy-register-data.ts",
      "web/app/reports/african-creative-economy-register/page.tsx",
      "web/app/reports/african-creative-economy-register-2026/page.tsx",
      "web/public/reports/african-creative-economy-register-v1.csv",
      "web/public/reports/african-creative-economy-register-2026-v3.pdf",
      "web/public/reports/african-creative-economy-register-communique-v3.pdf",
    ],
    notes: [
      "Built from fresh reading on 21 December 2026 by three segment searches; every row links to a page read in full. Pages that could not be read in full were not used as evidence, with no mirrors.",
      "Financings and ownership changes are separate registers and never added together. Only raises with a stated USD figure and an African location are counted; ceilings, grants and conflicting amounts are shown but not counted.",
      "Quotes Communique's own public database figures (snapshot of 20 December 2026) and includes a name match of all 21 records against the titles of their 237 public transaction entries: 8 found, 13 not found, rechecked on 22 December 2026 with alternate names, investor and acquirer names and key words. The 8 matched entries were opened and compared field by field.",
      "The Communique proposal is for discussion only, not sent, reviewed or endorsed. It proposes no commission rate.",
    ],
  },
];

export const REPORT_RECIPE = [
  "Freeze the data as a dated snapshot in web/lib, with one row per record and its decision and reason.",
  "Write a standard report component. Add a proposal variant only for a specific counterparty, with a clear not-endorsed status.",
  "Generate the CSV from the same data; add a fixed PDF when a downloadable PDF is part of the deliverable.",
  "Keep report pages noindex until you choose to list them, and never apply report-level exclusions to the database by hand.",
];
