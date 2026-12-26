"use client";

import { useCallback, useEffect, useState } from "react";
import { apiUrl } from "../../lib/api-base";

type Flag = { id: string; severity: string; detail: string; strength?: string };
type Report = {
  filename?: string; url?: string | null; kind?: string; sha256?: string; size?: number; analyzed_at?: string;
  flags?: Flag[]; needs_review?: boolean; limits?: string[]; error?: string;
  capabilities?: Record<string, boolean>;
  details?: Record<string, unknown> & { signature_check?: { status?: string; note?: string } };
};
type Review = { id: number; sha256: string; filename?: string | null; url?: string | null; decision: string; rationale: string; reviewer: string; created_at: string };
type Overview = {
  reviews: Review[]; current?: Record<string, number>;
  flag_outcomes?: { flag: string; reviewed: number; alteration_likely: number; explained_routine: number }[];
};

const MAX_BYTES = 15 * 1024 * 1024;
const MIN_REASON = 20;
const smallBtn = "rounded-md border hairline px-3 py-1.5 text-[0.8125rem] hover:bg-white/[0.06] disabled:opacity-50";
const CAPABILITY_LABELS: Record<string, string> = {
  image_checks: "Image checks (error level, metadata, AI declarations)",
  content_credentials: "Content Credentials (C2PA)",
  pdf_signatures: "PDF digital signatures",
  copy_move: "Copy and paste inside an image",
  splice_recompression: "Pasted regions in a re-saved JPEG",
};
const DECISIONS: { id: string; label: string; help: string }[] = [
  { id: "alteration_likely", label: "Alteration likely", help: "I believe the file was changed after the issuer published it." },
  { id: "explained_routine", label: "Explained as routine", help: "The flags have an ordinary explanation. This does not verify the document." },
  { id: "issuer_copy_requested", label: "Issuer copy requested", help: "Waiting for the issuer's own copy to compare against." },
  { id: "unresolved", label: "Unresolved", help: "I could not reach a conclusion from what is available." },
];
const DECISION_LABEL: Record<string, string> = Object.fromEntries(DECISIONS.map((d) => [d.id, d.label]));

function label(id: string): string {
  const last = id.split(".").pop() ?? id;
  const text = last.replace(/_/g, " ");
  return text.charAt(0).toUpperCase() + text.slice(1);
}

function size(n?: number): string {
  if (!n) return "";
  return n > 1024 * 1024 ? `${(n / 1024 / 1024).toFixed(1)} MB` : `${Math.max(1, Math.round(n / 1024))} KB`;
}

function stamp(iso: string): string {
  return iso.slice(0, 16).replace("T", " ");
}

function toBase64(buffer: ArrayBuffer): string {
  const bytes = new Uint8Array(buffer);
  let binary = "";
  for (let i = 0; i < bytes.length; i += 0x8000) binary += String.fromCharCode(...bytes.subarray(i, i + 0x8000));
  return btoa(binary);
}

