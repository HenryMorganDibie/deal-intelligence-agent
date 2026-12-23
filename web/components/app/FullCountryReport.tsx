"use client";

import { useState } from "react";
import { ErrorNote } from "./ui";
import { ApiError } from "../../lib/api";
import { get, getFile } from "../../lib/market";
import { renderBlocks, type ReportBlock } from "../reports/ReportBlocks";

export type FullReport = {
  title: string;
  generated: string;
  blocks: ReportBlock[];
  screening: { kept: number; counted: number; flagged: number; excluded: number };
  tables: string[];
  pdf_available: boolean;
};

const TABLE_LABELS: Record<string, string> = {
  macro: "Macro series",
  latest: "Latest readings",
  debt_service: "Debt service history",
  debt_split: "Debt by creditor, currency and maturity",
  trade_series: "Trade by year",
  trade_partners: "Trade partners",
  trade_products: "Trade commodities",
  scenarios: "Risk scenarios",
  deals_screened: "Deal records after screening",
  deals_excluded: "Deal records excluded, with reasons",
};

function save(file: { blob: Blob; filename: string }) {
  const url = URL.createObjectURL(file.blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = file.filename;
  a.click();
  URL.revokeObjectURL(url);
}

/** The report as the page shows it. Kept apart from the loading logic so it renders from data alone. */
export function FullReportView({ report, onPdf, onCsv, busy }: { report: FullReport; onPdf?: () => void; onCsv?: (name: string) => void; busy?: boolean }) {
  return (
    <section aria-label="Full country report" className="mt-6">
      <div className="panel p-4">
        <h2 className="h3 text-xl">{report.title}</h2>
        <p className="mt-1 text-xs leading-5 text-[color:var(--dim)]">
          Generated {report.generated} by rule from published datasets. Deal records: {report.screening.excluded} excluded, {report.screening.flagged} flagged, {report.screening.counted} counted. The screening is mechanical and is not a person reading each headline.
        </p>
        <div className="mt-3 flex flex-wrap items-center gap-2 print:hidden">
          {report.pdf_available && onPdf && (
            <button type="button" onClick={onPdf} disabled={busy} className="btn btn-primary">Download PDF</button>
          )}
          {onCsv && report.tables.map((name) => (
            <button key={name} type="button" onClick={() => onCsv(name)} disabled={busy} className="btn btn-ghost">{TABLE_LABELS[name] ?? name} (CSV)</button>
          ))}
        </div>
      </div>
      <article className="panel mt-4 p-5">{renderBlocks(report.blocks)}</article>
    </section>
  );
}

export function FullCountryReport({ code }: { code: string }) {
  const [report, setReport] = useState<FullReport | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const base = `/api/reports/country/${encodeURIComponent(code)}`;

  async function run<T>(job: () => Promise<T>, failure: string): Promise<T | undefined> {
    setBusy(true);
    setError(null);
    try {
      return await job();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : failure);
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="mt-6">
      <button type="button" disabled={busy} className="btn btn-ghost" onClick={async () => {
        const result = await run(() => get<FullReport>(`${base}/full`), "The full report could not be built.");
        if (result) setReport(result);
      }}>
        {busy && !report ? "Building full report..." : "Build full data report"}
      </button>
      {error && <ErrorNote message={error} />}
      {report && (
        <FullReportView
          report={report}
          busy={busy}
          onPdf={async () => { const f = await run(() => getFile(`${base}/pdf`), "The PDF could not be prepared."); if (f) save(f); }}
          onCsv={async (name) => { const f = await run(() => getFile(`${base}/csv/${encodeURIComponent(name)}`), "The table could not be prepared."); if (f) save(f); }}
        />
      )}
    </div>
  );
}
