"use client";

import { useEffect, useState } from "react";

/** Share buttons for a published edition. Each opens the network's own composer with the link, whose preview card
 * is built from the page's Open Graph tags. Devices with a native share sheet (phones) also get "Share…". */
export function ShareEdition({ title }: { title: string }) {
  const [canNative, setCanNative] = useState(false);
  useEffect(() => { setCanNative(typeof navigator !== "undefined" && typeof navigator.share === "function"); }, []);

  const open = (build: (url: string, text: string) => string) => () => {
    const url = window.location.origin + window.location.pathname;
    window.open(build(encodeURIComponent(url), encodeURIComponent(title)), "_blank", "noopener,noreferrer");
  };

  return (
    <div className="flex flex-wrap items-center gap-2 print-hide" aria-label="Share this edition">
      <span className="text-xs text-[color:var(--dim)]">Share</span>
      <button type="button" className="btn btn-ghost h-9 px-3 text-sm" onClick={open((u) => `https://www.linkedin.com/sharing/share-offsite/?url=${u}`)}>LinkedIn</button>
      <button type="button" className="btn btn-ghost h-9 px-3 text-sm" onClick={open((u, t) => `https://x.com/intent/post?text=${t}&url=${u}`)}>X</button>
      <button type="button" className="btn btn-ghost h-9 px-3 text-sm" onClick={open((u, t) => `https://wa.me/?text=${t}%20${u}`)}>WhatsApp</button>
      {canNative && (
        <button type="button" className="btn btn-ghost h-9 px-3 text-sm"
          onClick={() => { void navigator.share({ title, url: window.location.origin + window.location.pathname }).catch(() => undefined); }}>
          More…
        </button>
      )}
    </div>
  );
}
