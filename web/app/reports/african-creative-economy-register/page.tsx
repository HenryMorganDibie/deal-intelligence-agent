import type { Metadata } from "next";
import {
  CreativeEconomyRegisterReport,
  REPORT_DESCRIPTION,
  REPORT_TITLE,
} from "../../../components/reports/CreativeEconomyRegisterReport";

export const metadata: Metadata = {
  title: `${REPORT_TITLE} | Deal Intelligence`,
  description: REPORT_DESCRIPTION,
  robots: { index: false, follow: true },
  openGraph: { title: REPORT_TITLE, description: REPORT_DESCRIPTION, type: "article" },
};

export default function Page() {
  return <CreativeEconomyRegisterReport variant="proposal" />;
}
