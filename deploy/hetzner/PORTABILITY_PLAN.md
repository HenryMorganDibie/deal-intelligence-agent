# Cloudflare frontend + Hetzner API portability plan

Status: isolated implementation and CI validation in progress  
Working branch: `feat/hetzner-portable-hosting`  
Production status: unchanged. No server, tunnel, DNS, Supabase or Vercel production settings have been changed.

## Target architecture

- **Frontend:** existing Next.js application deployed to Cloudflare Workers using the Vinext compatibility layer and Cloudflare Vite plugin. Static assets are served through the Worker asset binding; the cache adapter uses Workers Cache and KV.
- **Python API:** the combined FastAPI application runs alone in one small Hetzner Cloud VM under Uvicorn.
- **Private connectivity:** Cloudflare Tunnel runs beside the API in Docker Compose. No API port is exposed publicly on the VM. Configure the tunnel hostname `api.deal-intelligence.app` to route to `http://api:8000` on the Compose network.
- **Data:** Supabase remains the database, authentication and storage platform. No database migration or Supabase plan change is part of this work.
- **Vercel:** existing root and web Vercel configs remain unchanged for a future return.

## Cost intent

Use the smallest Hetzner instance that passes API memory and workload tests. The previously checked CX23 starting price was €5.49/month, plus €0.50/month for IPv4, giving a conservative starting budget of €5.99/month before applicable taxes. Although Cloudflare Tunnel removes the need for inbound public access, retain the IPv4 line item until we verify the VM can reach Supabase and required upstream providers over IPv6 alone. Prices must be confirmed at checkout. Cloudflare Workers may fit the Free plan only while usage and feature quotas remain within its current limits; verify the account's plan and usage before production deployment.

## Repository facts

- The web app is Next.js 16 under `web/`.
- The API entry point is `api/index.py`; the auxiliary market snapshot and visible-page FastAPI routers are included by `api/hetzner.py`.
- The API is built from `deploy/hetzner/Dockerfile.api`, with Uvicorn added only through `requirements-hetzner.txt`; Vercel's existing dependency/runtime setup is preserved.
- The frontend API origin is compiled from `NEXT_PUBLIC_API_URL`; production target is `https://api.deal-intelligence.app`.
- The frontend Worker needs server-only `DEAL_INTEL_WEB_SECRET` and `AUTH_STATE_SECRET`. These must be stored as Cloudflare Worker secrets, never as public variables or committed files.
- The API keeps `DEAL_INTEL_API_SECRET`, `CRON_SECRET`, Supabase credentials and optional provider keys in the Hetzner-only environment file.
- GitHub Actions remain the scheduler for existing ingestion, refresh, enrichment and maintenance workflows. Do not duplicate them with VM cron jobs.
- The root Vercel config includes a weekday market-snapshot cron. Disable it only after the Hetzner API becomes primary; re-enable it when returning to Vercel to avoid missed or duplicate scheduled work.

## Implementation

- `web/cloudflare.config.ts` and `web/vite.config.ts` configure the Worker build, asset binding and cache adapters.
- `web/package.json` and its lockfile add the Vinext/Cloudflare toolchain without removing the existing Next.js scripts.
- `web/proxy.ts` accepts Cloudflare's `cf-connecting-ip` header while preserving the Vercel fallback; the API receives visitor IP only through the authenticated server-side proxy.
- `deploy/hetzner/compose.yaml` runs only FastAPI and cloudflared. It does not build or run the frontend and exposes no public API port.
- `deploy/hetzner/.env.api.example` and `.env.tunnel.example` contain placeholders only. Real values stay on the server.

## Validation and cutover sequence

1. Build and test the Cloudflare Worker from a clean checkout, without deploying it.
2. Build the API image, validate Compose, start it with CI-only credentials and verify `/api/health`.
3. Confirm the API image fits the smallest proposed VM by measuring peak memory during representative API requests.
4. Configure a Cloudflare Tunnel in the Cloudflare dashboard and save its token in the server-only `.env.tunnel` file.
5. Deploy the API and tunnel on Hetzner; confirm health and the API hostname through the tunnel.
6. Deploy an isolated Cloudflare Worker preview using the Hetzner API URL and real Worker secrets.
7. Test public pages, login/session refresh, MFA/profile gating, deals, markets, companies, investors, countries, research, write workflows, and authenticated API proxying.
8. Only after all acceptance checks pass, plan production Worker deployment and DNS/domain attachment. This requires explicit user approval.

## Vercel return path

- Keep `vercel.json`, `web/vercel.json`, existing Vercel adapters and deployment configuration untouched.
- Restore the Vercel frontend/API deployment and `NEXT_PUBLIC_API_URL` value when returning.
- Re-enable the Vercel market-snapshot cron when Vercel is primary.
- Keep the same Supabase project and data; no data migration should be needed.
- Do not merge or change production DNS until the user explicitly approves.

## Acceptance criteria

- Cloudflare Worker build and tests pass on a clean checkout.
- Hetzner API image builds and passes its health check.
- The API is reachable only through Cloudflare Tunnel, not a public VM port.
- Authenticated frontend proxy requests preserve verified user identity and visitor rate-limit identity.
- No production secrets are committed or baked into image layers.
- Supabase and Vercel production configuration remain unchanged.
