"use client";

import { useEffect, useRef, useState } from "react";
import { inviteEmailHref, inviteUrl, inviteWhatsAppHref } from "../../lib/invite";

/** How long the "Link copied" confirmation stays before it clears. */
const CONFIRMATION_MS = 2500;

/** "Invite a colleague": the person sends the message themselves, so nothing is sent from the site. */
export function InviteLinks() {
  const [note, setNote] = useState("");
  const timer = useRef<ReturnType<typeof setTimeout> | null>(null);
  const link = "underline-offset-2 hover:text-[color:var(--text)] hover:underline";

  useEffect(() => () => { if (timer.current) clearTimeout(timer.current); }, []);

  async function copy() {
    if (timer.current) clearTimeout(timer.current);
    try {
      await navigator.clipboard.writeText(inviteUrl("copy"));
      setNote("Link copied");
      // A confirmation is momentary; it should not linger once the link is on the clipboard.
      timer.current = setTimeout(() => setNote(""), CONFIRMATION_MS);
    } catch {
      // Clipboard blocked: leave the link visible so it can be copied by hand.
      setNote(inviteUrl("copy"));
    }
  }

  return (
    <p className="flex flex-wrap items-center gap-x-3 gap-y-1 text-[0.8125rem] text-[color:var(--muted)]">
      <span>Invite a colleague</span>
      <button type="button" onClick={copy} className={link}>Copy link</button>
      <a href={inviteEmailHref()} className={link}>Email</a>
      <a href={inviteWhatsAppHref()} target="_blank" rel="noopener noreferrer" className={link}>WhatsApp</a>
      {note ? <span role="status" className="break-all text-[color:var(--dim)]">{note}</span> : null}
    </p>
  );
}
