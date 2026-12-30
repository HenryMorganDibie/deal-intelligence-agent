import type { Metadata } from "next";
import { CorporateActionsReport, REPORT_DESCRIPTION, REPORT_TITLE } from "../../../components/reports/CorporateActionsReport";

export const metadata: Metadata = {
  title: `${REPORT_TITLE} | Deal Intelligence`,
  description: REPORT_DESCRIPTION,
  alternates: { canonical: "/reports/ngx-corporate-actions-2026" },
  robots: { index: true, follow: true },
  openGraph: { title: REPORT_TITLE, description: REPORT_DESCRIPTION, type: "article" },
  twitter: { card: "summary_large_image", title: REPORT_TITLE, description: REPORT_DESCRIPTION },
};

export default function Page() {
  return <CorporateActionsReport variant="standard" />;
}
