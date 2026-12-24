import type { Metadata } from "next";
import {
  ProjectDevelopmentReport,
  REPORT_DESCRIPTION,
  REPORT_TITLE,
  type ReportBlock,
} from "../../../components/reports/ProjectDevelopmentReport";
import data from "../../../lib/africa-infrastructure-project-development-standard.json";

export const metadata: Metadata = {
  title: `${REPORT_TITLE} | Deal Intelligence`,
  description: REPORT_DESCRIPTION,
  robots: { index: true, follow: true },
  openGraph: { title: REPORT_TITLE, description: REPORT_DESCRIPTION, type: "article" },
};

export default function Page() {
  return <ProjectDevelopmentReport blocks={data.blocks as ReportBlock[]} pdf="/reports/africa-infrastructure-project-development-2026-v2.pdf" />;
}
