import type { Metadata } from "next";
import {
  NigeriaEducationDealsReport,
  REPORT_DESCRIPTION,
  REPORT_TITLE,
} from "../../../components/reports/NigeriaEducationDealsReport";

export const metadata: Metadata = {
  title: `${REPORT_TITLE} | Deal Intelligence`,
  description: REPORT_DESCRIPTION,
  robots: { index: true, follow: true },
  openGraph: { title: REPORT_TITLE, description: REPORT_DESCRIPTION, type: "article" },
};

export default function Page() {
  return <NigeriaEducationDealsReport variant="standard" />;
}
