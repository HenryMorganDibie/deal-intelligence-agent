# Supabase Edge Function migration assessment

Status: branch-only implementation and test work. Nothing in this directory has been deployed to the hosted Supabase project.

## Safety boundary

- All source changes are on `cloudflare-migration-check`.
- Do not deploy functions, alter project secrets, apply database migrations, or change production routing as part of this work.
- The existing FastAPI API remains authoritative until a replacement is deployed and verified.
- Existing Supabase tables, RPCs, RLS policies, Auth, and production data remain unchanged.
- The Cloudflare frontend preview is isolated on `workers.dev`; no production DNS, custom domain, or Worker route has been changed.

## Runtime facts

The hosted Supabase project is healthy in `us-east-1`. It has no deployed Edge Functions and no development branches. Supabase Free Edge Functions have limits of 256 MB memory, 150 seconds wall-clock duration, 2 seconds CPU time per request, 150 seconds idle timeout, and 20 MB bundled function size. This is suitable for short I/O-bound handlers, not the existing Python research, valuation, and ingestion workload.

## Endpoint classification

### Implemented Edge Function source

| Existing route / capability | Edge Function | Current assessment |
|---|---|---|
| `GET /api/site-settings` | `site-settings` | Public read-only RPC with safe defaults and a 60-second cache. |
| `POST /api/track` | `track` | Validates the existing beacon contract, authenticates the server-side web proxy with `DEAL_INTEL_WEB_SECRET`, trusts visitor IP only from `x-deal-intel-client-ip`, and supports a database-backed atomic 120/minute shared limiter. It remains on the compatibility in-memory limiter until `DEAL_INTEL_SHARED_RATE_LIMIT_ENABLED=1` is set after applying the migration. |
| `POST /api/feedback` | `result-feedback` | Reuses the existing secret-protected `submit_result_feedback` RPC, validates existing request fields, reproduces the salted client hash from the authenticated proxy IP, and leaves the daily feedback cap in the database. |
| `POST /api/plan-event` | `plan-event` | Accepts only `see_plans`, receives account ID only from the JWT-verifying web proxy, and calls the existing `record_plan_event` RPC. Analytics failures remain fail-open, matching Python behavior. |
| Internal signed visible deal/event pages | `visible-page` | Verifies the same truncated HMAC-SHA256 signature as `src/visible_cdn.py`, validates kind/limit, and calls the existing `list_visible_page` RPC. Responses preserve the one-day shared-cache header. |
| Internal signed market snapshots | `market-snapshot-page` | Verifies the same HMAC signature as `src/visible_cdn.py`, validates snapshot kind, and calls the existing `list_market_snapshots` RPC. Responses preserve the one-hour shared-cache header. |
| `GET /api/market-briefs` and `GET /api/market-briefs/{id}` | `market-briefs` | Uses existing public `list_market_briefs` and `get_market_brief` RPCs, preserving the list/detail response shapes. |
| `GET /api/briefs/{id}` | `briefs` | Uses the existing public `get_brief` RPC for shareable brief records, preserving the row response shape. |
| `GET /api/deals` | `deals` | Requires the trusted web-proxy secret, loads visible deals through the existing signed `list_visible_page` RPC, preserves search/filter/pagination response fields, applies the Python behavioural tie-breaker and independent-story verification logic, and caches the dataset per isolate for five minutes. Requests with a dated review window (`since`) or a non-ISO2 country value intentionally remain on Python until those contracts are ported. |

The Cloudflare proxy prefers `cf-connecting-ip` when forwarding visitor IPs, with Vercel headers as fallback. The four browser-facing proxy routes are opt-in and disabled unless their respective environment flag is set:

- `SUPABASE_SITE_SETTINGS_EDGE_ENABLED=1`
- `SUPABASE_TRACKING_EDGE_ENABLED=1`
- `SUPABASE_FEEDBACK_EDGE_ENABLED=1`
- `SUPABASE_PLAN_EVENT_EDGE_ENABLED=1`
- `SUPABASE_MARKET_BRIEFS_EDGE_ENABLED=1`
- `SUPABASE_BRIEFS_EDGE_ENABLED=1`
- `SUPABASE_DEALS_EDGE_ENABLED=1`

