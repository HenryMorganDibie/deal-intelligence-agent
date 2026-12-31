import type { Metadata } from "next";
import { ChildNutritionFundReport, REPORT_DESCRIPTION, REPORT_TITLE } from "../../../components/reports/ChildNutritionFundReport";

export const metadata: Metadata = {
  title: `Proposal: ${REPORT_TITLE} | Deal Intelligence`,
  description: REPORT_DESCRIPTION,
  robots: { index: false, follow: false },
  openGraph: { title: `Proposal: ${REPORT_TITLE}`, description: REPORT_DESCRIPTION, type: "article" },
};

export default function Page() {
  return <ChildNutritionFundReport variant="proposal" />;
}
