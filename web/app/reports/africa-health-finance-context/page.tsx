import type { Metadata } from "next";
import {
  AfricaHealthFinanceContextReport,
  REPORT_DESCRIPTION,
  REPORT_TITLE,
  type ReportBlock,
} from "../../../components/reports/AfricaHealthFinanceContextReport";
import data from "../../../lib/africa-health-finance-context-proposal.json";

export const metadata: Metadata = {
  title: `${REPORT_TITLE} | Deal Intelligence`,
  description: REPORT_DESCRIPTION,
  robots: { index: false, follow: true },
  openGraph: { title: REPORT_TITLE, description: REPORT_DESCRIPTION, type: "article" },
};

export default function Page() {
  return <AfricaHealthFinanceContextReport variant="proposal" blocks={data.blocks as ReportBlock[]} pdf="/reports/africa-health-finance-context-v2.pdf" />;
}
