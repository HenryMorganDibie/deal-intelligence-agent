"use client";

import { useEffect, useState } from "react";

/** Time-of-day greeting from the visitor's own clock, so it is right in Lagos, Nairobi, Cairo or Johannesburg alike.
 * The server cannot know the visitor's time, so it renders an empty reserved line and the browser fills it in. */
export function greetingFor(hour: number): string {
  if (hour >= 5 && hour < 12) return "Good morning";
  if (hour >= 12 && hour < 17) return "Good afternoon";
  return "Good evening";
}

type Stamp = { date: string; greeting: string };

function now(): Stamp {
  const d = new Date();
  let date = "";
  try {
    date = d.toLocaleDateString("en-GB", { weekday: "long", day: "numeric", month: "long", year: "numeric" });
  } catch {
    date = "";
  }
  return { date, greeting: greetingFor(d.getHours()) };
}

export function Greeting() {
  const [stamp, setStamp] = useState<Stamp | null>(null);

  useEffect(() => {
    setStamp(now());
    // Re-check each minute so the line changes by itself if the page stays open across 12:00, 17:00 or 05:00.
    const timer = window.setInterval(() => setStamp(now()), 60_000);
    return () => window.clearInterval(timer);
  }, []);

  return (
    <div className="min-h-[3.25rem]" aria-live="off">
      {stamp && (
        <>
          {stamp.date && <p className="eyebrow">{stamp.date}</p>}
          <p className="mt-1 font-display text-lg text-[color:var(--muted)]">{stamp.greeting}.</p>
        </>
      )}
    </div>
  );
}
