/* Festive greetings for the home page, on the visitor's own calendar day (YYYY-MM-DD from their clock).
 * Kept apart from national-days.ts on purpose: that list holds only secular, fixed-date national days and a test
 * forbids Christmas in it. These four dates are fixed, so no date has to be looked up each year.
 *
 *   25 and 26 December  Merry Christmas        (not shown in markets where 25 December is not a public holiday)
 *   31 December         Happy New Year's Eve
 *   1 January           Happy New Year          (every market)
 *
 * A market in the opt-out list simply gets the ordinary time-of-day greeting on the two Christmas days. */

const NO_CHRISTMAS_HOLIDAY = new Set(["EG", "MA", "TN", "DZ"]);

const FIXED: Record<string, string> = {
  "12-25": "Merry Christmas",
  "12-26": "Merry Christmas",
  "12-31": "Happy New Year's Eve",
  "01-01": "Happy New Year",
};

/** The festive line for a day, with the visitor's first name when there is one, or null on an ordinary day. */
export function seasonalGreeting(iso2: string | null | undefined, day: string, firstName = ""): string | null {
  if (!/^\d{4}-\d{2}-\d{2}$/.test(day)) return null;
  const md = day.slice(5);
  const line = FIXED[md];
  if (!line) return null;
  if (line === "Merry Christmas" && iso2 && NO_CHRISTMAS_HOLIDAY.has(iso2)) return null;
  return firstName ? `${line}, ${firstName}` : line;
}
