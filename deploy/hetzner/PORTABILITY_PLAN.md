# Hetzner portability migration

Status: discovery and first web-container scaffold  
Working branch: `feat/hetzner-portable-hosting`  
Production status: unchanged. This branch does not switch DNS, deploy to a server, or modify Vercel projects.

## Goals

- Run the existing Next.js web app and FastAPI API on a general-purpose Linux host.
- Keep Supabase as the managed Postgres/Auth platform.
- Keep GitHub Actions as the existing collection, refresh, evaluation, and maintenance runner where practical.
- Preserve the Vercel project configuration and a clean route back to Vercel Hobby.
- Keep host-specific details in deployment files and environment configuration, not application business logic.

## Repository facts confirmed during discovery

- The web application is a Next.js 16 app under `web/`, with Node.js `>=20.9`.
- The web app has a separate Vercel configuration at `web/vercel.json`.
- The API is FastAPI, exposed through `api/index.py`, and the root Vercel configuration maps API routes to that app.
- The root Vercel config currently sets a 180-second function limit for `api/index.py`, a 300-second limit for `api/market_snapshot.py`, and includes a weekday market-snapshot cron.
- The frontend calls the API using `NEXT_PUBLIC_API_URL`; the public site URL is configured with `NEXT_PUBLIC_SITE_URL`.
- The web app also uses server-only configuration including `DEAL_INTEL_WEB_SECRET`, `AUTH_STATE_SECRET`, Supabase credentials, and other integration secrets. These must be injected at runtime and never copied into the image.
- The README describes GitHub Actions as the runner for many ingestion, refresh, enrichment, evaluation, and maintenance jobs. Those jobs should not be blindly duplicated as host cron tasks.
- `requirements-dev.txt` includes `-r requirements.txt`, but the inspected repository revision did not return a root `requirements.txt` file. A production API image must not be authored until the actual runtime dependency manifest is located or reconstructed and verified.
- The web app imports Vercel Analytics. This is telemetry, not core application hosting, and must be reviewed for graceful operation outside Vercel before calling the container fully portable.

## Initial implementation

- `web/Dockerfile.hetzner` builds and runs the existing Next.js app as a non-root user.
- `NEXT_PUBLIC_API_URL` and `NEXT_PUBLIC_SITE_URL` are build arguments because Next.js inlines public environment variables during the build.
- Server-only secrets remain runtime environment variables; no secrets are baked into the image.

## Migration sequence

1. **Complete the dependency and runtime audit.** Locate the canonical API runtime requirements; inventory all environment variables; inspect FastAPI startup, lifespan, static/data files, and any filesystem writes.
2. **Containerize the API.** Add a dedicated runtime dependency lock/manifest, health endpoint check, non-root image, and explicit persistent-storage policy. Do not mount ephemeral application state as durable storage.
3. **Add local orchestration.** Create Docker Compose for web, API, reverse proxy, health checks, and restart policies. Keep Supabase external.
4. **Externalize scheduled work deliberately.** Inventory each Vercel Cron and GitHub Actions workflow. Move only workloads that truly need a persistent host; retain GitHub Actions where it is already the better scheduler.
5. **Add deployment automation.** Use GitHub Actions and protected environment secrets for repeatable deployment. Never put production secrets in the repository or Docker build arguments.
6. **Test without touching production.** Exercise sign-in/session refresh, API proxying, CORS, research, deals, markets, portfolios, billing callbacks, cron authentication, uploads/exports, and cold-start/restart behavior.
7. **Cut over only after acceptance.** Back up relevant configuration, test both domains, then switch DNS/reverse-proxy routing with a rollback plan.

## Vercel Hobby return path

- Keep `vercel.json`, `web/vercel.json`, the Vercel ignore scripts, and both existing Vercel project definitions.
- Keep the web and API deployables independently buildable.
- Keep the frontend API origin configurable through `NEXT_PUBLIC_API_URL`.
- Keep API business logic independent of the host. For Vercel, retain the existing FastAPI function adapters; for Hetzner, run the same FastAPI app under an ASGI server.
- Persistent workers and long-running schedules must remain optional. On Hobby, use supported GitHub Actions/managed scheduling and serverless-compatible endpoints instead.
- Do not merge this branch or change production DNS until the user explicitly approves the completed migration.

## Open blockers / decisions

- Confirm the actual root API dependency manifest. The checked revision has a dangling `requirements-dev.txt` include.
- Verify whether the existing API can be started with a standard ASGI command and identify the canonical import path.
- Review all Vercel-specific imports and APIs, especially Analytics and any runtime-only integrations.
- Select a Hetzner region and instance only after measuring expected CPU/RAM use and latency to the primary users.
- Decide whether Cloudflare will proxy both domains and manage TLS at the edge, with origin-only access enforced on the server.
- No server has been purchased or provisioned yet; monthly cost begins only after the user approves a server.

## Acceptance criteria

- A clean checkout builds both containers from documented commands.
- The API and web health checks pass after restart.
- No production secrets are present in image layers or repository files.
- The existing Supabase project and data remain untouched.
- A tested Vercel redeployment procedure remains available.
- The production domain can be switched back without code changes or data migration.
