"use client";

import { useEffect, useState } from "react";

/** Share buttons for a public page. Each opens the network's own composer with the link, whose preview card is built
 * from the page's Open Graph tags. Phones also get the device share sheet, which reaches every app installed there.
 * `url` is the page's public address; when it is not given the address in the browser is used. */
export function ShareButtons({ title, text, url }: { title: string; text?: string; url?: string }) {
  const [canNative, setCanNative] = useState(false);
  const [target, setTarget] = useState(url ?? "");
  const [copied, setCopied] = useState(false);

  useEffect(() => {
    setCanNative(typeof navigator !== "undefined" && typeof navigator.share === "function");
    if (!url) setTarget(window.location.origin + window.location.pathname);
  }, [url]);

  const link = target || url || "";
  const u = encodeURIComponent(link);
  const t = encodeURIComponent(text ?? title);
  const networks: [string, string][] = [
    ["WhatsApp", `https://wa.me/?text=${t}%20${u}`],
    ["X", `https://x.com/intent/post?text=${t}&url=${u}`],
    ["LinkedIn", `https://www.linkedin.com/sharing/share-offsite/?url=${u}`],
    ["Facebook", `https://www.facebook.com/sharer/sharer.php?u=${u}`],
    ["Telegram", `https://t.me/share/url?url=${u}&text=${t}`],
    ["Email", `mailto:?subject=${encodeURIComponent(title)}&body=${t}%0A%0A${u}`],
  ];

  async function copy() {
    try {
      await navigator.clipboard.writeText(link);
      setCopied(true);
      window.setTimeout(() => setCopied(false), 2500);
    } catch {
      window.prompt("Copy this link", link);
    }
  }

  return (
    <div className="flex flex-wrap items-center gap-2 print-hide" role="group" aria-label="Share this page">
      <span className="text-xs text-[color:var(--dim)]">Share</span>
      {networks.map(([label, href]) => (
        <a key={label} href={link ? href : undefined} target="_blank" rel="noopener noreferrer"
          className="btn btn-ghost h-9 px-3 text-sm" aria-disabled={!link}>
          {label}
        </a>
      ))}
      <button type="button" className="btn btn-ghost h-9 px-3 text-sm" onClick={copy} disabled={!link}>
        {copied ? "Link copied" : "Copy link"}
      </button>
      {canNative && (
        <button type="button" className="btn btn-ghost h-9 px-3 text-sm"
          onClick={() => { void navigator.share({ title, text: text ?? title, url: link }).catch(() => undefined); }}>
          More…
        </button>
      )}
      <span className="sr-only" role="status" aria-live="polite">{copied ? "Link copied to the clipboard" : ""}</span>
    </div>
  );
}
