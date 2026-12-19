import type { Metadata } from "next";
import {
  FinancialInclusionCapitalTraceReport,
  REPORT_DESCRIPTION,
  REPORT_TITLE,
} from "../../../components/reports/FinancialInclusionCapitalTraceReport";

export const metadata: Metadata = {
  title: `${REPORT_TITLE} | Deal Intelligence`,
  description: REPORT_DESCRIPTION,
  robots: { index: false, follow: true },
  openGraph: { title: REPORT_TITLE, description: REPORT_DESCRIPTION, type: "article" },
};

export default function Page() {
  return <FinancialInclusionCapitalTraceReport variant="standard" pdf="/reports/financial-inclusion-capital-trace-2026-v1.pdf" />;
}
