/* Festive greetings for the home page, on the visitor's own calendar day (YYYY-MM-DD from their clock).
 * Kept apart from national-days.ts on purpose: that list holds only secular, fixed-date national days and a test
 * forbids Christmas in it. These dates are fixed, so no date has to be looked up each year.
 *
 *   25 and 26 December  Merry Christmas        (not shown in markets where 25 December is not a public holiday)
 *   27 to 30 December   Season's greetings     (every market: the days between Boxing Day and New Year's Eve)
 *   31 December         Happy New Year's Eve
 *   1 January           Happy New Year          (every market)
 *
 * A market in the opt-out list simply gets the ordinary time-of-day greeting on the two Christmas days. */

const NO_CHRISTMAS_HOLIDAY = new Set(["EG", "MA", "TN", "DZ"]);

const FIXED: Record<string, { line: string; emoji: string }> = {
  "12-25": { line: "Merry Christmas", emoji: "\u{1F384}" },
  "12-26": { line: "Merry Christmas", emoji: "\u{1F381}" },
  "12-27": { line: "Season's greetings", emoji: "\u2728" },
  "12-28": { line: "Season's greetings", emoji: "\u2728" },
  "12-29": { line: "Season's greetings", emoji: "\u2728" },
  "12-30": { line: "Season's greetings", emoji: "\u2728" },
  "12-31": { line: "Happy New Year's Eve", emoji: "\u{1F942}" },
  "01-01": { line: "Happy New Year", emoji: "\u{1F386}" },
};

function festive(iso2: string | null | undefined, day: string): { line: string; emoji: string } | null {
  if (!/^\d{4}-\d{2}-\d{2}$/.test(day)) return null;
  const f = FIXED[day.slice(5)];
  if (!f) return null;
  if (f.line === "Merry Christmas" && iso2 && NO_CHRISTMAS_HOLIDAY.has(iso2)) return null;
  return f;
}

/** The festive line for a day, with the visitor's first name when there is one, or null on an ordinary day. */
export function seasonalGreeting(iso2: string | null | undefined, day: string, firstName = ""): string | null {
  const f = festive(iso2, day);
  if (!f) return null;
  return firstName ? `${f.line}, ${firstName}` : f.line;
}

/** One emoji for the same days, shown after the line: tree, gift, sparkles, glasses, fireworks. Null when there is no greeting. */
export function seasonalEmoji(iso2: string | null | undefined, day: string): string | null {
  return festive(iso2, day)?.emoji ?? null;
}
