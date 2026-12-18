/** @type {import('next').NextConfig} */
const nextConfig = {
  reactStrictMode: true,
  poweredByHeader: false,
  // Browser calls to /api/data are rewritten to the API, and Next ends a proxied request after 30 seconds unless told
  // otherwise. A company brief takes 45 to 80 seconds, so the browser got an empty error while the API went on to
  // finish and save the brief. Two minutes covers the slowest brief; Cloudflare's own limit is 100 seconds.
  experimental: { proxyTimeout: 120_000 },
  // Sign-in was removed; keep old links working.
  // Public report pages and their images are the same for every visitor, so let the CDN
  // keep them. A surge (for example a newsletter link) is then served from the edge and
  // does not render on the origin server for each reader.
  async headers() {
    const edge = (seconds) => [{ key: "Cache-Control", value: `public, max-age=60, s-maxage=${seconds}, stale-while-revalidate=${seconds * 4}` }];
    return [
      { source: "/shared/research/:id", headers: edge(300) },
    ];
  },
  async redirects() {
    return [
      { source: "/login", destination: "/account", permanent: false },
      // Markets monitoring became portfolio alerts (Watchlists) plus valuation flags on Portfolio.
      { source: "/markets/monitoring", destination: "/markets/portfolio", permanent: true },
      { source: "/app/markets/monitoring", destination: "/markets/portfolio", permanent: true },
      // The site lives at deal-intelligence.app; the old vercel.app addresses forward there, path and query kept.
      ...["deal-intelligence-app.vercel.app", "deal-intelligence-zeta.vercel.app"].map((host) => ({
        source: "/:path*",
        has: [{ type: "host", value: host }],
        destination: "https://deal-intelligence.app/:path*",
        permanent: true,
      })),
    ];
  },
};

export default nextConfig;
