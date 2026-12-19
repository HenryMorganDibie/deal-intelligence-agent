import { reportCard } from "../../../lib/report-og";

export const runtime = "edge";
export const alt = "Africa fund managers in 2027: selective recovery and the LP test";
export const size = { width: 1200, height: 630 };
export const contentType = "image/png";

export default async function Image() {
  return reportCard("fund-managers", false);
}
