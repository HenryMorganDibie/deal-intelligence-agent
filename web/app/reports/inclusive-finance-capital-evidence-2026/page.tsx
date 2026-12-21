import type { Metadata } from "next";
import { InclusiveFinanceCapitalReport, IF_REPORT_DESCRIPTION as DESCRIPTION, IF_REPORT_TITLE as TITLE } from "../../../components/reports/InclusiveFinanceCapitalReport";

export const metadata: Metadata = {
  title: `${TITLE} | Deal Intelligence`,
  description: DESCRIPTION,
  // Readable by anyone with the link; kept out of search results until the owner chooses to list it.
  robots: { index: false, follow: true },
  openGraph: { title: TITLE, description: DESCRIPTION, type: "article" },
};

export default function Page() {
  return <InclusiveFinanceCapitalReport variant="standard" path="/reports/inclusive-finance-capital-evidence-2026" pdf="/reports/inclusive-finance-capital-evidence-2026-v1.pdf" />;
}
