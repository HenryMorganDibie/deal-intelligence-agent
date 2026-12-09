import { SITE } from "./site";

export type InviteChannel = "copy" | "email" | "whatsapp" | "native";

const PITCH =
  "I use Deal Intelligence for African deals, investors, companies and country risk across 54 markets, each figure linked to its source. Worth a look:";

/** The address that is shared. The utm tags are the site's existing campaign tags, so arrivals from invites show up
 * by channel in the admin source counts without any new tracking. */
export function inviteUrl(channel: InviteChannel): string {
  const base = typeof window !== "undefined" ? window.location.origin : SITE.url ?? "https://deal-intelligence.app";
  return `${base}/?utm_source=invite&utm_medium=${channel}`;
}

export function inviteEmailHref(): string {
  const body = `${PITCH}\n\n${inviteUrl("email")}`;
  return `mailto:?subject=${encodeURIComponent("Deal Intelligence for African markets")}&body=${encodeURIComponent(body)}`;
}

export function inviteWhatsAppHref(): string {
  return `https://wa.me/?text=${encodeURIComponent(`${PITCH} ${inviteUrl("whatsapp")}`)}`;
}

/** Share with the device's own sheet where there is one, otherwise copy the link. Returns what happened. */
export async function inviteNativeOrCopy(): Promise<"shared" | "copied" | "failed"> {
  try {
    if (typeof navigator !== "undefined" && typeof navigator.share === "function") {
      await navigator.share({ title: "Deal Intelligence", text: PITCH, url: inviteUrl("native") });
      return "shared";
    }
  } catch (e) {
    if ((e as { name?: string })?.name === "AbortError") return "failed";
  }
  try {
    await navigator.clipboard.writeText(inviteUrl("copy"));
    return "copied";
  } catch {
    return "failed";
  }
}
