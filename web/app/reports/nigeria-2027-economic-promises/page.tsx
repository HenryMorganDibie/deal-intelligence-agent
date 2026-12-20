import type { Metadata } from "next";
import { Nigeria2027PromisesReport, REPORT_DESCRIPTION, REPORT_TITLE } from "../../../components/reports/Nigeria2027PromisesReport";

export const metadata: Metadata = {
  title: `${REPORT_TITLE} | Deal Intelligence`,
  description: REPORT_DESCRIPTION,
  robots: { index: false, follow: false },
  openGraph: { title: REPORT_TITLE, description: REPORT_DESCRIPTION, type: "article" },
};

export default function Page() {
  return <Nigeria2027PromisesReport />;
}
