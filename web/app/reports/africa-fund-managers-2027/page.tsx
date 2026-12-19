import type { Metadata } from "next";
import {
  FundManagers2027Report,
  REPORT_DESCRIPTION,
  REPORT_TITLE,
} from "../../../components/reports/FundManagers2027Report";

export const metadata: Metadata = {
  title: `${REPORT_TITLE} | Deal Intelligence`,
  description: REPORT_DESCRIPTION,
  robots: { index: false, follow: true },
  openGraph: { title: REPORT_TITLE, description: REPORT_DESCRIPTION, type: "article" },
};

export default function Page() {
  return <FundManagers2027Report />;
}