async function post(path: string, body: Record<string, unknown>): Promise<{ ok: boolean; body: Record<string, unknown> }> {
  const r = await fetch(apiUrl(path), { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
  const data = await r.json().catch(() => ({}));
  return { ok: r.ok, body: data as Record<string, unknown> };
}

/** Upload a PDF or an image, read the tampering and AI-origin signals, and record what a person decided about it. */
export function ForensicsPanel({ adminKey }: { adminKey: string }) {
  const [file, setFile] = useState<File | null>(null);
  const [claimed, setClaimed] = useState("");
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState("");
  const [report, setReport] = useState<Report | null>(null);
  const [history, setHistory] = useState<Review[]>([]);
  const [overview, setOverview] = useState<Overview | null>(null);
  const [logNote, setLogNote] = useState("");
  const [decision, setDecision] = useState("");
  const [reason, setReason] = useState("");
  const [saving, setSaving] = useState(false);
  const [saved, setSaved] = useState("");

  const loadOverview = useCallback(async () => {
    const r = await post("/api/admin/forensics/reviews", { key: adminKey });
    if (r.ok) { setOverview(r.body as unknown as Overview); setLogNote(""); }
    else setLogNote(typeof r.body.detail === "string" ? r.body.detail : "The decision log is unavailable.");
  }, [adminKey]);

  useEffect(() => { if (adminKey) void loadOverview(); }, [adminKey, loadOverview]);

  async function loadHistory(sha: string) {
    const h = await post("/api/admin/forensics/reviews", { key: adminKey, sha256: sha });
    if (h.ok) setHistory(((h.body as unknown as { reviews: Review[] }).reviews) ?? []);
  }

  async function run() {
    if (!file) return;
    if (file.size > MAX_BYTES) { setMessage("That file is larger than 15 MB."); return; }
    setBusy(true); setMessage(""); setReport(null); setHistory([]); setDecision(""); setReason(""); setSaved("");
    try {
      const data_b64 = toBase64(await file.arrayBuffer());
      const r = await post("/api/admin/forensics/analyze", { key: adminKey, filename: file.name, data_b64, claimed_date: claimed || undefined });
      if (!r.ok) { setMessage(typeof r.body.detail === "string" ? r.body.detail : "The file could not be checked."); return; }
      const rep = r.body as unknown as Report;
      setReport(rep);
      if (rep.sha256) await loadHistory(rep.sha256);
    } catch {
      setMessage("The file could not be sent. Try again.");
    } finally {
      setBusy(false);
    }
  }

  async function save() {
    if (!report?.sha256 || !decision) return;
    setSaving(true); setSaved("");
    try {
      const r = await post("/api/admin/forensics/review", {
        key: adminKey, sha256: report.sha256, filename: report.filename, url: report.url || undefined, decision, rationale: reason,
        flags: (report.flags ?? []).map((f) => ({ id: f.id, severity: f.severity, strength: f.strength })),
        capabilities: report.capabilities,
      });
      if (!r.ok) { setSaved(typeof r.body.detail === "string" ? r.body.detail : "The decision could not be saved."); return; }
      setSaved("Decision recorded.");
      setDecision(""); setReason("");
      await loadHistory(report.sha256);
      void loadOverview();
    } finally {
      setSaving(false);
    }
  }

  function download() {
    if (!report) return;
    const blob = new Blob([JSON.stringify(report, null, 2)], { type: "application/json" });
    const a = document.createElement("a");
    a.href = URL.createObjectURL(blob);
    a.download = `${(report.filename || "document").replace(/\.[^.]+$/, "")}-forensic-report.json`;
    a.click();
    URL.revokeObjectURL(a.href);
  }

  const review = (report?.flags ?? []).filter((f) => f.severity === "review");
  const notes = (report?.flags ?? []).filter((f) => f.severity !== "review");
  const sig = report?.details?.signature_check;
  const canSave = Boolean(decision) && reason.trim().length >= MIN_REASON && !saving;

  return (
    <div className="space-y-5">
      <div className="rounded-xl border hairline p-4">
        <div className="flex flex-wrap items-end gap-4">
          <label className="text-sm">
            <span className="block text-[color:var(--dim)]">PDF or image, up to 15 MB</span>
            <input id="forensics-file" type="file" accept=".pdf,image/jpeg,image/png,image/webp,image/gif,image/tiff"
              className="mt-1 block text-sm" onChange={(e) => { setFile(e.target.files?.[0] ?? null); setReport(null); setMessage(""); }} />
          </label>
          <label className="text-sm">
            <span className="block text-[color:var(--dim)]">Said to be published on (optional)</span>
            <input id="forensics-date" type="date" value={claimed} onChange={(e) => setClaimed(e.target.value)}
              className="mt-1 rounded-md border hairline bg-transparent px-2 py-1 text-sm" />
          </label>
          <button type="button" className={smallBtn} disabled={!file || busy} onClick={run}>{busy ? "Checking..." : "Check this file"}</button>
        </div>
        {message && <p role="alert" className="mt-3 text-sm text-[color:var(--warn,#e5a04b)]">{message}</p>}
        <p className="mt-3 text-xs text-[color:var(--dim)]">
          The file is checked in memory and is not stored. A flag is a reason to look closer, not proof of alteration, and no flag is not proof of authenticity.
        </p>
      </div>

      {report?.error && <p role="alert" className="rounded-xl border hairline p-4 text-sm">{report.error}</p>}

      {report && !report.error && (
        <div className="space-y-4" aria-live="polite">
          <div className={`rounded-xl border p-4 ${report.needs_review ? "border-[color:var(--warn,#e5a04b)]" : "hairline"}`}>
            <p className="text-sm font-medium">
              {report.needs_review ? "Needs a person to look at it" : "Nothing here needs a person"}
            </p>
            <p className="mt-1 text-sm text-[color:var(--muted)]">
              {report.needs_review
                ? `${review.length} signal${review.length === 1 ? "" : "s"} point to a change or an unusual origin. Read them below and compare with the issuer's own copy.`
                : "No strong sign of alteration was found by the checks that ran. See which checks ran below."}
            </p>
          </div>

          {review.length > 0 && (
            <section>
              <h3 className="mb-2 text-sm font-medium">For review</h3>
              <ul className="space-y-2">
                {review.map((f) => (
                  <li key={f.id} className="rounded-lg border hairline p-3 text-sm">
                    <span className="font-medium">{label(f.id)}</span>
                    <span className="ml-2 kbd text-xs text-[color:var(--dim)]">{f.id}</span>
                    <p className="mt-1 text-[color:var(--muted)]">{f.detail}</p>
                  </li>
                ))}
              </ul>
            </section>
          )}

          {notes.length > 0 && (
            <section>
              <h3 className="mb-2 text-sm font-medium">Notes</h3>
              <ul className="space-y-2">
                {notes.map((f) => (
                  <li key={f.id} className="rounded-lg border hairline p-3 text-sm">
                    <span className="font-medium">{label(f.id)}</span>
                    <span className="ml-2 kbd text-xs text-[color:var(--dim)]">{f.id}</span>
                    <p className="mt-1 text-[color:var(--muted)]">{f.detail}</p>
                  </li>
                ))}
              </ul>
            </section>
          )}

          <section className="grid gap-4 md:grid-cols-2">
            <div className="rounded-xl border hairline p-4">
              <h3 className="text-sm font-medium">The file</h3>
              <dl className="mt-2 space-y-1 text-sm">
                <div className="flex gap-3"><dt className="w-24 shrink-0 text-[color:var(--dim)]">Name</dt><dd className="break-all">{report.filename || "unnamed"}</dd></div>
                <div className="flex gap-3"><dt className="w-24 shrink-0 text-[color:var(--dim)]">Type</dt><dd>{report.kind}, {size(report.size)}</dd></div>
                <div className="flex gap-3"><dt className="w-24 shrink-0 text-[color:var(--dim)]">SHA-256</dt><dd className="kbd break-all text-xs">{report.sha256}</dd></div>
                {report.details?.producer ? <div className="flex gap-3"><dt className="w-24 shrink-0 text-[color:var(--dim)]">Made with</dt><dd>{String(report.details.producer)}</dd></div> : null}
                {report.details?.created ? <div className="flex gap-3"><dt className="w-24 shrink-0 text-[color:var(--dim)]">Created</dt><dd>{String(report.details.created)}</dd></div> : null}
                {report.details?.modified ? <div className="flex gap-3"><dt className="w-24 shrink-0 text-[color:var(--dim)]">Modified</dt><dd>{String(report.details.modified)}</dd></div> : null}
                {sig?.status && sig.status !== "none" ? <div className="flex gap-3"><dt className="w-24 shrink-0 text-[color:var(--dim)]">Signature</dt><dd>{sig.status.replace(/_/g, " ")}</dd></div> : null}
              </dl>
            </div>
            <div className="rounded-xl border hairline p-4">
              <h3 className="text-sm font-medium">Checks that ran here</h3>
              <ul className="mt-2 space-y-1 text-sm">
                {Object.entries(report.capabilities ?? {}).map(([k, on]) => (
                  <li key={k} className="flex items-start gap-2">
                    <span aria-hidden className={on ? "text-verified" : "text-[color:var(--dim)]"}>{on ? "Ran" : "Not run"}</span>
                    <span className={on ? "" : "text-[color:var(--muted)]"}>{CAPABILITY_LABELS[k] ?? label(k)}</span>
                  </li>
                ))}
              </ul>
            </div>
          </section>

          <details className="rounded-xl border hairline p-4 text-sm">
            <summary className="cursor-pointer text-[color:var(--muted)]">What this check cannot do</summary>
            <ul className="mt-2 list-disc space-y-1 pl-5 text-[color:var(--muted)]">
              {(report.limits ?? []).map((l) => <li key={l}>{l}</li>)}
            </ul>
          </details>

          <section className="rounded-xl border hairline p-4" aria-labelledby="decision-title">
            <h3 id="decision-title" className="text-sm font-medium">Your decision on this file</h3>
            <p className="mt-1 text-xs text-[color:var(--dim)]">
              Decisions are kept as a log. A new one is added beside the old ones and never replaces them. A decision records your judgement and does not mark a document verified.
            </p>
            {history.length > 0 && (
              <ul className="mt-3 space-y-2" aria-label="Earlier decisions on this file">
                {history.map((h) => (
                  <li key={h.id} className="rounded-lg border hairline p-3 text-sm">
                    <span className="font-medium">{DECISION_LABEL[h.decision] ?? h.decision}</span>
                    <span className="ml-2 text-xs text-[color:var(--dim)]">{stamp(h.created_at)}</span>
                    <p className="mt-1 text-[color:var(--muted)]">{h.rationale}</p>
                  </li>
                ))}
              </ul>
            )}
            {logNote ? (
              <p role="alert" className="mt-3 text-sm text-[color:var(--warn,#e5a04b)]">{logNote}</p>
            ) : (
              <>
                <fieldset className="mt-3 space-y-2">
                  <legend className="sr-only">Outcome</legend>
                  {DECISIONS.map((d) => (
                    <label key={d.id} className="flex cursor-pointer items-start gap-2 text-sm">
                      <input type="radio" name="forensics-decision" value={d.id} checked={decision === d.id} onChange={() => setDecision(d.id)} className="mt-1" />
                      <span><span className="font-medium">{d.label}</span><span className="block text-xs text-[color:var(--muted)]">{d.help}</span></span>
                    </label>
                  ))}
                </fieldset>
                <label className="mt-3 block text-sm">
                  <span className="block text-[color:var(--dim)]">Why (at least {MIN_REASON} characters, so the reason can be read later)</span>
                  <textarea id="forensics-reason" value={reason} onChange={(e) => setReason(e.target.value)} rows={3} maxLength={2000}
                    className="mt-1 w-full rounded-md border hairline bg-transparent p-2 text-sm" />
                </label>
                <div className="mt-3 flex flex-wrap items-center gap-3">
                  <button type="button" className={smallBtn} disabled={!canSave} onClick={save}>{saving ? "Saving..." : "Record decision"}</button>
                  <span className="text-xs text-[color:var(--dim)]">{reason.trim().length}/{MIN_REASON}</span>
                  {saved && <span role="status" className="text-sm">{saved}</span>}
                </div>
              </>
            )}
          </section>

          <button type="button" className={smallBtn} onClick={download}>Download the report as JSON</button>
        </div>
      )}

      {overview && (
        <section className="rounded-xl border hairline p-4" aria-labelledby="overview-title">
          <h3 id="overview-title" className="text-sm font-medium">Decisions so far</h3>
          {overview.reviews.length === 0 ? (
            <p className="mt-2 text-sm text-[color:var(--muted)]">No decisions recorded yet. After you judge a flagged file, this shows how each flag has fared, which is how the checks get calibrated.</p>
          ) : (
            <div className="mt-3 space-y-4">
              <ul className="flex flex-wrap gap-2 text-sm">
                {DECISIONS.map((d) => (
                  <li key={d.id} className="rounded-md border hairline px-2.5 py-1">{d.label}: <span className="tabular-nums">{overview.current?.[d.id] ?? 0}</span></li>
                ))}
              </ul>
              {(overview.flag_outcomes ?? []).length > 0 && (
                <div className="overflow-x-auto">
                  <table className="w-full min-w-[28rem] text-left text-sm">
                    <caption className="pb-1 text-left text-xs text-[color:var(--dim)]">Files judged as alteration likely or routine, by the flag they carried (the latest decision per file)</caption>
                    <thead className="text-xs text-[color:var(--dim)]">
                      <tr><th className="py-1 pr-3 font-normal">Flag</th><th className="py-1 pr-3 font-normal">Judged</th><th className="py-1 pr-3 font-normal">Alteration likely</th><th className="py-1 font-normal">Explained as routine</th></tr>
                    </thead>
                    <tbody>
                      {(overview.flag_outcomes ?? []).map((o) => (
                        <tr key={o.flag} className="border-t hairline">
                          <td className="py-1.5 pr-3">{label(o.flag)} <span className="kbd text-xs text-[color:var(--dim)]">{o.flag}</span></td>
                          <td className="py-1.5 pr-3 tabular-nums">{o.reviewed}</td>
                          <td className="py-1.5 pr-3 tabular-nums">{o.alteration_likely}</td>
                          <td className="py-1.5 tabular-nums">{o.explained_routine}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
              <ul className="space-y-1.5 text-sm" aria-label="Latest decisions">
                {overview.reviews.slice(0, 8).map((h) => (
                  <li key={h.id} className="flex flex-wrap gap-x-3">
                    <span className="text-xs text-[color:var(--dim)]">{stamp(h.created_at)}</span>
                    <span className="font-medium">{DECISION_LABEL[h.decision] ?? h.decision}</span>
                    <span className="break-all text-[color:var(--muted)]">{h.filename || h.url || h.sha256.slice(0, 12)}</span>
                  </li>
                ))}
              </ul>
            </div>
          )}
        </section>
      )}
      {!overview && logNote && <p role="alert" className="rounded-xl border hairline p-4 text-sm text-[color:var(--warn,#e5a04b)]">{logNote}</p>}
    </div>
  );
}
