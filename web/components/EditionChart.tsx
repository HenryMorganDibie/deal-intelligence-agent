import type { EditionVisual } from "../lib/shared-research";

/* The two panels of an edition's chart: how many items sit at each status, and the disclosed value of each.
 * Pure SVG on the page's own tokens, so it follows light and dark mode and scales to a phone. Values are in US
 * dollars, as stored; outlined bars are not secured capital; the panel says the figures are not added up. */

const STATUS_COLOUR: Record<string, string> = {
  Completed: "var(--verified)", Announced: "#7aa7ff", Pending: "#f0b86e", "Financing announced": "#c58bff",
  Conditional: "#f0b86e", "Facility announced": "#c58bff", "Announced stake": "#7aa7ff", Reported: "#a3a39e", Proposed: "#ff9d8a", Prospective: "#ff9d8a",
  Signed: "#c58bff", Committed: "#7aa7ff", "Financial close": "var(--verified)", "Approval reported": "#f0b86e",
};

export function EditionChart({ visual }: { visual: EditionVisual }) {
  const max = Math.max(...visual.values.map((v) => v.usd), 1);
  const top = Math.max(...visual.counts.map((c) => c.n), 1);
  const rowH = 50;
  const height = Math.max(visual.values.length, 1) * rowH + 8;
  return (
    <figure className="my-10 rounded-2xl border hairline p-5 sm:p-8" aria-label={visual.title}>
      <figcaption>
        <p className="font-display text-xl font-semibold tracking-tight sm:text-2xl">{visual.title}</p>
        <p className="mt-2 text-xs text-[color:var(--muted)]">{visual.window} | {visual.total} developments | {visual.evidence} sources from {visual.publishers} publishers</p>
      </figcaption>

      <div className="mt-8 grid gap-12">
        <div>
          <p className="eyebrow">Deal status</p>
          <ul className="mt-4 space-y-4">
            {visual.counts.map((c) => (
              <li key={c.status}>
                <div className="flex items-end justify-between gap-3">
                  <span className="text-base">{c.status}</span>
                  <span className="text-xl font-semibold leading-none tabular-nums" style={{ color: STATUS_COLOUR[c.status] ?? "var(--text)" }}>{c.n}</span>
                </div>
                <div className="mt-2 h-2 rounded-full bg-[color:var(--text)]/10">
                  <div className="h-2 rounded-full" style={{ width: `${(c.n / top) * 100}%`, background: STATUS_COLOUR[c.status] ?? "var(--muted)" }} />
                </div>
                <p className="mt-2 text-xs leading-5 text-[color:var(--dim)]">{c.names.join(", ")}</p>
              </li>
            ))}
          </ul>
        </div>

        <div>
          <p className="eyebrow">Disclosed value, US$</p>
          {visual.values.length === 0 ? (
            <p className="mt-3 text-base text-[color:var(--muted)]">No item in this edition carries a disclosed amount.</p>
          ) : (
            <svg viewBox={`0 0 560 ${height}`} className="mt-4 w-full" role="img" aria-label="Disclosed value of each development in US dollars">
              {visual.values.map((v, i) => {
                const w = Math.max(10, (v.usd / max) * 150);
                const y = i * rowH + 4;
                const colour = STATUS_COLOUR[v.status] ?? "var(--muted)";
                return (
                  <g key={`${v.name}-${i}`}>
                    <text x={0} y={y + 18} fontSize={16} fontWeight={500} fill="currentColor">{v.name.length > 22 ? `${v.name.slice(0, 21)}...` : v.name}</text>
                    <text x={0} y={y + 35} fontSize={13} fill="currentColor" opacity={0.7}>{v.place} | {v.status.toLowerCase()}</text>
                    <rect x={228} y={y + 15} width={w} height={14} rx={2} fill={colour} fillOpacity={v.hollow ? 0.08 : 0.9} stroke={colour} strokeWidth={v.hollow ? 1.5 : 0} strokeDasharray={v.hollow ? "5 4" : undefined} />
                    <text x={228 + w + 10} y={y + 29} fontSize={16} fontWeight={500} fill="currentColor">{v.usd_label}{v.local ? ` (${v.local})` : ""}</text>
                  </g>
                );
              })}
            </svg>
          )}
        </div>
      </div>

      <p className="mt-8 border-t hairline pt-4 text-xs leading-6 text-[color:var(--dim)]">
        {visual.note}{visual.undisclosed.length ? ` No disclosed amount: ${visual.undisclosed.join(", ")}.` : ""}
      </p>
    </figure>
  );
}
