import type { Metadata } from "next";
import { NigeriaCapitalEvidenceReport, NG_REPORT_DESCRIPTION as DESCRIPTION, NG_REPORT_TITLE as TITLE } from "../../../components/reports/NigeriaCapitalEvidenceReport";

export const metadata: Metadata = {
  title: `${TITLE} | Deal Intelligence`,
  description: DESCRIPTION,
  // Readable by anyone with the link; kept out of search results until the owner chooses to list it.
  robots: { index: false, follow: true },
  openGraph: { title: TITLE, description: DESCRIPTION, type: "article" },
};

export default function Page() {
  return <NigeriaCapitalEvidenceReport variant="standard" path="/reports/nigeria-capital-evidence-2026" pdf="/reports/nigeria-capital-evidence-2026-v1.pdf" />;
}
