"use client";

import { useEffect, useState } from "react";
import { HOME_MARKETS, HOME_MARKET_EVENT, HOME_MARKET_KEY, isHomeMarket, localDay, marketForTimezone } from "../lib/home-strip";
import { holidayGreeting } from "../lib/national-days";
import { seasonalEmoji, seasonalGreeting } from "../lib/seasonal-greeting";

/** Time-of-day greeting from the visitor's own clock, so it is right in Lagos, Nairobi, Cairo or Johannesburg alike.
 * The server cannot know the visitor's time, so it renders an empty reserved line and the browser fills it in. */
export function greetingFor(hour: number): string {
  if (hour >= 5 && hour < 12) return "Good morning";
  if (hour >= 12 && hour < 17) return "Good afternoon";
  return "Good evening";
}

type Stamp = { date: string; greeting: string; day: string };

function now(): Stamp {
  const d = new Date();
  let date = "";
  try {
    date = d.toLocaleDateString("en-GB", { weekday: "long", day: "numeric", month: "long", year: "numeric" });
  } catch {
    date = "";
  }
  return { date, greeting: greetingFor(d.getHours()), day: localDay(d) };
}

/** First name for the signed-in greeting: the display name, else the username. Never an email address. */
function firstName(profile: { displayName?: string | null; username?: string | null } | null | undefined): string {
  const raw = (profile?.displayName || profile?.username || "").trim();
  if (!raw || raw.includes("@")) return "";
  return raw.split(/\s+/)[0].slice(0, 30);
}

/** Signed-in members are greeted by first name on the home page; everyone else gets the plain greeting. */
export function Greeting() {
  const [stamp, setStamp] = useState<Stamp | null>(null);
  const [name, setName] = useState("");
  const [market, setMarket] = useState<string | null>(null);

  // The visitor's market, as on the strip and the tiles: the one they chose, else the one for their time zone.
  useEffect(() => {
    let saved: string | null = null;
    try { saved = window.localStorage.getItem(HOME_MARKET_KEY); } catch { saved = null; }
    let zone: string | null = null;
    try { zone = Intl.DateTimeFormat().resolvedOptions().timeZone; } catch { zone = null; }
    // Browser-only storage can be read only after mount.
    // eslint-disable-next-line react-hooks/set-state-in-effect
    setMarket(isHomeMarket(saved) ? saved : marketForTimezone(zone));
    const onChange = (e: Event) => {
      const code = (e as CustomEvent<string>).detail;
      if (isHomeMarket(code)) setMarket(code);
    };
    window.addEventListener(HOME_MARKET_EVENT, onChange);
    return () => window.removeEventListener(HOME_MARKET_EVENT, onChange);
  }, []);

  useEffect(() => {
    let cancelled = false;
    fetch("/api/portfolio/auth", { cache: "no-store" })
      .then((r) => (r.ok ? r.json() : null))
      .then((data) => { if (!cancelled && data?.authenticated) setName(firstName(data.profile)); })
      .catch(() => {});
    return () => { cancelled = true; };
  }, []);

  useEffect(() => {
    setStamp(now());
    // Re-check each minute so the line changes by itself if the page stays open across 12:00, 17:00 or 05:00.
    const timer = window.setInterval(() => setStamp(now()), 60_000);
    return () => window.clearInterval(timer);
  }, []);

  const country = HOME_MARKETS.find((m) => m.iso2 === market)?.name ?? "";
  // A national day wins; otherwise the festive greeting (Christmas, New Year's Eve, New Year) when it is that day.
  const national = stamp ? holidayGreeting(market, country, stamp.day) : null;
  const festiveLine = stamp && !national ? seasonalGreeting(market, stamp.day, name) : null;
  const festiveEmoji = stamp && festiveLine ? seasonalEmoji(market, stamp.day) : null;
  const holiday = national ?? festiveLine;

  return (
    <div className="mb-8 min-h-[5rem]" aria-live="off">
      {stamp && (
        <>
          {stamp.date && <p className="eyebrow">{stamp.date}</p>}
          <p className="mt-2 font-display text-[1.75rem] leading-tight tracking-tight sm:text-[2.25rem]">
            {holiday ?? `${stamp.greeting}${name ? `, ${name}` : ""}`}.
            {festiveEmoji && <span aria-hidden="true">{" "}{festiveEmoji}</span>}
          </p>
        </>
      )}
    </div>
  );
}