The two signed visible-data functions are server-to-server endpoints; they are not enabled from browser code. `src/visible_cdn.py` now supports an optional `SUPABASE_FUNCTIONS_URL` base. When set, the existing Python API will call `/visible-page` and `/market-snapshot-page` on that Supabase Functions base; when unset, it retains the existing Vercel CDN path. This does not change current production behavior unless that environment variable is configured.

`DEAL_INTEL_SHARED_RATE_LIMIT_ENABLED=1` is an additional server-side function setting for `track`, `result-feedback`, `plan-event`, and `deals`; enable it only after applying `20261204133000_edge_request_rate_limits.sql`. It activates an atomic Postgres upsert counter shared across Edge Function isolates. The database stores only a keyed SHA-256 digest of the visitor IP, not the raw address. If the shared limiter RPC is unavailable, tracking and feedback fail closed; plan-event analytics remain fail-open to preserve existing behavior.

None of these nine functions is deployed. No hosted database migration has been applied, no Supabase secrets have been changed, and no frontend proxy flag has been enabled. The new functions are therefore not yet serving production traffic.

### Requires more review

- Shared research retrieval: currently calls Python `shared_research.public_view` to redact contacts, clean scraped markup, and remove internal audit fields. Do not bypass this sanitization.
- Watchlists: creation checks plan limits, validates webhook destinations against public DNS, and assigns authenticated ownership. Retrieval also computes matches from market/deal datasets in Python.
- Main public data routes: deals, countries, investors, companies, and market views still depend on the Python API's filtering, enrichment, and data-loading behavior. The two signed data functions are an internal CDN primitive, not a drop-in replacement for all these routes.

### Keep in Python until separately ported

- Company analysis, financial profile and governance extraction.
- Valuation models, DCF/LBO, scenarios, simulations and XLSX generation.
- AI research and country/sector reports.
- Market ingestion, snapshots, intraday refresh and instruments.
- Deal/investor/company ranking and calculations that depend on local Python engines and datasets.
- Existing cron handlers until authentication, scheduling and runtime behavior have a tested replacement.

## Cloudflare Python Worker compatibility probe

A branch-only local Python Worker probe now starts the existing FastAPI app and returns HTTP 200 for the health route and six read routes: currencies, countries, coverage, deals, investors, and Nigeria country detail. The test intentionally runs without production API secrets; the health payload reports `configured: false`. These HTTP 200s prove local import/route compatibility only, not live Supabase data access.

This is not a production-ready replacement for the Python API on Cloudflare Free:

- The existing data-loading path uses synchronous `httpx.post` calls. Cloudflare Python Workers support asynchronous HTTP clients; synchronous network clients in the current API need refactoring before live Supabase reads can be relied on.
- The country-detail smoke route took about 21 seconds wall-clock in the local Worker probe. That is not a direct Cloudflare CPU measurement, but it is a significant performance warning.
- The local Worker bundler enumerated roughly 62.5 MiB of modules/data, close to the 64 MiB Worker bundle ceiling.
- Cloudflare Workers Free allows only 10 ms CPU time per request. The full Python API includes CPU-heavy ranking, risk, research and valuation routes, so deploying it wholesale to Free is not a safe plan.

The Python Worker probe is retained as evidence and is not wired to the frontend or deployed to Cloudflare. The practical path is to keep porting small I/O-bound routes to Supabase Edge Functions and leave heavy Python workloads on a suitable Python host.

## Compatibility and security requirements

Before any frontend route is enabled:
1. Preserve the same method, path, request/response contract and status behavior.
2. Test same-origin proxy behavior, CORS, cache headers, and error handling from Cloudflare preview.
3. Keep `DEAL_INTEL_API_SECRET` and `DEAL_INTEL_WEB_SECRET` server-side only.
4. Keep RPC secret checks and database-side daily limits authoritative.
5. Preserve request-size validation, malformed JSON behavior, rate limiting, and timeouts.
6. Keep the Python route available as rollback until cutover is explicitly approved.

