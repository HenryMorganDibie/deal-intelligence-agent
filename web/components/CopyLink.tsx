"use client";

import { useState } from "react";

export function CopyLink() {
  const [copied, setCopied] = useState(false);

  return (
    <button
      type="button"
      className="btn btn-ghost h-9 px-3 text-sm"
      onClick={async () => {
        try {
          await navigator.clipboard.writeText(window.location.href);
          setCopied(true);
          window.setTimeout(() => setCopied(false), 2000);
        } catch {
          // The address bar still contains the shareable link.
        }
      }}
    >
      {copied ? "Link copied" : "Copy link"}
    </button>
  );
}
