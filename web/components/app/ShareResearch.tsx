"use client";

import { useState } from "react";

export function ShareResearch({ id }: { id: string }) {
  const [copied, setCopied] = useState(false);
  const [error, setError] = useState(false);
  const url = typeof window !== "undefined" ? `${window.location.origin}/shared/research/${encodeURIComponent(id)}` : "";

  async function copy() {
    setError(false);
    try {
      await navigator.clipboard.writeText(url);
      setCopied(true);
    } catch {
      setError(true);
    }
  }

  return (
    <div className="my-5 rounded-xl border hairline bg-[color:var(--panel)] p-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <p className="text-sm font-semibold">Share this research</p>
          <p className="mt-1 text-xs text-[color:var(--muted)]">Anyone with the link can read this brief without an account. New research requires a Deal Intelligence account.</p>
        </div>
        <button type="button" onClick={copy} className="btn btn-primary inline-flex h-9 items-center px-3 text-sm">
          {copied ? "Link copied" : "Copy share link"}
        </button>
      </div>
      {error && <p className="mt-2 break-all text-xs text-[color:var(--muted)]">Copy was blocked by your browser. Share this link: <a className="underline" href={url}>{url}</a></p>}
      <p className="mt-2 text-[0.6875rem] text-[color:var(--dim)]">This unlisted link expires after 180 days.</p>
    </div>
  );
}
