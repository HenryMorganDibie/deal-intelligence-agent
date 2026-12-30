import type { Metadata } from "next";
import { CorporateActionsReport, REPORT_DESCRIPTION, REPORT_TITLE } from "../../../components/reports/CorporateActionsReport";

export const metadata: Metadata = {
  title: `Proposal: ${REPORT_TITLE} | Deal Intelligence`,
  description: REPORT_DESCRIPTION,
  robots: { index: false, follow: true },
  openGraph: { title: `Proposal: ${REPORT_TITLE}`, description: REPORT_DESCRIPTION, type: "article" },
};

export default function Page() {
  return <CorporateActionsReport variant="proposal" />;
}
