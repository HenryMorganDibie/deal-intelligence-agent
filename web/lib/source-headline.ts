/* The headline a deal was reported under, for link previews. Taken from the stored sources only, never written by a
 * model. Kept free of imports so the edge-runtime preview image can use it. */

type Src = { publisher?: string; url?: string; date?: string; title?: string };

export type SourceHeadline = { title: string; publisher: string | null; more: number };

const aggregator = (s: Src) => /news\.google\.com/i.test(s.url ?? "");

/** Aggregators append " - Publisher" to the headline; the publisher is shown separately, so the tail is dropped when
 * it names the publisher, or when the link is an aggregator's and the tail is short. */
function clean(src: Src): string {
  const t = (src.title ?? "").replace(/\s+/g, " ").trim();
  const tail = t.match(/\s[-|–]\s([^-|–]{2,40})$/);
  if (!tail || tail.index === undefined) return t;
  const same = !!src.publisher && tail[1].trim().toLowerCase() === src.publisher.trim().toLowerCase();
  return same || aggregator(src) ? t.slice(0, tail.index).trim() : t;
}

export function truncate(text: string, max: number): string {
  if (text.length <= max) return text;
  const cut = text.slice(0, max - 1);
  return `${cut.slice(0, cut.lastIndexOf(" ") > max * 0.6 ? cut.lastIndexOf(" ") : cut.length).replace(/[\s,;:.-]+$/, "")}…`;
}

/** The earliest report with a real headline, preferring a publisher's own link to an aggregator's. */
export function sourceHeadline(sources: unknown[] | null | undefined): SourceHeadline | null {
  const list = (Array.isArray(sources) ? (sources as Src[]) : []).filter((s) => s && typeof s.title === "string" && s.title.trim().length > 12);
  if (!list.length) return null;
  const ranked = [...list].sort((a, b) => Number(aggregator(a)) - Number(aggregator(b)) || (a.date ?? "9999").localeCompare(b.date ?? "9999"));
  const pick = ranked[0];
  const titles = new Set(list.map((s) => (s.title ?? "").trim().toLowerCase()));
  return { title: clean(pick), publisher: pick.publisher?.trim() || null, more: Math.max(0, titles.size - 1) };
}
