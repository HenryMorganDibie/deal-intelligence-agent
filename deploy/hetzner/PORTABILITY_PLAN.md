# Hetzner portability migration

Status: web/API containers, Compose and Caddy scaffolds committed; CI validation in progress  
Working branch: `feat/hetzner-portable-hosting`  
Production status: unchanged. This branch does not switch DNS, deploy to a server, or modify Vercel projects.

## Goals

- Run the existing Next.js web app and FastAPI API on a general-purpose Linux host.
- Keep Supabase as the managed Postgres/Auth platform.
- Keep GitHub Actions as the existing collection, refresh, evaluation, and maintenance runner where practical.
- Preserve Vercel project configuration and a clean return to Vercel Hobby.
- Keep host-specific details in deployment files and environment configuration, not application business logic.

## Repository facts confirmed

- The web application is a Next.js 16 app under `web/`, with Node.js `>=20.9`.
- The web app has a separate Vercel configuration at `web/vercel.json`.
- The API is FastAPI. The primary app is `api/index.py`; two auxiliary FastAPI apps are `api/market_snapshot.py` and `api/visible_page.py`.
- The root Vercel config sets a 180-second function limit for `api/index.py`, a 300-second limit for `api/market_snapshot.py`, and a weekday market-snapshot cron.
- The market snapshot app was placed in Paris on Vercel because at least one exchange source returned 403 from the US region. A European Hetzner region is therefore the first region to evaluate.
- The root `requirements.txt` is the deliberately small hosted API dependency set. It does not include an ASGI server because Vercel supplies the function runtime.
- `requirements-hetzner.txt` adds Uvicorn without changing Vercel's `requirements.txt`.
- The web app calls the API using `NEXT_PUBLIC_API_URL`; its public site URL is configured with `NEXT_PUBLIC_SITE_URL`. These public values are compiled into Next.js at build time.
- The web app also uses server-only configuration including `DEAL_INTEL_WEB_SECRET`, `AUTH_STATE_SECRET`, Supabase credentials, and other integration secrets. Inject these at runtime; never bake them into images.
- The README describes GitHub Actions as the runner for many ingestion, refresh, enrichment, evaluation, and maintenance jobs. Those jobs should not be blindly duplicated as host cron tasks.
- The API defaults `DEAL_INTEL_DATA_DIR` to a temporary directory for Vercel. The container sets it to `/data`; this directory must be mounted to persistent storage if any local runtime data is required.
- The API uses proxy-derived client IPs for rate limiting. The reverse proxy must be the only public path to the container, and forwarded headers must only be trusted from that proxy.
- The web app imports Vercel Analytics. It is telemetry rather than core application hosting and must be reviewed for graceful operation outside Vercel.

## Initial implementation

- `web/Dockerfile.hetzner` builds and runs the existing Next.js app as a non-root user.
- `web/.dockerignore` excludes local build artifacts and secrets from the web image context.
- `requirements-hetzner.txt` adds Uvicorn while preserving the Vercel dependency list.
- `api/hetzner.py` combines the three existing FastAPI route sets into one ASGI app without changing their original route paths.
- `deploy/hetzner/Dockerfile.api` builds the combined API as a non-root Python 3.13 container with a health check and a configurable persistent data directory.
- `deploy/hetzner/compose.yaml` runs web, API and Caddy with private service networking and a named data volume.
- `deploy/hetzner/Caddyfile` routes the two production domains and provisions HTTPS automatically.
- `.env.*.example` files document the separate build-time, API runtime and web runtime settings. Real secret files are intentionally not committed.
- Root `.dockerignore` excludes development artifacts and secrets but retains runtime data files, docs and evaluation assets.

## Migration sequence

1. **Finish runtime audit.** Inventory every environment variable, filesystem write, source-data file and external integration.
2. **Validate images in CI.** Build both containers from clean checkout. Resolve all build failures before provisioning a server.
3. **Validate Compose.** Copy the three example environment files to `.env.build`, `.env.api`, and `.env.web`; fill them from existing project settings; run `docker compose --env-file deploy/hetzner/.env.build -f deploy/hetzner/compose.yaml config` before starting anything.
4. **Externalize scheduled work deliberately.** Keep GitHub Actions as the scheduler for existing workflows. The root Vercel config also has one weekday market-snapshot cron; disable that Vercel cron while Hetzner is primary to avoid duplicate execution, then re-enable it when returning to Vercel Hobby.
5. **Add deployment automation.** Use GitHub Actions and protected environment secrets. Never put production secrets in the repository or Docker build arguments.
6. **Test without touching production.** Exercise sign-in/session refresh, API proxying, CORS, research, deals, markets, portfolios, billing callbacks, cron authentication, uploads/exports, and restart behavior.
7. **Cut over only after acceptance.** Back up configuration, test both domains, then switch DNS/reverse-proxy routing with a rollback plan.

## Vercel Hobby return path

- Keep `vercel.json`, `web/vercel.json`, the Vercel ignore scripts, and both existing Vercel project definitions.
- Keep web and API deployables independently buildable.
- Keep the frontend API origin configurable through `NEXT_PUBLIC_API_URL`.
- Keep API business logic independent of the host. Vercel continues using its existing function adapters; Hetzner runs the combined app under Uvicorn.
- Persistent workers and long-running schedules remain optional. On Hobby, use supported GitHub Actions/managed scheduling and serverless-compatible endpoints.
- Do not merge this branch or change production DNS until the user explicitly approves the completed migration.

## Open checks / decisions

- Verify Vercel Analytics behavior outside Vercel.
- Review whether the current per-process in-memory rate limiter needs a shared limiter when running multiple API workers. Start with one worker unless this is resolved.
- Review filesystem writes and confirm whether `/data` needs persistence or can be ephemeral.
- Select a Hetzner region and instance only after measuring CPU/RAM use and latency to the primary users.
- Decide whether Cloudflare will proxy both domains and manage TLS at the edge, with origin-only access enforced on the server.
- No server has been purchased or provisioned; monthly cost begins only after the user approves a server.

## Acceptance criteria

- A clean checkout builds both containers from documented commands.
- The API and web health checks pass after restart.
- No production secrets are present in image layers or repository files.
- The existing Supabase project and data remain untouched.
- A tested Vercel redeployment procedure remains available.
- Production domains can be switched back without code changes or data migration.


## First deployment commands (after a server is approved)

From the repository root on the server:

```bash
cp deploy/hetzner/.env.build.example deploy/hetzner/.env.build
cp deploy/hetzner/.env.api.example deploy/hetzner/.env.api
cp deploy/hetzner/.env.web.example deploy/hetzner/.env.web
# Edit the three local files; do not commit them.
docker compose --env-file deploy/hetzner/.env.build -f deploy/hetzner/compose.yaml config
docker compose --env-file deploy/hetzner/.env.build -f deploy/hetzner/compose.yaml up -d --build
docker compose --env-file deploy/hetzner/.env.build -f deploy/hetzner/compose.yaml ps
```

Open only TCP 80 and 443 to the internet. Keep ports 3000 and 8000 private to the Docker network. Point the apex web domain and API subdomain to the server before expecting Caddy to issue certificates. Keep Cloudflare proxy/TLS mode consistent with the Caddy origin certificate.

The deployment has not been executed because no Hetzner server or production environment credentials have been provisioned.
