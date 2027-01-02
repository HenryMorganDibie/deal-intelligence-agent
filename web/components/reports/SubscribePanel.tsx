import { feedLinks } from "../../lib/report-feed";

// How to follow new reports. Feeds work in any reader with no account; alerts go to an account's own email, Slack,
// Teams, Discord or Google Chat and need a free sign-in.
export function SubscribePanel({ className = "" }: { className?: string }) {
  const feeds = feedLinks();
  return (
    <section aria-labelledby="follow-heading" className={`panel p-5 sm:p-6 ${className}`}>
      <h2 id="follow-heading" className="h3 text-xl">Follow new reports</h2>
      <p className="mt-2 max-w-3xl text-sm leading-relaxed text-[color:var(--muted)]">
        Reports are added when they are published, with no fixed schedule. Choose how you want to hear about them.
      </p>
      <div className="mt-5 grid gap-6 md:grid-cols-2">
        <div>
          <h3 className="eyebrow">In a feed reader</h3>
          <p className="mt-1 text-xs text-[color:var(--dim)]">No account needed. Each topic has its own feed.</p>
          <ul className="mt-3 grid gap-1.5 text-sm">
            {feeds.map((f) => (
              <li key={f.label} className="flex flex-wrap items-baseline gap-x-3">
                <span className="min-w-[9rem] font-medium">{f.label}</span>
                <a className="text-verified hover:underline" href={f.rss}>RSS</a>
                <a className="text-verified hover:underline" href={f.json}>JSON Feed</a>
              </li>
            ))}
          </ul>
        </div>
        <div>
          <h3 className="eyebrow">In your inbox or team chat</h3>
          <p className="mt-1 text-sm leading-relaxed text-[color:var(--muted)]">
            With a free account, get a message when a new report is published, by email to your verified address, or in
            Slack, Microsoft Teams, Discord or Google Chat. Pick the topics you care about and stop at any time.
          </p>
          <p className="mt-3 text-sm">
            <a className="text-verified hover:underline" href="/app/watchlists#report-alerts">Set up report alerts</a>
          </p>
        </div>
      </div>
    </section>
  );
}
