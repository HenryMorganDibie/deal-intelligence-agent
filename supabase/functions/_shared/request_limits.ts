export type EnvGetter = (name: string) => string | undefined;
export type Clock = () => number;

interface WindowCount {
  minute: number;
  count: number;
}

/** Read only the IP injected by our authenticated web proxy; never trust caller-supplied forwarding headers. */
export function clientIp(request: Request): string {
  return request.headers.get("x-deal-intel-client-ip")?.trim() || "unknown";
}

/** Mirrors the existing FastAPI process-local fixed-window throttle (120 requests/minute by default). */
export function createIpRateLimiter(
  getEnv: EnvGetter,
  clock: Clock = Date.now,
): (request: Request) => boolean {
  const configuredLimit = Number(getEnv("DEAL_INTEL_IP_PER_MINUTE") ?? "120");
  const perMinute = Number.isFinite(configuredLimit) && configuredLimit >= 0
    ? Math.floor(configuredLimit)
    : 120;
  const windows = new Map<string, WindowCount>();

  return (request: Request): boolean => {
    if (perMinute === 0) return false;
    const minute = Math.floor(clock() / 60_000);
    const ip = clientIp(request);
    const current = windows.get(ip);
    const count = current?.minute === minute ? current.count + 1 : 1;
    windows.set(ip, { minute, count });

    if (windows.size > 5000) {
      for (const [key, value] of windows) {
        if (value.minute !== minute) windows.delete(key);
      }
    }
    return count > perMinute;
  };
}
