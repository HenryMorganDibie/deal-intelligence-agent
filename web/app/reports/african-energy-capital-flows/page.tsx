import type { Metadata } from "next";
import { EnergyCapitalFlowsReport, REPORT_DESCRIPTION as DESCRIPTION, REPORT_TITLE as TITLE } from "../../../components/reports/EnergyCapitalFlowsReport";

export const metadata: Metadata = {
  title: `${TITLE} | Deal Intelligence`,
  description: DESCRIPTION,
  // Readable by anyone with the link; kept out of search results until the owner chooses to list it.
  robots: { index: false, follow: true },
  openGraph: { title: TITLE, description: DESCRIPTION, type: "article" },
};

export default function Page() {
  return <EnergyCapitalFlowsReport variant="proposal" path="/reports/african-energy-capital-flows" pdf="/reports/african-energy-capital-flows-v3.pdf" />;
}
