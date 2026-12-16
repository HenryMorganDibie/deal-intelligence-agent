import publishers from "../data/publishers.json";
import { Container } from "./primitives";

// Every publisher and source the collector reads. The list is generated from the collector's own configuration
// (scripts/export_publishers.py), so a feed added there appears here after the next export.
// A source listed under two headings (SEC Nigeria, IMF Sub-Saharan Africa) is shown, and counted, once.
const seen = new Set<string>();
const once = (names: string[]) => names.filter((n) => !seen.has(n.toLowerCase()) && !!seen.add(n.toLowerCase()));
const OFFICIAL = once(publishers.official);
const GLOBAL_PRESS = once(publishers.global_press);
const NEWS = once(publishers.news);
const PRIVATE_CAPITAL = once(publishers.private_capital);
const SOURCES: string[] = [...OFFICIAL, ...GLOBAL_PRESS, ...NEWS, ...PRIVATE_CAPITAL];
// About 2.4 seconds per name keeps the scroll readable however many sources there are.
const SECONDS = Math.round(SOURCES.length * 2.4);

export function SourceMarquee() {
  const row = [...SOURCES, ...SOURCES];
  return (
    <div className="border-y hairline bg-[color:var(--raised)] py-5">
      <Container>
        <p className="eyebrow mb-4 text-center">
          Read every run, credited by publisher: {NEWS.length} news publishers, {PRIVATE_CAPITAL.length} private-capital and development-finance sources, and official filings
        </p>
      </Container>
      <div className="marquee overflow-hidden" aria-label={`Data sources: ${SOURCES.join(", ")}`}>
        <ul className="marquee-track flex w-max gap-10 whitespace-nowrap" style={{ animationDuration: `${SECONDS}s` }}>
          {row.map((s, i) => (
            <li key={`${s}-${i}`} aria-hidden={i >= SOURCES.length} className="kbd text-[0.8125rem] text-[color:var(--muted)]">
              <span className="mr-10 text-white/15">/</span>
              {s}
            </li>
          ))}
        </ul>
      </div>
    </div>
  );
}
