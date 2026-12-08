export const defaultSiteSettings = {
  announcement: { on: false },
  signups: { open: true },
  ai: { on: true },
};

export function normalizeSiteSettings(data: unknown): Record<string, unknown> {
  if (!data || typeof data !== "object" || Array.isArray(data)) return defaultSiteSettings;
  return { ...defaultSiteSettings, ...data };
}
