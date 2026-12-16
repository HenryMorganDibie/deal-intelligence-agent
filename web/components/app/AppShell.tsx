"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { useEffect, useRef, type ReactNode } from "react";
import { LINKS, SOCIAL } from "../../lib/site";
import { linkPartnerToAccount, setInApp } from "../../lib/tracking";
import { Container, LogoMark } from "../primitives";
import { AccountMenu } from "./AccountMenu";
import { InviteLinks } from "./InviteLinks";
import { ThemeToggle } from "../ThemeToggle";

// Deals first: it is where "Open app" lands and what a first visit should see. Briefs and research, which run
// the language model, follow the live data.
const NAV: [string, string][] = [
  ["/deals", "Deals"],
  ["/markets", "Markets"],
  ["/investors", "Investors"],
  ["/companies", "Companies"],
  ["/countries", "Countries"],
  ["/briefs", "Briefs"],
  ["/research", "Research"],
  ["/watchlists", "Alerts"],
];

// Line icons for the phone tab bar (24px grid, drawn with currentColor).
const ICONS: Record<string, ReactNode> = {
  "/briefs": <><path d="M7 3h7l5 5v13H7z" /><path d="M14 3v5h5M10 13h6M10 17h6" /></>,
  "/research": <><circle cx="11" cy="11" r="6" /><path d="m20 20-4.5-4.5" /></>,
  "/markets": <><path d="M4 19h16" /><path d="m5 15 4-4 3 3 6-7" /><path d="M15 7h3v3" /></>,
  "/deals": <><path d="M7 7h11l-3-3M17 17H6l3 3" /></>,
  "/investors": <><circle cx="9" cy="8" r="3" /><path d="M3.5 19a5.5 5.5 0 0 1 11 0" /><path d="M16 5.5a3 3 0 0 1 0 5.5M17.5 14a5.5 5.5 0 0 1 3 5" /></>,
  "/companies": <><path d="M4 21V5l8-2v18M12 9l8 2v10M3 21h18" /><path d="M7.5 8h1M7.5 12h1M7.5 16h1M15.5 14h1M15.5 17.5h1" /></>,
  "/countries": <><circle cx="12" cy="12" r="9" /><path d="M3 12h18M12 3a14 14 0 0 1 0 18M12 3a14 14 0 0 0 0 18" /></>,
  "/watchlists": <><path d="M6 16V11a6 6 0 0 1 12 0v5l2 2H4z" /><path d="M10 20a2 2 0 0 0 4 0" /></>,
};

const isActive = (pathname: string, href: string) =>
  href === "/briefs" ? pathname.startsWith("/briefs") || pathname.startsWith("/market-briefs") : pathname.startsWith(href);

/** Phone navigation: a bottom tab bar within thumb reach that slides sideways to show every section. */
function MobileTabs({ pathname }: { pathname: string }) {
  const bar = useRef<HTMLUListElement>(null);
  useEffect(() => {
    // Keep the current section in view when it sits beyond the visible tabs.
    bar.current?.querySelector<HTMLElement>("[aria-current=page]")?.scrollIntoView({ inline: "center", block: "nearest" });
  }, [pathname]);
  return (
    <nav
      aria-label="App sections"
      className="fixed inset-x-0 bottom-0 z-40 border-t hairline bg-ink/[0.97] backdrop-blur-xl md:hidden"
      style={{ paddingBottom: "env(safe-area-inset-bottom)" }}
    >
      <div className="relative">
        <ul ref={bar} className="flex snap-x snap-mandatory overflow-x-auto overscroll-x-contain px-1 [scrollbar-width:none] [&::-webkit-scrollbar]:hidden">
          {NAV.map(([href, label]) => {
            const active = isActive(pathname, href);
            return (
              <li key={href} className="shrink-0 snap-start">
                <Link
                  href={href}
                  aria-current={active ? "page" : undefined}
                  className={`flex h-16 w-[5.4rem] flex-col items-center justify-center gap-1 text-[0.6875rem] transition-colors ${
                    active ? "text-[color:var(--text)]" : "text-[color:var(--muted)]"
                  }`}
                >
                  <span className={`grid h-7 w-12 place-items-center rounded-full transition-colors ${active ? "bg-verified/15 text-verified" : ""}`}>
                    <svg aria-hidden viewBox="0 0 24 24" className="h-[1.3rem] w-[1.3rem]" fill="none" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" strokeLinejoin="round">
                      {ICONS[href]}
                    </svg>
                  </span>
                  {label}
                </Link>
              </li>
            );
          })}
        </ul>
        {/* A soft edge says there is more to slide to. */}
        <div aria-hidden className="pointer-events-none absolute inset-y-0 right-0 w-8 bg-gradient-to-l from-ink to-transparent" />
      </div>
    </nav>
  );
}

const QUALITY_LINKS: [string, string][] = [
  ["/coverage", "Coverage"],
  ["/evaluation", "Evaluation"],
  [LINKS.methodology, "Methodology"],
];

