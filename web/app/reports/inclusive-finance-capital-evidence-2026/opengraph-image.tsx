import { reportCard } from "../../../lib/report-og";

export const runtime = "edge";
export const alt = "Inclusive Finance Capital Evidence Report on Deal Intelligence";
export const size = { width: 1200, height: 630 };
export const contentType = "image/png";

export default async function Image() {
  return reportCard("inclusion", false);
}
