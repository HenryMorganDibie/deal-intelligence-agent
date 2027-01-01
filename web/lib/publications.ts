import { REPORT_DESCRIPTION as ENERGY_DESCRIPTION, REPORT_TITLE as ENERGY_TITLE } from "../components/reports/EnergyCapitalFlowsReport";
import {
  REPORT_DESCRIPTION as HEALTH_FINANCE_DESCRIPTION,
  REPORT_TITLE as HEALTH_FINANCE_TITLE,
} from "../components/reports/AfricaHealthFinanceContextReport";
import {
  REPORT_DESCRIPTION as INCLUSION_DESCRIPTION,
  REPORT_TITLE as INCLUSION_TITLE,
} from "../components/reports/FinancialInclusionCapitalTraceReport";
import {
  REPORT_DESCRIPTION as FUND_MANAGERS_DESCRIPTION,
  REPORT_TITLE as FUND_MANAGERS_TITLE,
} from "../components/reports/FundManagers2027Report";
import {
  NG_REPORT_DESCRIPTION as NIGERIA_DESCRIPTION,
  NG_REPORT_TITLE as NIGERIA_TITLE,
} from "../components/reports/NigeriaCapitalEvidenceReport";
import {
  REPORT_DESCRIPTION as EDUCATION_DEALS_DESCRIPTION,
  REPORT_TITLE as EDUCATION_DEALS_TITLE,
} from "../components/reports/NigeriaEducationDealsReport";
import {
  REPORT_DESCRIPTION as DEAL_SCREEN_DESCRIPTION,
  REPORT_TITLE as DEAL_SCREEN_TITLE,
} from "../components/reports/DealScreenReport";
import {
  REPORT_DESCRIPTION as CREATIVE_DESCRIPTION,
  REPORT_TITLE as CREATIVE_TITLE,
} from "../components/reports/CreativeEconomyRegisterReport";
import {
  REPORT_DESCRIPTION as CORPORATE_ACTIONS_DESCRIPTION,
  REPORT_TITLE as CORPORATE_ACTIONS_TITLE,
} from "../components/reports/CorporateActionsReport";
import {
  REPORT_DESCRIPTION as PROMISES_DESCRIPTION,
  REPORT_TITLE as PROMISES_TITLE,
} from "../components/reports/Nigeria2027PromisesReport";
import {
  REPORT_DESCRIPTION as CNF_DESCRIPTION,
  REPORT_TITLE as CNF_TITLE,
} from "../components/reports/ChildNutritionFundReport";

