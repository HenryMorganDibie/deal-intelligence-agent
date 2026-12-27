import type { Metadata } from "next";
import { DealScreenReport, REPORT_DESCRIPTION, REPORT_TITLE } from "../../../components/reports/DealScreenReport";

export const metadata: Metadata = {
  title: `Proposal: ${REPORT_TITLE} | Deal Intelligence`,
  description: REPORT_DESCRIPTION,
  robots: { index: false, follow: true },
  openGraph: { title: `Proposal: ${REPORT_TITLE}`, description: REPORT_DESCRIPTION, type: "article" },
};

export default function Page() {
  return <DealScreenReport variant="proposal" />;
}
