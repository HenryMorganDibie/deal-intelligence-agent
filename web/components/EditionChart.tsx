import type { EditionVisual } from "../lib/shared-research";

/* The two panels of an edition's chart: how many items sit at each status, and the disclosed value of each.
 * Pure SVG on the page's own tokens, so it follows light and dark mode and scales to a phone. Values are in US
 * dollars, as stored; outlined bars are not secured capital; the panel says the figures are not added up. */

const STATUS_COLOUR: Record<string, string> = {
  Completed: "var(--verified)", Announced: "#7aa7ff", Pending: "#f0b86e", "Financing announced": "#c58bff",
};

export function EditionChart({ visual }: { visual: EditionVisual }) {
  const max = Math.max(...visual.values.map((v) => v.usd), 1);
  const rowH = 34;
  const height = Math.max(visual.values.length, 1) * rowH + 8;
  return (
    <figure className="my-8 rounded-2xl border hairline p-5 sm:p-7" aria-label={visual.title}>
      <figcaption>
        <p className="eyebrow">{visual.title}</p>
        <p className="mt-1 text-xs text-[color:var(--dim)]">{visual.window} | {visual.total} developments | {visual.evidence} sources from {visual.publishers} publishers</p>
      </figcaption>

      <div className="mt-6 grid gap-8 lg:grid-cols-[minmax(0,5fr)_minmax(0,7fr)]">
        <div>
          <p className="text-sm font-semibold">Deal status</p>
          <ul className="mt-3 space-y-3">
            {visual.counts.map((c) => (
              <li key={c.status}>
                <div className="flex items-baseline justify-between text-sm">
                  <span>{c.status}</span><span className="font-semibold tabular-nums">{c.n}</span>
                </div>
                <div className="mt-1 h-2 rounded-full bg-[color:var(--text)]/10">
                  <div className="h-2 rounded-full" style={{ width: `${(c.n / visual.total) * 100}%`, background: STATUS_COLOUR[c.status] ?? "var(--muted)" }} />
                </div>
                <p className="mt-1 text-xs leading-5 text-[color:var(--dim)]">{c.names.join(", ")}</p>
              </li>
            ))}
          </ul>
        </div>

        <div>
          <p className="text-sm font-semibold">Disclosed value, US$</p>
          {visual.values.length === 0 ? (
            <p className="mt-3 text-sm text-[color:var(--muted)]">No item in this edition carries a disclosed amount.</p>
          ) : (
            <svg viewBox={`0 0 560 ${height}`} className="mt-3 w-full" role="img" aria-label="Disclosed value of each development in US dollars">
              {visual.values.map((v, i) => {
                const w = Math.max(4, (v.usd / max) * 250);
                const y = i * rowH + 4;
                const colour = STATUS_COLOUR[v.status] ?? "var(--muted)";
                return (
                  <g key={`${v.name}-${i}`}>
                    <text x={0} y={y + 15} fontSize={12} fill="currentColor">{v.name.length > 26 ? `${v.name.slice(0, 25)}...` : v.name}</text>
                    <text x={0} y={y + 28} fontSize={10} fill="currentColor" opacity={0.55}>{v.place}</text>
                    <rect x={190} y={y + 4} width={w} height={20} rx={3} fill={v.hollow ? "none" : colour} stroke={colour} strokeWidth={v.hollow ? 1.5 : 0} strokeDasharray={v.hollow ? "4 3" : undefined} />
                    <text x={190 + w + 6} y={y + 18} fontSize={12} fill="currentColor" fontWeight={600}>{v.usd_label}{v.local ? ` (${v.local})` : ""}</text>
                  </g>
                );
              })}
            </svg>
          )}
        </div>
      </div>

      <p className="mt-6 border-t hairline pt-4 text-xs leading-5 text-[color:var(--dim)]">
        {visual.note}{visual.undisclosed.length ? ` No disclosed amount: ${visual.undisclosed.join(", ")}.` : ""}
      </p>
    </figure>
  );
}
