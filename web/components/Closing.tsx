import { BUSINESS } from "../lib/legal";
import { CONTACT_EMAIL, LINKS, SOCIAL } from "../lib/site";
import { ArrowRight, Container, LogoMark, Reveal } from "./primitives";

export function FinalCta() {
  return (
    <section aria-labelledby="cta-title" className="noise relative overflow-hidden border-t hairline py-20 sm:py-24">
      <div aria-hidden className="grid-bg absolute inset-0 opacity-70" />
      <div
        aria-hidden
        className="absolute bottom-[-20rem] left-1/2 h-[34rem] w-[56rem] -translate-x-1/2 rounded-full blur-3xl"
        style={{ background: "radial-gradient(closest-side, rgb(var(--verified-rgb) / 0.12), rgb(var(--explain-rgb) / 0.05) 55%, transparent)" }}
      />
      <Container className="relative text-center">
        <Reveal>
          <h2 id="cta-title" className="h1 mx-auto max-w-4xl text-gradient">
            Show your work.
          </h2>
        </Reveal>
        <Reveal delay={80}>
          <p className="lede mx-auto mt-6 max-w-xl">
            Run a brief on a company you know well, then check every line of it against the sources. That is the test.
          </p>
        </Reveal>
        <Reveal delay={160}>
          <div className="mt-10 flex flex-wrap justify-center gap-3">
            <a href="/account?next=%2Fbriefs" className="btn btn-primary">
              Run your first brief
              <ArrowRight />
            </a>
            <a href={LINKS.contact} className="btn btn-ghost">
              Request a demo or pilot
            </a>
            <a href={LINKS.evaluation} className="btn btn-ghost">
              See how often it was right
            </a>
          </div>
        </Reveal>
      </Container>
    </section>
  );
}

export function SiteFooter() {
  const cols = [
    {
      title: "Product",
      links: [
        { label: "Platform", href: "/platform" },
        { label: "How it works", href: "/how-it-works" },
        { label: "Attribution", href: "/attribution" },
        { label: "Coverage", href: "/coverage" },
        { label: "Example brief", href: "/example" },
        { label: "Open the app", href: "/account?next=%2Fdeals" },
      ],
    },
    {
      title: "Evidence",
      links: [
        { label: "Methodology", href: LINKS.methodology },
        { label: "Evaluation", href: LINKS.evaluation },
        { label: "Insights", href: "/insights" },
        { label: "All research reports", href: "/reports" },
        { label: "Coverage by country", href: "/coverage" },
        { label: "Known limits", href: "/limits" },
        { label: "Pricing", href: "/pricing" },
        { label: "API and integrations", href: "/developers" },
      ],
    },
    {
      title: "Contact",
      links: [
        { label: "Request a demo", href: `${LINKS.contact}?topic=demo#form` },
        { label: "Discuss a pilot", href: `${LINKS.contact}?topic=pilot#form` },
        { label: "All contact options", href: LINKS.contact },
        { label: CONTACT_EMAIL, href: `${LINKS.contact}#form` },
      ],
    },
  ];

  return (
    <footer className="print-hide border-t hairline py-14">
      <div className="mx-auto grid w-full max-w-page gap-10 px-4 sm:px-6 md:grid-cols-[1.4fr_repeat(3,1fr)] lg:px-8">
        <div>
          <a href="/#top" className="flex items-center gap-2.5 text-[0.9375rem] font-medium">
            <LogoMark />
            Deal Intelligence
          </a>
          <p className="mt-4 max-w-xs text-[0.8125rem] leading-relaxed text-[color:var(--muted)]">
            Deal intelligence for African markets. Research tooling, not investment advice.
          </p>
          <p className="eyebrow mt-5">Follow us</p>
          <ul className="mt-3 flex items-center gap-3" aria-label="Deal Intelligence on social media">
            <li>
              <a
                href={SOCIAL.linkedin}
                target="_blank"
                rel="noopener noreferrer"
                aria-label="Deal Intelligence on LinkedIn (opens in a new tab)"
                className="grid h-9 w-9 place-items-center rounded-full border hairline text-[color:var(--muted)] transition-colors hover:text-[color:var(--text)]"
              >
                <svg viewBox="0 0 24 24" className="h-4 w-4" fill="currentColor" aria-hidden>
                  <path d="M4.98 3.5a2.5 2.5 0 1 1 0 5 2.5 2.5 0 0 1 0-5ZM3 9.75h4v11.5H3V9.75Zm6.5 0h3.83v1.57h.05c.53-1 1.84-2.07 3.79-2.07 4.05 0 4.8 2.66 4.8 6.12v5.88h-4v-5.21c0-1.24-.02-2.84-1.73-2.84-1.73 0-2 1.35-2 2.75v5.3h-4V9.75Z" />
                </svg>
              </a>
            </li>
            <li>
              <a
                href={SOCIAL.x}
                target="_blank"
                rel="noopener noreferrer"
                aria-label="Deal Intelligence on X (opens in a new tab)"
                className="grid h-9 w-9 place-items-center rounded-full border hairline text-[color:var(--muted)] transition-colors hover:text-[color:var(--text)]"
              >
                <svg viewBox="0 0 24 24" className="h-4 w-4" fill="currentColor" aria-hidden>
                  <path d="M17.75 3h3.08l-6.73 7.69L22 21h-6.2l-4.85-6.34L5.4 21H2.32l7.2-8.23L1.9 3h6.36l4.38 5.8L17.75 3Zm-1.08 16.15h1.71L7.4 4.75H5.56l11.11 14.4Z" />
                </svg>
              </a>
            </li>
          </ul>
        </div>
        {cols.map((c) => (
          <nav key={c.title} aria-label={c.title}>
            <p className="eyebrow">{c.title}</p>
            <ul className="mt-3">
              {c.links.map((l) => (
                <li key={l.label}>
                  <a
                      href={l.href}
                      {...(l.href.startsWith("http") ? { target: "_blank", rel: "noreferrer" } : {})}
                      className="block break-words py-2 text-[0.875rem] text-[color:var(--muted)] transition-colors hover:text-[color:var(--text)]"
                    >
                      {l.label}
                    </a>
                </li>
              ))}
            </ul>
          </nav>
        ))}
      </div>
      <div className="mx-auto mt-12 flex w-full max-w-page flex-wrap justify-between gap-3 px-4 text-[0.75rem] text-[color:var(--dim)] sm:px-6 lg:px-8">
        <span>
          © {new Date().getFullYear()} Deal Intelligence{BUSINESS.postalAddress ? `, ${BUSINESS.postalAddress}` : ""}
          <span className="mx-2" aria-hidden>·</span><a href="/terms" className="inline-block py-2 hover:text-[color:var(--text)]">Terms</a>
          <span className="mx-2" aria-hidden>·</span><a href="/privacy" className="inline-block py-2 hover:text-[color:var(--text)]">Privacy</a>
          <span className="mx-2" aria-hidden>·</span><a href="/copyright" className="inline-block py-2 hover:text-[color:var(--text)]">Copyright and DMCA</a>
        </span>
        <span className="kbd">Source-linked research. Evidence you can inspect. Uncertainty flagged.</span>
      </div>
    </footer>
  );
}
