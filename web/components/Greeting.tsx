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

/** First name for the signed-in greeting: the display name, else the username. Never an email address. */
function firstName(profile: { displayName?: string | null; username?: string | null } | null | undefined): string {
  const raw = (profile?.displayName || profile?.username || "").trim();
  if (!raw || raw.includes("@")) return "";
  return raw.split(/\s+/)[0].slice(0, 30);
}

/** Signed-in members are greeted by first name wherever this appears; everyone else gets the plain greeting. */
export function Greeting({ personal = false, compact = false }: { personal?: boolean; compact?: boolean }) {
  const [stamp, setStamp] = useState<Stamp | null>(null);
  const [name, setName] = useState("");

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

  return (
    <div className={compact ? "min-h-[3.5rem]" : personal ? "mb-8 min-h-[4.5rem]" : "mb-8 min-h-[5rem]"} aria-live="off">
      {stamp && (
        <>
          {stamp.date && <p className="eyebrow">{stamp.date}</p>}
          {compact ? (
            <p className="mt-1 font-display text-[1.375rem] leading-tight tracking-tight sm:text-[1.625rem]">
              {stamp.greeting}{name ? `, ${name}` : ""}.
            </p>
          ) : personal ? (
            <p className="mt-2 font-display text-[1.75rem] leading-tight tracking-tight sm:text-[2.25rem]">
              {stamp.greeting}{name ? `, ${name}` : ""}.
            </p>
          ) : (
            <p className="mt-2 font-display text-[1.75rem] leading-tight tracking-tight sm:text-[2.25rem]">{stamp.greeting}{name ? `, ${name}` : ""}.</p>
          )}
        </>
      )}
    </div>
  );
}
