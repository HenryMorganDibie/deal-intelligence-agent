export type PromiseEvidence = {
  id: string;
  ticket: string;
  area: string;
  commitment: string;
  specifics: string;
  disclosedCost: string;
  disclosedFunding: string;
  evidenceLimit: string;
  sourceId: string;
};

export const PROMISE_SOURCES = [
  {
    id: "inec",
    publisher: "Independent National Electoral Commission",
    title: "Updated list of candidates for 2027 presidential election",
    date: "31 October 2026",
    url: "https://www.inecnigeria.org/press/updated-list-of-candidates-for-2027-presidential-election",
    note: "Official list and linked PDF. The PDF contains 18 named tickets and one additional row marked Court Order without a named ticket.",
  },
  {
    id: "tvc",
    publisher: "TVC News",
    title: "FULL LIST: 10 Key Promises Sowore Makes to Nigerians Ahead of 2027 Elections",
    date: "19 December 2026",
    url: "https://www.tvcnews.tv/full-list-10-key-promises-sowore-makes-to-nigerians-ahead-of-2027-elections/",
    note: "A readable secondary review of the AAC manifesto, not the original manifesto document.",
  },
  {
    id: "wb-cpi",
    publisher: "World Bank, World Development Indicators",
    title: "Inflation, consumer prices (annual %) — Nigeria",
    date: "2025 observation; dataset updated 16 December 2026",
    url: "https://api.worldbank.org/v2/country/NGA/indicator/FP.CPI.TOTL.ZG?format=json&per_page=5",
    note: "The latest annual observation returned for this series is 23.0% for 2025. It is context, not a 2027 forecast or a measure of any candidate's policy impact.",
  },
  {
    id: "wb-gdp",
    publisher: "World Bank, World Development Indicators",
    title: "GDP growth (annual %) — Nigeria",
    date: "2025 observation; dataset updated 16 December 2026",
    url: "https://api.worldbank.org/v2/country/NGA/indicator/NY.GDP.MKTP.KD.ZG?format=json&per_page=5",
    note: "The latest annual observation returned for this series is 4.0% for 2025. It is context, not a 2027 forecast.",
  },
] as const;

export const PROMISE_EVIDENCE: PromiseEvidence[] = [
  {
    id: "AAC-01",
    ticket: "AAC — Omoyele Sowore / Haruna Garba Magashi",
    area: "Wages and cost of living",
    commitment: "Set a national minimum wage of ₦500,000 per month.",
    specifics: "TVC reports a regular cost-of-living review mechanism and negotiations with unions and employers.",
    disclosedCost: "No aggregate fiscal or employer-cost estimate is stated in the reviewed article.",
    disclosedFunding: "The manifesto-level funding approach is described separately; no quantified source is tied to this commitment.",
    evidenceLimit: "The original manifesto was not independently reviewed. The report cannot determine the wage's coverage, implementation schedule or affordability from this secondary account.",
    sourceId: "tvc",
  },
  {
    id: "AAC-02",
    ticket: "AAC — Omoyele Sowore / Haruna Garba Magashi",
    area: "Fuel and household costs",
    commitment: "Restore petrol subsidy under a programme subject to public audits.",
    specifics: "TVC reports proposed disclosure of the pricing formula, fuel volumes, beneficiaries and payments.",
    disclosedCost: "No subsidy envelope, price benchmark or time period is stated in the reviewed article.",
    disclosedFunding: "The article lists broad revenue and expenditure measures for the manifesto, but does not allocate amounts to this proposal.",
    evidenceLimit: "The report cannot estimate fiscal exposure, distributional incidence or the effect on pump prices from the information reviewed.",
    sourceId: "tvc",
  },
  {
    id: "AAC-03",
    ticket: "AAC — Omoyele Sowore / Haruna Garba Magashi",
    area: "Electricity",
    commitment: "Provide dependable and affordable electricity around the clock.",
    specifics: "TVC reports proposed transmission and distribution upgrades, renewable investment and mini-grid/community power projects.",
    disclosedCost: "No cost, capacity target, service baseline or staged delivery date is stated in the reviewed article.",
    disclosedFunding: "No electricity-specific funding amount or financing instrument is stated in the reviewed article.",
    evidenceLimit: "The report cannot test the 24-hour service commitment without a defined coverage measure, implementation sequence and costing.",
    sourceId: "tvc",
  },
  {
    id: "AAC-04",
    ticket: "AAC — Omoyele Sowore / Haruna Garba Magashi",
    area: "Housing and employment",
    commitment: "Construct one million homes through public and cooperative arrangements.",
    specifics: "TVC describes the initiative as launching in 2027 and spanning different income categories.",
    disclosedCost: "No unit cost, total cost, land/infrastructure allowance or household affordability measure is stated in the reviewed article.",
    disclosedFunding: "No housing-specific funding amount or financing structure is stated in the reviewed article.",
    evidenceLimit: "The article does not specify a completion deadline, annual build schedule or definition of a completed home.",
    sourceId: "tvc",
  },
  {
    id: "AAC-05",
    ticket: "AAC — Omoyele Sowore / Haruna Garba Magashi",
    area: "Jobs and food security",
    commitment: "Introduce a nationwide employment programme and support farmers.",
    specifics: "TVC reports farmer assistance, agricultural infrastructure, irrigation, storage and market access.",
    disclosedCost: "No job target, programme size, unit cost or implementation timetable is stated in the reviewed article.",
    disclosedFunding: "No programme-specific allocation is stated in the reviewed article.",
    evidenceLimit: "The article does not give a baseline, beneficiary definition or measure for jobs created or retained.",
    sourceId: "tvc",
  },
];