## Secret prerequisites before an isolated deployment

- Supabase provides the project URL and publishable/anonymous API key to Edge Functions; the handlers accept either `SUPABASE_ANON_KEY` or `SUPABASE_PUBLISHABLE_KEY`.
- `DEAL_INTEL_API_SECRET` is required by `track`, `result-feedback`, `plan-event`, `visible-page`, `market-snapshot-page`, and `deals` to authorize their existing private RPCs and server-side data reads.
- `DEAL_INTEL_WEB_SECRET` is required by `track`, `result-feedback`, `plan-event`, and `deals` to authenticate requests arriving from the Cloudflare server-side proxy. The two signed visible-data functions use the API HMAC and do not need the web-proxy secret.
- `DEAL_INTEL_SHARED_RATE_LIMIT_ENABLED=1` is a non-secret function setting for `track`, `result-feedback`, `plan-event`, and `deals`; set it only after applying the rate-limit migration. `DEAL_INTEL_IP_PER_MINUTE` is optional and defaults to 120.
- `site-settings`, `market-briefs`, and `briefs` are public read-only functions using existing public RPCs; they do not need either Deal Intelligence secret.
- The Python API may use `SUPABASE_FUNCTIONS_URL=https://<project-ref>.supabase.co/functions/v1` to use the two signed data functions after they are deployed.
- Never put either secret in browser code, committed files, or a non-secret Worker variable. Do not copy secret values into this repository.

## Deployment plan

1. Continue source-level tests on this branch.
2. A Supabase development branch does not currently exist. Creating one may incur hourly compute and other usage charges; do not create one until the quoted cost is reviewed and accepted.
3. Deploy to an isolated Supabase development branch/project only if its cost is explicitly accepted.
4. Verify the functions against a non-production database and test the opt-in Cloudflare proxy flags there.
5. Only after explicit approval, plan production function deployment and route cutover.

## Current implementation and CI status

- Nine Edge Function handlers are implemented on the migration branch: `site-settings`, `track`, `result-feedback`, `plan-event`, `visible-page`, `market-snapshot-page`, `market-briefs`, `briefs`, and `deals`.
- The signed visible-data functions have HMAC parity tests against the Python implementation, mocked RPC contract tests, and generic upstream error handling.
- The public brief functions have mocked RPC contract tests, UUID validation, CORS preflight handling, and opt-in Cloudflare proxy routes. Their flags default to `0`, so the Python API remains the fallback until functions are deployed and the flags are deliberately enabled.
- The `deals` function ports the existing Python search filters, behavioural tie-breaker and independent-source grouping. The Cloudflare proxy only routes undated deals requests when its flag is enabled; requests with a `since` window or a country name/ISO3 value remain on Python so `review_flags` and country normalization are not silently dropped. The proxy sends the trusted web secret and Cloudflare-derived visitor IP to the function.
- CI run `47348463328`: 78 Deno tests passed; all nine handlers and shared logic type-check; the PostgreSQL 17 rate-limit migration integration test passed; local Supabase Edge Runtime smoke tests passed for site-settings, invalid proxy authentication, signed-page rejection, public brief route validation, deals proxy authentication and country validation, and supported CORS preflight routes.
- The Cloudflare frontend source configuration is now committed under `web/`: Vite/vinext config, Worker bindings, observability, TypeScript types, dependency lock and patched toolchain versions. Run `47347305562` passed dependency audit, TypeScript checks, market tests, Worker build, isolated preview deployment, and route smoke tests. The committed frontend setup no longer depends on CI-only dependency fixes.
- The Python Worker compatibility workflow tests the local FastAPI runtime and representative routes without production secrets. A separate isolated preview deployment confirmed that the full Python API exceeds the Workers Free CPU limit during imports; the preview deployment workflow is therefore gated until the account is on Workers Paid.
- A real Cloudflare Python Worker preview deployment was achieved at approximately 57.8 MiB, below the 64 MiB bundle ceiling. However, deployed module probes returned `CpuLimitExceeded` while importing `src.hosted_market`, `src.agents.signal_agent`, and the API router groups. This is a measured failure on Workers Free's 10 ms CPU budget, not a speculative compatibility concern.
- The Python API preview workflow is now gated behind the GitHub Actions repository variable `CLOUDFLARE_WORKERS_PAID_ENABLED=true`. Its Wrangler config sets a 30-second CPU limit, which requires Cloudflare Workers Paid. The Paid plan has a $5/month account minimum, 10 million included requests/month, and 30 million CPU milliseconds included; the default per-request CPU limit is 30 seconds. No plan upgrade has been made.
- A portable Python API container is now checked in (`Dockerfile`, `.dockerignore`). Container CI run `47359452368` built the image, validated the Oracle Compose/Tunnel config, built an ARM64 image for Oracle Ampere, and passed authenticated health plus 12 core read-route smoke tests against the existing Supabase project. The x86_64 image was constrained to 1 vCPU and 1 GiB RAM. This proves the FastAPI app works in a conventional CPython container; it does not prove an external cloud deployment.
- A manual-only Cloud Run preview workflow is checked in. It uses GitHub OIDC, Secret Manager, `min-instances=0`, `max-instances=1`, 1 vCPU, 1 GiB and request-based billing. Cloud Run's published free tier includes 2 million requests, 180,000 vCPU-seconds and 360,000 GiB-seconds/month, but a billing account is required and usage beyond the free tier can incur charges. Budget alerts are not a hard spending cap. No GCP project or service has been created.
- An Oracle Cloud Always Free VM is documented as the alternative when a billing-account-based service is unacceptable; it provides up to 2 OCPUs and 12 GB RAM on Ampere A1, subject to regional capacity, but requires the account owner to maintain the VM and Cloudflare Tunnel.
- The atomic rate-limit SQL migration is covered by a PostgreSQL 17 integration test in CI; it has not been applied to the hosted Supabase project.
- `main` remains unchanged. No production Worker, Supabase function, database migration, secret, DNS record, or API route has been changed.

