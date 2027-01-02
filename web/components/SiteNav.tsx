"use client";

import { useEffect, useRef, useState } from "react";
import { Container, LogoMark } from "./primitives";
import { ThemeToggle } from "./ThemeToggle";

const NAV = [
  { href: "/platform", label: "Platform" },
  { href: "/how-it-works", label: "How it works" },
  { href: "/attribution", label: "Attribution" },
  { href: "/coverage", label: "Coverage" },
  { href: "/insights", label: "Insights" },
  { href: "/example", label: "Example" },
  { href: "/pricing", label: "Pricing" },
  { href: "/contact", label: "Contact" },
];

export function SiteNav() {
  // Sign in goes through sign-in to the app's Deals page: a signed-in visitor is forwarded straight on, and a
  // signed-out one signs in first instead of landing on the public deals list, which looks like the app but is not.
  // Public navigation stays independent of account and subscription lookups.
  const appHref = "/account?next=%2Fdeals";
  // Sign-up is visible at every width: most first visits from a newsletter or a shared link are on a phone.
  const signUpHref = "/account?mode=sign-up&next=%2Fdeals";
  const [scrolled, setScrolled] = useState(false);
  const [open, setOpen] = useState(false);
  const headerRef = useRef<HTMLElement>(null);

  useEffect(() => {
    const onScroll = () => setScrolled(window.scrollY > 8);
    onScroll();
    window.addEventListener("scroll", onScroll, { passive: true });
    return () => window.removeEventListener("scroll", onScroll);
  }, []);

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => e.key === "Escape" && setOpen(false);
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, []);

  // A tap or click anywhere outside the header closes the phone menu. Taps inside it (the links, and the menu
  // button, which toggles) are left alone.
  useEffect(() => {
    if (!open) return;
    const onPointer = (e: PointerEvent) => {
      if (headerRef.current && !headerRef.current.contains(e.target as Node)) setOpen(false);
    };
    document.addEventListener("pointerdown", onPointer);
    return () => document.removeEventListener("pointerdown", onPointer);
  }, [open]);

  return (
    <header
      ref={headerRef}
      className={`print-hide fixed inset-x-0 top-0 z-50 transition-colors duration-300 ${
        scrolled || open ? "border-b hairline bg-ink/80 backdrop-blur-xl" : "border-b border-transparent"
      }`}
    >
      <Container className="flex h-16 items-center justify-between">
        <a href="/#top" className="flex items-center gap-2.5 text-[0.9375rem] font-medium tracking-tight">
          <LogoMark />
          <span>Deal Intelligence</span>
        </a>

        <nav aria-label="Primary" className="hidden items-center gap-5 lg:flex">
          {NAV.map((n) => (
            <a key={n.href} href={n.href} className="text-sm text-[color:var(--muted)] transition-colors hover:text-[color:var(--text)]">
              {n.label}
            </a>
          ))}
        </nav>

        <div className="flex items-center gap-2 print-hide">
          <ThemeToggle />
          <a href={appHref} className="btn btn-ghost hidden h-9 px-3.5 text-sm sm:inline-flex">
            Sign in
          </a>
          <a href={signUpHref} className="btn btn-primary h-9 px-3 text-sm sm:px-3.5">
            Sign up
          </a>
          <button
            type="button"
            className="btn btn-ghost h-9 w-9 p-0 lg:hidden"
            aria-expanded={open}
            aria-controls="mobile-nav"
            aria-label={open ? "Close menu" : "Open menu"}
            onClick={() => setOpen((v) => !v)}
          >
            <svg aria-hidden viewBox="0 0 16 16" className="h-4 w-4" fill="none">
              {open ? (
                <path d="M4 4l8 8M12 4l-8 8" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" />
              ) : (
                <path d="M2.5 5h11M2.5 11h11" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" />
              )}
            </svg>
          </button>
        </div>
      </Container>

      {open && (
        <nav id="mobile-nav" aria-label="Mobile" className="border-t hairline lg:hidden">
          <Container className="flex flex-col py-3">
            {NAV.map((n) => (
              <a
                key={n.href}
                href={n.href}
                onClick={() => setOpen(false)}
                className="py-3 text-[0.9375rem] text-[color:var(--muted)] hover:text-[color:var(--text)]"
              >
                {n.label}
              </a>
            ))}
            <div className="mt-2 flex gap-2 pb-2">
              <a href={appHref} className="btn btn-ghost h-10 flex-1 text-sm">
                Sign in
              </a>
              <a href={signUpHref} className="btn btn-primary h-10 flex-1 text-sm">
                Sign up free
              </a>
            </div>
          </Container>
        </nav>
      )}
    </header>
  );
}
