/* The "New" pill on the home page. Each launch has the date it shipped; the pill shows the newest launch that is
 * still inside its window and nothing when none is, so it never goes stale and comes back on its own when a new
 * launch is added to the list in components/Hero.tsx (one line: since, text, href). */

export type Launch = { since: string; text: string; href: string };

/** How many days a launch stays "new". */
export const NEW_DAYS = 30;

/** The newest launch that is between 0 and `days` days old at `now`, or null. A launch dated in the future, or with
 * a date that cannot be read, is skipped. When two launches share a date the one listed first wins. */
export function currentLaunch(launches: readonly Launch[], now: Date = new Date(), days: number = NEW_DAYS): Launch | null {
  let best: Launch | null = null;
  let bestSince = -Infinity;
  for (const launch of launches) {
    const since = Date.parse(`${launch.since}T00:00:00Z`);
    if (Number.isNaN(since)) continue;
    const age = (now.getTime() - since) / 86_400_000;
    if (age < 0 || age > days) continue;
    if (since > bestSince) {
      best = launch;
      bestSince = since;
    }
  }
  return best;
}
