import { reportCard } from "../../../lib/report-og";

export const runtime = "edge";
export const alt = "Health Financing Context for Africa on Deal Intelligence";
export const size = { width: 1200, height: 630 };
export const contentType = "image/png";

export default async function Image() {
  return reportCard("health-finance", false);
}
