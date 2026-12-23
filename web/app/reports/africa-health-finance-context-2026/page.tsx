import type { Metadata } from "next";
import {
  AfricaHealthFinanceContextReport,
  REPORT_DESCRIPTION,
  REPORT_TITLE,
  type ReportBlock,
} from "../../../components/reports/AfricaHealthFinanceContextReport";
import data from "../../../lib/africa-health-finance-context-standard.json";

export const metadata: Metadata = {
  title: `${REPORT_TITLE} | Deal Intelligence`,
  description: REPORT_DESCRIPTION,
  robots: { index: true, follow: true },
  openGraph: { title: REPORT_TITLE, description: REPORT_DESCRIPTION, type: "article" },
};

export default function Page() {
  return <AfricaHealthFinanceContextReport variant="standard" blocks={data.blocks as ReportBlock[]} pdf="/reports/africa-health-finance-context-2026-v2.pdf" />;
}
