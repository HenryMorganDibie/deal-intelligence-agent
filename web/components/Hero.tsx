import { count, type Pulse, type ShowcaseBrief } from "../lib/pulse";
import { LINKS } from "../lib/site";
import { Greeting } from "./Greeting";
import { HomeStrip } from "./HomeStrip";
import { HeroBrief } from "./HeroBrief";
import { weekCoverageText } from "../lib/weekMarkets";
import { ArrowRight, Container, Reveal } from "./primitives";

function facts(pulse: Pulse | null) {
  return [
    { k: "54", v: "African countries, in their own languages", sub: undefined as string | undefined },
    pulse?.deals.total
      ? {
          k: count(pulse.deals.total),
          v: "reported deals: PE, VC, debt and M&A",
          sub: `${pulse.deals.recent} in the last ${pulse.deals.window_days} days`,
        }
      : { k: "Daily", v: "deal extraction: PE, VC, debt and M&A", sub: undefined as string | undefined },
    { k: "8", v: "signal types, 17 compound-event rules", sub: undefined as string | undefined },
    pulse?.measured.backtest_observations
      ? {
          k: count(pulse.measured.backtest_observations + pulse.measured.live_observations),
          v: "past signals behind every confidence figure",
          sub: undefined as string | undefined,
        }
      : { k: "546", v: "automated tests behind every release", sub: undefined as string | undefined },
  ];
}

// The "New" pill names one thing that really shipped and leaves on its own after NEW_DAYS, so it is never stale.
const WHATS_NEW = { since: "2026-12-15", text: weekCoverageText(), href: "/markets/week" };
const NEW_DAYS = 30;

function whatsNew(now: Date = new Date()) {
  const age = (now.getTime() - Date.parse(`${WHATS_NEW.since}T00:00:00Z`)) / 86_400_000;
  return age >= 0 && age <= NEW_DAYS ? WHATS_NEW : null;
}

export function Hero({ pulse = null, brief = null }: { pulse?: Pulse | null; brief?: ShowcaseBrief | null }) {
  const FACTS = facts(pulse);
  const fresh = whatsNew();
  return (
    <section id="top" aria-labelledby="hero-title" className="noise relative overflow-hidden pb-20 pt-24 sm:pb-24 sm:pt-28">
      <div aria-hidden className="grid-bg absolute inset-0" />
      <div
        aria-hidden
        className="absolute left-1/2 top-[-18rem] h-[36rem] w-[60rem] -translate-x-1/2 rounded-full opacity-60 blur-3xl"
        style={{ background: "radial-gradient(closest-side, rgb(var(--verified-rgb) / 0.14), rgb(var(--explain-rgb) / 0.06) 55%, transparent)" }}
      />

      <Container className="relative grid items-start gap-14 lg:grid-cols-[1.05fr_0.95fr] lg:gap-16">
        <div className="min-w-0">
          <Greeting />
          {fresh && (
            <Reveal>
              <a
                href={fresh.href}
                className="inline-flex items-center gap-2 rounded-full border hairline bg-white/[0.03] py-1 pl-1 pr-3 text-[0.8125rem] text-[color:var(--muted)] transition-colors hover:text-[color:var(--text)]"
              >
                <span className="rounded-full bg-verified/15 px-2 py-0.5 kbd text-[0.6875rem] text-verified">New</span>
                {fresh.text}, with an account
                <ArrowRight />
              </a>
            </Reveal>
          )}

          <Reveal delay={60}>
            <h1 id="hero-title" className={`h1 ${fresh ? "mt-7" : "mt-6"} text-gradient`}>
              Deal signals you can audit.
            </h1>
          </Reveal>

          <Reveal delay={120}>
            <p className="lede mt-7 max-w-xl">
              Private-market deals, companies, investors, listed markets and country risk across all 54 African countries. Every record links to its sources, and every gap is shown.
            </p>
          </Reveal>

          <Reveal delay={180}>
            <div className="mt-9 flex flex-wrap gap-3">
              <a href="/account?next=%2Fbriefs" className="btn btn-primary">
                Run your first brief
                <ArrowRight />
              </a>
              <a href={LINKS.methodology} className="btn btn-ghost">
                Read the methodology
              </a>
            </div>
          </Reveal>

          <Reveal delay={240}>
            <dl className="mt-12 grid grid-cols-2 gap-x-6 gap-y-5 border-t hairline pt-6 sm:grid-cols-4">
              {FACTS.map((f) => (
                <div key={f.v}>
                  <dt className="sr-only">{f.v}</dt>
                  <dd>
                    <span className="block font-display text-xl font-semibold tracking-tight">{f.k}</span>
                    <span className="mt-1 block text-[0.8125rem] leading-snug text-[color:var(--muted)]">{f.v}</span>
                    {f.sub && <span className="block text-[0.75rem] leading-snug text-[color:var(--dim)]">{f.sub}</span>}
                  </dd>
                </div>
              ))}
            </dl>
          </Reveal>
        </div>

        <Reveal delay={200} className="relative min-w-0">
          <div
            aria-hidden
            className="absolute -inset-6 -z-10 rounded-[28px] opacity-70 blur-2xl"
            style={{ background: "radial-gradient(closest-side, rgb(var(--verified-rgb) / 0.10), transparent)" }}
          />
          <HomeStrip />
          <HeroBrief brief={brief} />
        </Reveal>
      </Container>
    </section>
  );
}
