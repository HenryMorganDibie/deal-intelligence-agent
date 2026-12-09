import type { Metadata, Viewport } from "next";
import { Inter, Inter_Tight, JetBrains_Mono } from "next/font/google";
import { OwnerAnalytics } from "../components/OwnerAnalytics";
import { THEME_BOOT } from "../lib/theme";
import { Track } from "../components/Track";
import { SiteBanner } from "../components/SiteBanner";
import { SITE, SOCIAL } from "../lib/site";
import "./globals.css";

const inter = Inter({ subsets: ["latin"], variable: "--font-inter", display: "swap" });
const interTight = Inter_Tight({ subsets: ["latin"], variable: "--font-display", display: "swap" });
const mono = JetBrains_Mono({ subsets: ["latin"], variable: "--font-mono", display: "swap" });

export const metadata: Metadata = {
  ...(SITE.url ? { metadataBase: new URL(SITE.url) } : {}),
  title: SITE.title,
  description: SITE.description,
  applicationName: "Deal Intelligence Agent",
  openGraph: {
    type: "website",
    siteName: "Deal Intelligence Agent",
    title: SITE.title,
    description: SITE.description,
    ...(SITE.url ? { url: SITE.url } : {}),
  },
  twitter: {
    card: "summary_large_image",
    site: SOCIAL.xHandle,
    creator: SOCIAL.xHandle,
    title: SITE.title,
    description: SITE.description,
  },
};

export const viewport: Viewport = {
  themeColor: "#07080a",
  colorScheme: "dark light",
  // Lets the phone tab bar sit above the home indicator (env(safe-area-inset-bottom)).
  viewportFit: "cover",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    // The theme script sets data-theme before hydration, hence suppressHydrationWarning on <html> only.
    <html lang="en" suppressHydrationWarning className={`${inter.variable} ${interTight.variable} ${mono.variable}`}>
      <head>
        <script dangerouslySetInnerHTML={{ __html: THEME_BOOT }} />
      </head>
      <body className="font-sans min-h-screen">
        {children}
        <SiteBanner />
        <OwnerAnalytics />
        <Track />
      </body>
    </html>
  );
}
