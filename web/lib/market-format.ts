/** Number formats shared by the homepage markets section (server) and its tiles (client). */
export function pct(v: number | null | undefined, digits = 1): string {
  if (v == null || !Number.isFinite(v)) return "n/a";
  return `${v > 0 ? "+" : ""}${(v * 100).toFixed(digits)}%`;
}
export function tone(v: number | null | undefined): string {
  return v == null || v === 0 ? "text-[color:var(--muted)]" : v > 0 ? "text-verified" : "text-risk";
}