## Merge readiness decision

This branch is **not yet a Vercel-independent production replacement**.

- The Cloudflare frontend preview is healthy. Its API base prefers `PYTHON_API_BASE_URL`, then `CLOUD_RUN_API_URL`, then the isolated Python Worker preview when `CLOUDFLARE_WORKERS_PAID_ENABLED=true`; without any of those settings it falls back to the paused `https://api.deal-intelligence.app`.
- Nine Edge Function handlers have source-level and local-runtime validation, but none is deployed to hosted Supabase. The Cloudflare route flags all default to `0`.
- The deals, brief and site/telemetry Edge Functions are the first tranche. Countries, investors, events, market overview and research/analysis/valuation/report routes remain on the Python API; they can stay there if the paid Worker or Cloud Run path passes end-to-end validation, otherwise they need further Edge Function ports.
- The full Python API is not viable on Cloudflare Workers Free: deployed imports hit the 10 ms CPU limit. A Workers Paid preview is gated behind `CLOUDFLARE_WORKERS_PAID_ENABLED=true`. The portable Python container is validated in CI, and the Cloud Run preview workflow is prepared but not executed because GCP billing and credentials have not been configured.
- The latest branch comparison reports the migration branch ahead of `main`, zero behind, with 71 changed files. Its commit history includes many iterative CI-fix commits, so commit count is not a feature count or GitHub's final PR mergeability result. No PR has been opened and nothing has been merged.
- Temporary Worker diagnostic endpoints were removed from the final preview adapter; no diagnostic route is intended for production.

Recommendation: do not merge this as the production cutover yet. The container is now portable and its core read routes pass CI, but the Python API still needs a real hosted preview. If a GCP billing account is acceptable, configure the documented GitHub OIDC/Secret Manager prerequisites, run the manual Cloud Run preview, set the `PYTHON_API_BASE_URL` repository variable (or the `CLOUD_RUN_API_URL` fallback), and validate the Cloudflare frontend against it. If a billing account is not acceptable, provision an Oracle Always Free VM and use the documented container there. Keep the nine Edge Function switches off until they are deployed and validated in an isolated environment. Production deployment, secrets, database migration, DNS, and merge remain for explicit approval.
