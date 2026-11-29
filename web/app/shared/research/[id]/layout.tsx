import type { Metadata } from "next";

export const metadata: Metadata = {
  title: "Shared research | Deal Intelligence",
  robots: { index: false, follow: false },
};

export default function SharedResearchLayout({ children }: { children: React.ReactNode }) {
  return children;
}
