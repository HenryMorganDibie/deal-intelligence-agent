import type { ReactNode } from "react";

export type ReportBlock =
  | { t: "cover"; title: string; sub: string; byline: string; scope: string }
  | { t: "h"; l: 1 | 2; x: string }
  | { t: "p"; x: string; note: boolean }
  | { t: "ul"; items: string[] }
  | { t: "table"; rows: string[][]; right: number[]; header: boolean }
  | { t: "bars"; title: string; rows: { label: string; value: number; display: string }[] }
  | { t: "pb" };

/** The generated text carries only <b> emphasis. Render it as elements, never as raw HTML. */
function Rich({ text }: { text: string }) {
  const parts = text.split(/(<b>.*?<\/b>)/g).filter(Boolean);
  return (
    <>
      {parts.map((part, i) =>
        part.startsWith("<b>") ? (
          <strong key={i} className="font-semibold text-[color:var(--text)]">{part.slice(3, -4)}</strong>
        ) : (
          <span key={i}>{part}</span>
        ),
      )}
    </>
  );
}

function slug(text: string) {
  return text.toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, "");
}

function Table({ rows, right, header }: { rows: string[][]; right: number[]; header: boolean }) {
  const head: string[] | null = header ? (rows[0] ?? null) : null;
  const body = header ? rows.slice(1) : rows;
  const cols = rows[0]?.length ?? 0;
  const wide = cols >= 6;
  return (
    <div className="overflow-x-auto rounded-xl border hairline">
      <table className={`w-full border-collapse text-left text-[0.8125rem] tabular-nums ${wide ? "min-w-[760px]" : cols >= 4 ? "min-w-[520px]" : ""}`}>
        {head && (
          <thead>
            <tr className="border-b hairline text-[0.68rem] uppercase tracking-[0.1em] text-[color:var(--dim)]">
              {head.map((cell, j) => (
                <th key={j} scope="col" className={`px-3 py-2.5 font-medium ${right.includes(j) ? "text-right" : ""}`}>{cell}</th>
              ))}
            </tr>
          </thead>
        )}
        <tbody>
          {body.map((row, i) => (
            <tr key={i} className="border-b hairline align-top last:border-b-0">
              {row.map((cell, j) => (
                <td key={j} className={`px-3 py-2 leading-5 ${right.includes(j) ? "text-right" : ""} ${j === 0 ? "text-[color:var(--text)]" : ""}`}>
                  <Rich text={cell} />
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

export function renderBlocks(blocks: ReportBlock[]): ReactNode[] {
  const out: ReactNode[] = [];
  blocks.forEach((b, i) => {
    if (b.t === "cover" || b.t === "pb") return;
    if (b.t === "h") {
      if (b.l === 1) {
        out.push(
          <h2 key={i} id={slug(b.x)} className="h3 mt-14 scroll-mt-24 border-t hairline pt-10 text-[1.375rem]">{b.x}</h2>,
        );
      } else {
        out.push(<h3 key={i} id={slug(b.x)} className="mt-8 scroll-mt-24 text-lg font-medium text-[color:var(--text)]">{b.x}</h3>);
      }
      return;
    }
    if (b.t === "p") {
      out.push(
        <p key={i} className={b.note ? "mt-3 text-xs leading-5 text-[color:var(--dim)]" : "mt-4 max-w-3xl text-[0.9375rem] leading-relaxed text-[color:var(--muted)]"}>
          <Rich text={b.x} />
        </p>,
      );
      return;
    }
    if (b.t === "ul") {
      out.push(
        <ul key={i} className="mt-4 max-w-3xl list-disc space-y-2 pl-5 text-[0.9375rem] leading-relaxed text-[color:var(--muted)] marker:text-[color:var(--dim)]">
          {b.items.map((it, j) => (
            <li key={j} className="[overflow-wrap:anywhere]"><Rich text={it} /></li>
          ))}
        </ul>,
      );
      return;
    }
    if (b.t === "bars") {
      const max = Math.max(...b.rows.map((r) => r.value), 1);
      out.push(
        <figure key={i} className="mt-4 max-w-3xl rounded-xl border hairline p-4">
          <figcaption className="text-xs font-medium uppercase tracking-[0.1em] text-[color:var(--dim)]">{b.title}</figcaption>
          <ul className="mt-3 space-y-2">
            {b.rows.map((r) => (
              <li key={r.label} className="grid grid-cols-[minmax(0,9rem)_minmax(0,1fr)_auto] items-center gap-3 text-[0.8125rem] tabular-nums">
                <span className="truncate text-[color:var(--muted)]">{r.label}</span>
                <span className="h-2.5 rounded-sm bg-[color:var(--line)]" role="img" aria-label={`${r.label}: ${r.display}`}>
                  <span className="block h-full rounded-sm bg-[color:var(--accent,#1f6f5c)]" style={{ width: `${Math.max((r.value / max) * 100, 1)}%` }} />
                </span>
                <span className="text-right text-[color:var(--text)]">{r.display}</span>
              </li>
            ))}
          </ul>
        </figure>,
      );
      return;
    }
    out.push(<div key={i} className="mt-4"><Table rows={b.rows} right={b.right} header={b.header} /></div>);
  });
  return out;
}
