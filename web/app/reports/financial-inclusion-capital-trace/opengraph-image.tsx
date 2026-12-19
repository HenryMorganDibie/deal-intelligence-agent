import { reportCard } from "../../../lib/report-og";

export const runtime = "edge";
export const alt = "Nigeria SME Credit: The Last-Mile Proof Gap, a proposal for discussion, on Deal Intelligence";
export const size = { width: 1200, height: 630 };
export const contentType = "image/png";

export default async function Image() {
  return reportCard("financial-inclusion", true);
}
