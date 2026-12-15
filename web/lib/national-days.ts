/* National days for the home greeting. Fixed-date days only: moveable and religious holidays (Eid, Easter, days set by
 * lunar sighting or a yearly government notice) are left out on purpose, because a greeting on the wrong date is worse
 * than none. Each entry is month-day in the visitor's own calendar. "celebrate" days get "Happy ...", "observe" days
 * are solemn or commemorative and are only named, never wished. Dates checked on 15 Dec 2026 against official or statute-backed
 * sources where one was found (gov.za for South Africa, the Ministry of Information's 2026 list for Ghana, the Kenya
 * Public Holidays Act, the Ivorian decree 96-205, Tanzania's Public Holidays Act via listings) and against standard
 * holiday calendars for the rest. Review once a year against each government calendar. */

export type NationalDay = { md: string; name: string; kind: "celebrate" | "observe" };

export const NATIONAL_DAYS: Record<string, NationalDay[]> = {
  NG: [
    { md: "05-01", name: "Workers' Day", kind: "celebrate" },
    { md: "06-12", name: "Democracy Day", kind: "celebrate" },
    { md: "10-01", name: "Independence Day", kind: "celebrate" },
  ],
  ZA: [
    { md: "03-21", name: "Human Rights Day", kind: "observe" },
    { md: "04-27", name: "Freedom Day", kind: "celebrate" },
    { md: "05-01", name: "Workers' Day", kind: "celebrate" },
    { md: "06-16", name: "Youth Day", kind: "observe" },
    { md: "08-09", name: "National Women's Day", kind: "celebrate" },
    { md: "09-24", name: "Heritage Day", kind: "celebrate" },
    { md: "12-16", name: "Day of Reconciliation", kind: "observe" },
  ],
  KE: [
    { md: "05-01", name: "Labour Day", kind: "celebrate" },
    { md: "06-01", name: "Madaraka Day", kind: "celebrate" },
    { md: "10-20", name: "Mashujaa Day", kind: "observe" },
    { md: "12-12", name: "Jamhuri Day", kind: "celebrate" },
  ],
  EG: [
    { md: "04-25", name: "Sinai Liberation Day", kind: "celebrate" },
    { md: "05-01", name: "Labour Day", kind: "celebrate" },
    { md: "07-23", name: "Revolution Day", kind: "celebrate" },
    { md: "10-06", name: "Armed Forces Day", kind: "celebrate" },
  ],
  GH: [
    { md: "03-06", name: "Independence Day", kind: "celebrate" },
    { md: "05-01", name: "Labour Day", kind: "celebrate" },
  ],
  MA: [
    { md: "05-01", name: "Labour Day", kind: "celebrate" },
    { md: "07-30", name: "Throne Day", kind: "celebrate" },
    { md: "11-06", name: "Green March Day", kind: "celebrate" },
    { md: "11-18", name: "Independence Day", kind: "celebrate" },
  ],
  CI: [
    { md: "05-01", name: "Labour Day", kind: "celebrate" },
    { md: "08-07", name: "Independence Day", kind: "celebrate" },
  ],
  TZ: [
    { md: "01-12", name: "Zanzibar Revolution Day", kind: "celebrate" },
    { md: "04-26", name: "Union Day", kind: "celebrate" },
    { md: "05-01", name: "Workers' Day", kind: "celebrate" },
    { md: "12-09", name: "Independence Day", kind: "celebrate" },
  ],
  UG: [
    { md: "01-26", name: "Liberation Day", kind: "celebrate" },
    { md: "05-01", name: "Labour Day", kind: "celebrate" },
    { md: "06-09", name: "Heroes' Day", kind: "observe" },
    { md: "10-09", name: "Independence Day", kind: "celebrate" },
  ],
  ZM: [
    { md: "03-12", name: "Youth Day", kind: "celebrate" },
    { md: "05-01", name: "Labour Day", kind: "celebrate" },
    { md: "10-24", name: "Independence Day", kind: "celebrate" },
  ],
  ZW: [
    { md: "04-18", name: "Independence Day", kind: "celebrate" },
    { md: "05-01", name: "Workers' Day", kind: "celebrate" },
    { md: "05-25", name: "Africa Day", kind: "celebrate" },
    { md: "12-22", name: "Unity Day", kind: "celebrate" },
  ],
  MW: [
    { md: "03-03", name: "Martyrs' Day", kind: "observe" },
    { md: "05-01", name: "Labour Day", kind: "celebrate" },
    { md: "07-06", name: "Independence Day", kind: "celebrate" },
  ],
  RW: [
    { md: "02-01", name: "Heroes' Day", kind: "observe" },
    { md: "05-01", name: "Labour Day", kind: "celebrate" },
    { md: "07-01", name: "Independence Day", kind: "celebrate" },
    { md: "07-04", name: "Liberation Day", kind: "celebrate" },
  ],
  NA: [
    { md: "03-21", name: "Independence Day", kind: "celebrate" },
    { md: "05-01", name: "Workers' Day", kind: "celebrate" },
    { md: "05-04", name: "Cassinga Day", kind: "observe" },
    { md: "05-25", name: "Africa Day", kind: "celebrate" },
    { md: "08-26", name: "Heroes' Day", kind: "observe" },
  ],
  BW: [
    { md: "05-01", name: "Labour Day", kind: "celebrate" },
    { md: "09-30", name: "Botswana Day", kind: "celebrate" },
  ],
  TN: [
    { md: "03-20", name: "Independence Day", kind: "celebrate" },
    { md: "04-09", name: "Martyrs' Day", kind: "observe" },
    { md: "05-01", name: "Labour Day", kind: "celebrate" },
    { md: "07-25", name: "Republic Day", kind: "celebrate" },
    { md: "08-13", name: "Women's Day", kind: "celebrate" },
    { md: "12-17", name: "Revolution and Youth Day", kind: "observe" },
  ],
  DZ: [
    { md: "01-12", name: "Yennayer", kind: "celebrate" },
    { md: "05-01", name: "Labour Day", kind: "celebrate" },
    { md: "07-05", name: "Independence Day", kind: "celebrate" },
    { md: "11-01", name: "Revolution Day", kind: "celebrate" },
  ],
  MU: [
    { md: "02-01", name: "Abolition of Slavery", kind: "observe" },
    { md: "03-12", name: "National Day", kind: "celebrate" },
    { md: "05-01", name: "Labour Day", kind: "celebrate" },
  ],
};

/** The national day for a market on a given local calendar day (YYYY-MM-DD), or null. */
export function nationalDayFor(iso2: string | null | undefined, day: string): NationalDay | null {
  if (!iso2 || !/^\d{4}-\d{2}-\d{2}$/.test(day)) return null;
  const md = day.slice(5);
  return NATIONAL_DAYS[iso2]?.find((d) => d.md === md) ?? null;
}

/** The greeting line for a national day, or null on an ordinary day. Names the country; the visitor's first name is
 * added by the caller only on a celebrate day, since a solemn day is not a time for a personal flourish. */
export function holidayGreeting(iso2: string | null | undefined, country: string, day: string): string | null {
  const d = nationalDayFor(iso2, day);
  if (!d) return null;
  return d.kind === "celebrate" ? `Happy ${d.name}, ${country}` : `Today is ${d.name} in ${country}`;
}
