# Supabase Edge Function migration assessment

Status: branch-only implementation and test work. Nothing in this directory has been deployed to the hosted Supabase project.

## Safety boundary

- All source changes are on `cloudflare-migration-check`.
- Do not deploy functions, alter project secrets, apply database migrations, or change production routing as part of this work.
- The existing FastAPI API remains authoritative until a replacement is deployed and verified.
- Existing Supabase tables, RPCs, RLS policies, Auth, and production data remain unchanged.

## Runtime facts

The hosted Supabase project is healthy in `us-east-1`. It currently has no deployed Edge Functions and no development branches. Supabase Free Edge Functions have limits of 256 MB memory, 150 seconds wall-clock duration, 2 seconds CPU time per request, 150 seconds idle timeout, and 20 MB bundled function size. This is suitable for short I/O-bound handlers, not the existing Python research, valuation, and ingestion workload.

## Endpoint classification

### First migration group

| Existing route | Edge Function | Current assessment |
|---|---|---|
| `GET /api/site-settings` | `site-settings` | Public read-only RPC with safe defaults and a 60-second cache. Best first candidate for an isolated preview test. |
| `POST /api/track` | `track` | Validates the existing beacon contract, authenticates the server-side web proxy with `DEAL_INTEL_WEB_SECRET`, trusts the visitor IP only from `x-deal-intel-client-ip`, and supports a database-backed atomic 120/minute shared limiter. It remains on the compatibility in-memory limiter until `DEAL_INTEL_SHARED_RATE_LIMIT_ENABLED=1` is set after applying the migration. |
| `POST /api/feedback` | `result-feedback` | Reuses the existing secret-protected `submit_result_feedback` RPC, validates the existing request fields, reproduces the salted client hash from the authenticated proxy IP, and leaves the daily feedback cap in the database. |
| `POST /api/plan-event` | `plan-event` | Accepts only `see_plans`, receives account ID only from the JWT-verifying web proxy, and calls the existing `record_plan_event` RPC. Analytics failures remain fail-open, matching Python behavior. |

The Cloudflare proxy prefers `cf-connecting-ip` when forwarding visitor IPs, with Vercel headers as fallback. All four frontend proxy routes are opt-in and disabled unless their respective environment flag is set:

- `SUPABASE_SITE_SETTINGS_EDGE_ENABLED=1`
- `SUPABASE_TRACKING_EDGE_ENABLED=1`
- `SUPABASE_FEEDBACK_EDGE_ENABLED=1`
- `SUPABASE_PLAN_EVENT_EDGE_ENABLED=1`

None is enabled by default. `DEAL_INTEL_SHARED_RATE_LIMIT_ENABLED=1` is an additional server-side function setting for `track`, `result-feedback`, and `plan-event`; enable it only after applying `20261204133000_edge_request_rate_limits.sql`. It activates an atomic Postgres upsert counter shared across Edge Function isolates. The database stores only a keyed SHA-256 digest of the visitor IP, not the raw address. If the shared limiter RPC is unavailable, tracking and feedback fail closed; plan-event analytics remain fail-open to preserve existing behavior. No Edge Function is deployed, so the routes are not yet ready for end-to-end cutover.

### Requires more review

- Shared research retrieval: currently calls Python `shared_research.public_view` to redact contacts, clean scraped markup, and remove internal audit fields. Do not bypass this sanitization.
- Watchlists: creation checks plan limits, validates webhook destinations against public DNS, and assigns authenticated ownership. Retrieval also computes matches from market/deal datasets in Python.

### Keep in Python

- Company analysis, financial profile and governance extraction.
- Valuation models, DCF/LBO, scenarios, simulations and XLSX generation.
- AI research and country/sector reports.
- Market ingestion, snapshots, intraday refresh and instruments.
- Deal/investor/company ranking and calculations that depend on local Python engines and datasets.
- Existing cron handlers until authentication, scheduling and runtime behavior have a tested replacement.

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
- `DEAL_INTEL_API_SECRET` must be configured as a Supabase Edge Function secret for `track`, `result-feedback`, and `plan-event`. It authorizes the existing private RPCs.
- `DEAL_INTEL_WEB_SECRET` must be configured as a Supabase Edge Function secret for those same three functions. It authenticates requests arriving from the Cloudflare server-side proxy.
- `DEAL_INTEL_SHARED_RATE_LIMIT_ENABLED=1` is a non-secret function setting for `track`, `result-feedback`, and `plan-event`; set it only after applying the rate-limit migration. `DEAL_INTEL_IP_PER_MINUTE` is optional and defaults to 120.
- `site-settings` is public and read-only; it does not need either Deal Intelligence secret.
- Never put either secret in browser code, committed files, or a non-secret Worker variable. Do not copy the values into this repository.

## Deployment plan

1. Continue source-level tests on this branch.
2. A Supabase development branch does not currently exist. Creating one may incur hourly compute and other usage charges; do not create one until the quoted cost is reviewed and accepted.
3. Deploy to an isolated Supabase development branch/project only if its cost is explicitly accepted.
4. Verify the functions against a non-production database and test the opt-in Cloudflare proxy flags there.
5. Only after explicit approval, plan production function deployment and route cutover.

## Current implementation status

- `track`: proxy-secret authentication, trusted proxy IP, compatibility process-local throttle, optional database-backed shared atomic limiter, payload validation and mocked RPC contract tests.
- `site-settings`: safe defaults, public RPC read, cache behavior and mocked handler tests.
- `result-feedback`: proxy-secret authentication, client hash parity, validation, database daily-cap handling and mocked RPC tests.
- `plan-event`: proxy-secret authentication, verified account attribution from the web proxy, strict event/source validation, fail-open RPC behavior and mocked RPC tests.
- The plan-event function has `verify_jwt = false` because it performs its own server-proxy authentication; the proxy supplies account identity only after verifying the user's Supabase JWT.
- CI run `47335125235`: 38 Deno tests passed; all four handlers type-check; the SQL migration passed PostgreSQL 17 integration checks for fixed windows, independent clients, and 12 concurrent requests sharing a one-request limit.
- Cloudflare preview build and isolated preview deployment passed in run `47332104648`: https://deal-intelligence-preview-deal-intelligence-frontend.henrymorgandibie.workers.dev. The Edge Function proxy flags remain off, so the preview still uses its existing API route behavior.
- The atomic rate-limit SQL migration is covered by a PostgreSQL 17 integration test in CI; it has not been applied to the hosted Supabase project.
