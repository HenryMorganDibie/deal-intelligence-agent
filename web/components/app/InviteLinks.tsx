"use client";

import { useState } from "react";
import { inviteEmailHref, inviteUrl, inviteWhatsAppHref } from "../../lib/invite";

/** "Invite a colleague": the person sends the message themselves, so nothing is sent from the site. */
export function InviteLinks() {
  const [note, setNote] = useState("");
  const link = "underline-offset-2 hover:text-[color:var(--text)] hover:underline";

  async function copy() {
    try {
      await navigator.clipboard.writeText(inviteUrl("copy"));
      setNote("Link copied");
    } catch {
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
