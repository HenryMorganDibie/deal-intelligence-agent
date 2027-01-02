"use client";

import Link from "next/link";
import { useCallback, useEffect, useState, type FormEvent } from "react";
import { ApiError } from "../../lib/api";
import { del, get, post } from "../../lib/market";
import { TOPICS } from "../../lib/report-feed";
import { DESTINATION_LABEL, webhookDestination } from "../../lib/webhooks";
import { Chip } from "./Chip";
import { ErrorNote, Field } from "./ui";

type Alert = { id: string; name: string; topics: string[]; destination: string; webhook: string | null; email?: boolean; active?: boolean; sent?: number };
type State = { alerts: Alert[]; allowance: number };
type TestResult = { delivered: boolean; error?: string | null };

const topicLabel = (slug: string) => TOPICS.find((t) => t.slug === slug)?.label ?? slug;

// Alerts for newly published research reports: to the account's own verified email, to a chat webhook, or both.
export function ReportAlerts() {
  const [data, setData] = useState<State | null>(null);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [name, setName] = useState("");
  const [topics, setTopics] = useState<string[]>([]);
  const [emailMe, setEmailMe] = useState(true);
  const [webhook, setWebhook] = useState("");
  const [busy, setBusy] = useState(false);
  const [open, setOpen] = useState(false);
  const [testing, setTesting] = useState<string | null>(null);
  const [note, setNote] = useState<{ ok: boolean; text: string } | null>(null);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    try {
      setData(await get<State>("/api/report-alerts"));
      setLoadError(null);
    } catch (e) {
      setLoadError(e instanceof ApiError ? e.message : "Report alerts could not be loaded.");
    }
  }, []);
  useEffect(() => { void load(); }, [load]);

  const destination = webhookDestination(webhook);
  const atLimit = !!data && data.alerts.length >= data.allowance;
  const toggle = (slug: string) => setTopics(topics.includes(slug) ? topics.filter((x) => x !== slug) : [...topics, slug]);

  async function testSaved(id: string) {
    setTesting(id); setNote(null);
    try {
      const r = await post<TestResult>(`/api/report-alerts/${id}/test`);
      setNote(r.delivered ? { ok: true, text: "Test message sent. Check your inbox or channel." }
        : { ok: false, text: `The test message was not delivered${r.error ? ` (${r.error})` : ""}.` });
    } catch (e) {
      setNote({ ok: false, text: e instanceof ApiError ? e.message : "The test could not be sent." });
    } finally { setTesting(null); }
  }

  async function setActive(id: string, active: boolean) {
    try { await post(`/api/report-alerts/${id}/active`, { active }); await load(); }
    catch (e) { setError(e instanceof ApiError ? e.message : "The alert could not be updated."); }
  }

  async function remove(id: string) {
    if (!window.confirm("Delete this report alert? Messages to its email or channel will stop.")) return;
    try { await del(`/api/report-alerts/${id}`); await load(); }
    catch (e) { setError(e instanceof ApiError ? e.message : "The alert could not be deleted."); }
  }

  async function submit(e: FormEvent) {
    e.preventDefault();
    setBusy(true); setError(null); setNote(null);
    try {
      await post<Alert>("/api/report-alerts", { name: name.trim() || "Research reports", webhook_url: webhook.trim() || null, email: emailMe, topics });
      setNote({ ok: true, text: "Alert created. You will be told when a matching report is published." });
      setName(""); setWebhook(""); setTopics([]); setEmailMe(true); setOpen(false);
      await load();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "The alert could not be created.");
    } finally { setBusy(false); }
  }

  if (loadError) return <p className="mt-4 text-sm text-[color:var(--muted)]">{loadError}</p>;
  if (!data) return <p className="mt-4 text-sm text-[color:var(--dim)]">Loading your report alerts…</p>;

  return (
    <div className="mt-6">
      {!open && (
        <div className="flex items-center justify-between gap-3">
          <p className="text-[0.875rem] text-[color:var(--muted)]">{data.alerts.length} of {data.allowance} in use</p>
          {atLimit
            ? <span className="text-[0.8125rem] text-[color:var(--muted)]">All in use</span>
            : <button type="button" onClick={() => { setOpen(true); setNote(null); }} className="btn btn-primary shrink-0">New report alert</button>}
        </div>
      )}

      {!open && data.alerts.length === 0 && (
        <p className="mt-6 rounded-lg border border-dashed hairline p-6 text-center text-[0.875rem] text-[color:var(--muted)]">
          No report alerts yet. Choose the topics you follow and where to send the message.
        </p>
      )}

      {!open && data.alerts.length > 0 && (
        <ul className="mt-4 divide-y divide-white/[0.07] border-y hairline">
          {data.alerts.map((a) => (
            <li key={a.id} className="flex flex-col gap-2 py-3.5 sm:flex-row sm:items-center sm:justify-between">
              <div className="min-w-0">
                <p className="flex items-center gap-2 text-[0.9375rem] text-[color:var(--text)]">
                  <span className={`h-1.5 w-1.5 rounded-full ${a.active === false ? "bg-[color:var(--dim)]" : "bg-[color:var(--verified,#6ee7c8)]"}`} />
                  {a.name}{a.active === false && <span className="text-[0.75rem] text-[color:var(--dim)]">Paused</span>}
                </p>
                <p className="mt-0.5 text-[0.8125rem] text-[color:var(--muted)]">{a.topics.length ? a.topics.map(topicLabel).join(", ") : "All reports"}</p>
                <p className="text-[0.75rem] text-[color:var(--dim)]">{a.destination} · {a.sent ?? 0} sent</p>
              </div>
              <div className="flex shrink-0 gap-4 text-[0.8125rem]">
                <button type="button" onClick={() => testSaved(a.id)} disabled={testing === a.id} className="text-[color:var(--muted)] hover:text-[color:var(--text)]">
                  {testing === a.id ? "Sending…" : "Send test"}
                </button>
                {a.active === false && (
                  <button type="button" onClick={() => setActive(a.id, true)} className="text-[color:var(--muted)] hover:text-[color:var(--text)]">Resume</button>
                )}
                <button type="button" onClick={() => remove(a.id)} className="text-[color:var(--muted)] hover:text-risk">Delete</button>
              </div>
            </li>
          ))}
        </ul>
      )}

      {open && (
        <form onSubmit={submit} className="panel divide-y divide-white/[0.07]">
          <div className="flex items-center justify-between gap-3 p-5">
            <h3 className="h3">New report alert</h3>
            <button type="button" onClick={() => setOpen(false)} className="text-[0.8125rem] text-[color:var(--muted)] hover:text-[color:var(--text)]">Cancel</button>
          </div>

          <div className="grid gap-5 p-5 md:grid-cols-[13rem_1fr]">
            <div>
              <h4 className="text-[0.9375rem] text-[color:var(--text)]">What to follow</h4>
              <p className="mt-1 text-[0.8125rem] text-[color:var(--dim)]">Leave every topic off to hear about all new reports. A revised report counts as new.</p>
            </div>
            <div className="space-y-4">
              <Field label="Name">
                <input value={name} onChange={(e) => setName(e.target.value)} maxLength={80} placeholder="Research reports" className="field" />
              </Field>
              <div>
                <p className="mb-2 text-[0.8125rem] text-[color:var(--muted)]">Topics</p>
                <div className="flex flex-wrap gap-1.5">
                  {TOPICS.map((t) => <Chip key={t.slug} on={topics.includes(t.slug)} onClick={() => toggle(t.slug)}>{t.label}</Chip>)}
                </div>
              </div>
            </div>
          </div>

          <div className="grid gap-5 p-5 md:grid-cols-[13rem_1fr]">
            <div>
              <h4 className="text-[0.9375rem] text-[color:var(--text)]">Where to send it</h4>
              <p className="mt-1 text-[0.8125rem] text-[color:var(--dim)]">Email goes only to your verified address and carries an unsubscribe link.</p>
            </div>
            <div className="space-y-4">
              <label className="flex items-center gap-2.5 text-[0.875rem] text-[color:var(--muted)]">
                <input type="checkbox" checked={emailMe} onChange={(e) => setEmailMe(e.target.checked)} className="h-4 w-4 accent-verified" />
                Email me
              </label>
              <Field label="Channel webhook (optional)">
                <input value={webhook} onChange={(e) => setWebhook(e.target.value)} placeholder="https://hooks.slack.com/…" className="field kbd" />
                <p className="mt-1.5 text-[0.75rem] text-[color:var(--dim)]">
                  {destination
                    ? <>Formatted for <span className="text-[color:var(--text)]">{DESTINATION_LABEL[destination]}</span>.</>
                    : <Link href="/developers#chat" className="underline">How to get a webhook URL</Link>}
                </p>
              </Field>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-3 p-5">
            <button type="submit" disabled={busy || (!destination && !emailMe) || (!!webhook.trim() && !destination)} className="btn btn-primary">{busy ? "Creating…" : "Create alert"}</button>
            {error && <ErrorNote message={error} />}
          </div>
        </form>
      )}
      {!open && error && <ErrorNote message={error} />}
      {note && <p role="status" className={`mt-3 text-[0.8125rem] ${note.ok ? "text-verified" : "text-risk"}`}>{note.text}</p>}
    </div>
  );
}