/** The Data & Quality menu. A bare <details> stays open until its own summary is tapped; this one also closes on a
 * tap or click anywhere else, on Escape, when a link inside it is chosen, and when the page changes. */
function QualityMenu({ pathname, active }: { pathname: string; active: boolean }) {
  const box = useRef<HTMLDetailsElement>(null);
  const close = () => { if (box.current?.open) box.current.open = false; };
  useEffect(close, [pathname]);
  useEffect(() => {
    const onOutside = (e: Event) => { if (box.current && !box.current.contains(e.target as Node)) close(); };
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape" && box.current?.open) { close(); box.current.querySelector("summary")?.focus(); }
    };
    document.addEventListener("pointerdown", onOutside);
    document.addEventListener("keydown", onKey);
    return () => { document.removeEventListener("pointerdown", onOutside); document.removeEventListener("keydown", onKey); };
  }, []);
  return (
    <details ref={box} className="relative shrink-0">
      <summary
        className={`btn btn-ghost flex h-8 cursor-pointer list-none items-center gap-2 px-3 text-[0.8125rem] [&::-webkit-details-marker]:hidden ${
          active ? "text-[color:var(--text)]" : ""
        }`}
        aria-label="Open Data and Quality menu"
      >
        Data &amp; Quality
        <span aria-hidden="true" className="text-xs">⌄</span>
      </summary>
      <nav
        aria-label="Data and quality"
        className="absolute right-0 top-full mt-2 w-52 rounded-xl border hairline bg-raised/[0.98] p-2 shadow-xl"
      >
        {QUALITY_LINKS.map(([href, label]) => {
          const here = pathname === href || (href !== "/methodology" && pathname.startsWith(href));
          return (
            <Link
              key={href}
              href={href}
              onClick={close}
              aria-current={here ? "page" : undefined}
              className={`block rounded-lg px-3 py-2 text-sm transition-colors ${
                here
                  ? "bg-white/[0.06] text-[color:var(--text)]"
                  : "text-[color:var(--muted)] hover:bg-white/[0.04] hover:text-[color:var(--text)]"
              }`}
            >
              {label}
            </Link>
          );
        })}
      </nav>
    </details>
  );
}

export function AppShell({ children }: { children: ReactNode }) {
  const pathname = usePathname();
  // Marked during render, so the page view recorded in the same commit counts as app use; cleared on leaving.
  setInApp(true);
  useEffect(() => () => setInApp(false), []);
  useEffect(() => { linkPartnerToAccount(); }, []);
  const qualityActive = QUALITY_LINKS.some(([href]) =>
    href === "/" ? pathname === href : pathname.startsWith(href),
  );

  return (
    <>
      <header className="sticky top-0 z-40 border-b hairline bg-ink/85 backdrop-blur-xl">
        <Container className="flex h-14 items-center justify-between gap-4">
          <div className="flex min-w-0 items-center gap-6">
            <Link href="/" title="Home page" className="flex shrink-0 items-center gap-2.5 text-[0.9375rem] font-medium tracking-tight">
              <LogoMark />
              <span className="hidden sm:inline">Deal Intelligence</span>
            </Link>
            <nav aria-label="App" className="-mx-1 hidden min-w-0 gap-4 overflow-x-auto px-1 [scrollbar-width:none] md:flex">
              {NAV.map(([href, label]) => {
                const active = isActive(pathname, href);
                return (
                  <Link
                    key={href}
                    href={href}
                    aria-current={active ? "page" : undefined}
                    className={`whitespace-nowrap text-sm transition-colors ${
                      active ? "text-[color:var(--text)]" : "text-[color:var(--muted)] hover:text-[color:var(--text)]"
                    }`}
                  >
                    {label}
                  </Link>
                );
              })}
            </nav>
          </div>
          <div className="flex shrink-0 items-center gap-2">
            <QualityMenu pathname={pathname} active={qualityActive} />
            <ThemeToggle />
            <AccountMenu />
          </div>
        </Container>
      </header>
      <main id="main">{children}</main>
      <footer className="border-t hairline pb-[calc(5rem+env(safe-area-inset-bottom))] pt-6 md:pb-8">
        <Container>
          <div className="space-y-2">
          <InviteLinks />
          <p className="flex flex-wrap items-center gap-x-3 gap-y-1 text-[0.8125rem] text-[color:var(--muted)]">
            <span>Follow Deal Intelligence</span>
            <a
              href={SOCIAL.linkedin}
              target="_blank"
              rel="noopener noreferrer"
              className="underline-offset-2 hover:text-[color:var(--text)] hover:underline"
            >
              LinkedIn
            </a>
            <a
              href={SOCIAL.x}
              target="_blank"
              rel="noopener noreferrer"
              className="underline-offset-2 hover:text-[color:var(--text)] hover:underline"
            >
              X
            </a>
          </p>
          </div>
        </Container>
      </footer>
      <MobileTabs pathname={pathname} />
    </>
  );
}
