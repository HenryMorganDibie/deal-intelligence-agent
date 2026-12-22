// How a firm itself says founders should approach it. Recorded only from the firm's own pages, at firm level.
export type InvestorApproach = {
  route: "pitch_form" | "programme_application" | "contact_page" | "no_unsolicited" | "not_stated";
  url: string | null;
  note: string;
  checked_on: string;
};

export const APPROACH_LABELS: Record<InvestorApproach["route"], string> = {
  pitch_form: "Pitch form",
  programme_application: "Apply to programme",
  contact_page: "Contact page",
  no_unsolicited: "No unsolicited pitches",
  not_stated: "No founder route published",
};

export const APPROACH_FOOTNOTE =
  "Routes come from each firm's own pages and are rechecked from time to time. Firms change them, so confirm on the firm's page before you apply.";
