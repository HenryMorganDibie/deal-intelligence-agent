"use client";

/** Opens the browser's native PDF export flow. On desktop choose "Save as PDF";
 * on iOS use the share/print sheet and save the generated PDF to Files. */
export function DownloadReport() {
  return (
    <button
      type="button"
      className="btn btn-primary h-9 px-4 text-sm print-hide"
      onClick={() => window.print()}
      aria-label="Download this research report as a PDF"
    >
      <svg aria-hidden="true" viewBox="0 0 20 20" className="h-4 w-4" fill="none" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" strokeLinejoin="round">
        <path d="M10 2.75v9.5m0 0 3.5-3.5M10 12.25l-3.5-3.5M3.5 13.5v2.75h13V13.5" />
      </svg>
      Download PDF
    </button>
  );
}