export const PUBLICATIONS = [
  {
    title: HEALTH_FINANCE_TITLE,
    description: HEALTH_FINANCE_DESCRIPTION,
    publishedAt: "2026-12-23",
    version: "Version 2",
    href: "/reports/africa-health-finance-context-2026",
    pdf: "/reports/africa-health-finance-context-2026-v2.pdf",
    csv: "/reports/africa-health-finance-countries-v2.csv",
    previousVersions: [
      {
        label: "Version 1",
        pdf: "/reports/africa-health-finance-context-2026-v1.pdf",
        csv: "/reports/africa-health-finance-countries-v1.csv",
      },
    ],
    coverage: "Nigeria and 54 African countries: debt, trade, risk and private health funding",
  },
  {
    title: FUND_MANAGERS_TITLE,
    description: FUND_MANAGERS_DESCRIPTION,
    publishedAt: "2026-12-20",
    version: "Version 5",
    href: "/reports/africa-fund-managers-2027",
    pdf: "/reports/africa-fund-managers-2027-v5.pdf",
    csv: "/reports/africa-fund-managers-2027-v5.csv",
    previousVersions: [
      {
        label: "Version 4",
        pdf: "/reports/africa-fund-managers-2027-v4.pdf",
        csv: "/reports/africa-fund-managers-2027-v4.csv",
      },
      {
        label: "Version 3",
        pdf: "/reports/africa-fund-managers-2027-v3.pdf",
        csv: "/reports/africa-fund-managers-2027-v3.csv",
      },
      {
        label: "Version 2",
        pdf: "/reports/africa-fund-managers-2027-v2.pdf",
        csv: "/reports/africa-fund-managers-2027-v2.csv",
      },
      {
        label: "Version 1",
        pdf: "/reports/africa-fund-managers-2027-v1.pdf",
        csv: "/reports/africa-fund-managers-2027-v1.csv",
      },
    ],
    coverage: "African fund closes and manager activity in 2026",
  },
  {
    title: INCLUSION_TITLE,
    description: INCLUSION_DESCRIPTION,
    publishedAt: "2026-12-19",
    version: "Version 2",
    href: "/reports/financial-inclusion-capital-trace-2026",
    pdf: "/reports/financial-inclusion-capital-trace-2026-v2.pdf",
    csv: "/reports/financial-inclusion-capital-trace-v2.csv",
    previousVersions: [
      {
        label: "Version 1",
        pdf: "/reports/financial-inclusion-capital-trace-2026-v1.pdf",
        csv: "/reports/financial-inclusion-capital-trace-v1.csv",
      },
    ],
    coverage: "Disclosed SME-credit facilities, Nigeria and comparison cases",
  },
  {
    title: NIGERIA_TITLE,
    description: NIGERIA_DESCRIPTION,
    publishedAt: "2026-12-18",
    version: "Version 1",
    href: "/reports/nigeria-capital-evidence-2026",
    pdf: "/reports/nigeria-capital-evidence-2026-v1.pdf",
    csv: "/reports/nigeria-capital-evidence-v1.csv",
    previousVersions: [],
    coverage: "Disclosed financing into Nigerian companies",
  },
  {
    title: ENERGY_TITLE,
    description: ENERGY_DESCRIPTION,
    publishedAt: "2026-12-17",
    version: "Version 3",
    href: "/reports/african-energy-capital-flows-2026",
    pdf: "/reports/african-energy-capital-flows-2026-v3.pdf",
    csv: "/reports/african-energy-capital-flows-v3.csv",
    previousVersions: [],
    coverage: "African energy and infrastructure financing",
  },
  {
    title: EDUCATION_DEALS_TITLE,
    description: EDUCATION_DEALS_DESCRIPTION,
    publishedAt: "2026-12-21",
    version: "Version 2",
    href: "/reports/nigeria-education-deals-2026",
    pdf: "/reports/nigeria-education-deals-2026-v2.pdf",
    csv: "/reports/nigeria-education-deals-v1.csv",
    previousVersions: [],
    coverage: "Nigerian education companies, financings and expansion signals",
  },
  {
    title: CREATIVE_TITLE,
    description: CREATIVE_DESCRIPTION,
    publishedAt: "2026-12-21",
    version: "Version 1",
    href: "/reports/african-creative-economy-register-2026",
    pdf: "/reports/african-creative-economy-register-2026-v1.pdf",
    csv: "/reports/african-creative-economy-register-v1.csv",
    previousVersions: [],
    coverage: "African creative economy financings and ownership changes",
  },
  {
    title: DEAL_SCREEN_TITLE,
    description: DEAL_SCREEN_DESCRIPTION,
    publishedAt: "2026-12-27",
    version: "Version 1.1",
    href: "/reports/african-deal-data-quality-2026",
    pdf: "/reports/african-deal-data-quality-2026-v1.pdf",
    csv: "/reports/african-deal-data-quality-2026-v1.csv",
    previousVersions: [],
    coverage: "Screening of collected African deal records: live, excluded and duplicate",
  },
  {
    title: CORPORATE_ACTIONS_TITLE,
    description: CORPORATE_ACTIONS_DESCRIPTION,
    publishedAt: "2026-12-31",
    version: "Version 2",
    href: "/reports/ngx-corporate-actions-2026",
    pdf: "/reports/ngx-corporate-actions-2026-v2.pdf",
    csv: "/reports/ngx-corporate-actions-2026-v2.csv",
    previousVersions: [
      {
        label: "Version 1",
        pdf: "/reports/ngx-corporate-actions-2026-v1.pdf",
        csv: "/reports/ngx-corporate-actions-2026-v1.csv",
      },
    ],
    coverage: "Corporate actions on Nigerian shares, 2014 to 2026, read against the exchange's daily price lists",
  },
  {
    title: PROMISES_TITLE,
    description: PROMISES_DESCRIPTION,
    publishedAt: "2026-12-31",
    version: "Version 1",
    href: "/reports/nigeria-2027-economic-promises",
    pdf: "/reports/nigeria-2027-economic-promises-v1.pdf",
    csv: "/reports/nigeria-2027-economic-promises-v1.csv",
    previousVersions: [],
    coverage: "Baseline, cost and funding statements in the 2027 presidential manifestos reviewed, in the same fields for every ticket",
  },
  {
    title: CNF_TITLE,
    description: CNF_DESCRIPTION,
    publishedAt: "2027-01-01",
    version: "Version 1",
    href: "/reports/nigeria-child-nutrition-fund-2026",
    pdf: "/reports/nigeria-child-nutrition-fund-2026-v1.pdf",
    csv: "/reports/nigeria-child-nutrition-fund-v1.csv",
    previousVersions: [],
    coverage: "Approvals, releases, matches, procurement and delivery for the UNICEF Child Nutrition Fund in Nigerian states, with state budget lines, each figure tied to a page or document we read",
  },
] as const;
