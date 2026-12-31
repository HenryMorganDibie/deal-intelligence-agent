import type { Metadata } from "next";
import { ChildNutritionFundReport, REPORT_DESCRIPTION, REPORT_TITLE } from "../../../components/reports/ChildNutritionFundReport";

// Not indexed until the report is approved for publication.
export const metadata: Metadata = {
  title: `${REPORT_TITLE} | Deal Intelligence`,
  description: REPORT_DESCRIPTION,
  alternates: { canonical: "/reports/nigeria-child-nutrition-fund-2026" },
  robots: { index: false, follow: false },
  openGraph: { title: REPORT_TITLE, description: REPORT_DESCRIPTION, type: "article" },
};

export default function Page() {
  return <ChildNutritionFundReport variant="standard" />;
}
