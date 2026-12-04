# Supabase Edge Function migration assessment

Status: branch-only implementation plan. Nothing in this directory has been deployed to the hosted Supabase project.

## Safety boundary

- All source changes are on `cloudflare-migration-check`.
- Do not deploy functions, alter project secrets, apply database migrations, or change production frontend/API routing as part of this work.
- The existing FastAPI API remains authoritative until a replacement is deployed and verified.
- Existing Supabase tables, RPCs, RLS policies, Auth, and production data remain unchanged.

## Runtime facts

The hosted Supabase project is healthy in `us-east-1`. It currently has no deployed Edge Functions. Current documented Edge Function limits on Free are 256 MB memory, 150 seconds wall-clock duration, 2 seconds CPU time per request, 150 seconds idle timeout, and 20 MB bundled function size. These make the runtime suitable for short I/O-bound handlers, not the existing Python research/valuation/ingestion workload.

## Endpoint classification

### Initial low-risk candidates

| Existing route | Existing implementation | Proposed Edge Function | Notes |
|---|---|---|---|
| `POST /api/track` | `src/hosted_market.py` | `track` | Handler authenticates the server-side web proxy with `DEAL_INTEL_WEB_SECRET`, accepts the visitor IP only through the proxy's `x-deal-intel-client-ip` header, and mirrors the existing process-local 120/minute throttle. The Cloudflare proxy now prefers `cf-connecting-ip` when forwarding that address. **Still not cutover-ready:** the frontend proxy is not yet routed to this function, and the limiter is process-local just like the existing FastAPI limiter, not globally distributed. |
| `GET /api/site-settings` | `src/hosted_market.py` | `site-settings` | Public read-only RPC; safe to cache briefly. No schema change. |
| `POST /api/feedback` | `src/hosted_market.py` | `result-feedback` | Requires `DEAL_INTEL_WEB_SECRET` from the server-side proxy, derives the same salted IP hash as Python, and calls the existing secret-protected RPC. The existing database RPC retains the 10-per-day limit. No schema change. |
| `POST /api/feedback` | `src/hosted_market.py` | `result-feedback` | Reuses the existing secret-protected `submit_result_feedback` RPC and reproduces the salted client hash from the authenticated proxy IP. Daily feedback limits remain in the database. |

These are source-only candidates. They are not yet wired into the frontend or deployed. `site-settings` is the first cutover candidate, followed by `result-feedback`. `track` has parity with the existing process-local throttle but still needs preview routing and gateway-header verification.

### Candidates requiring more review before implementation

- `POST /api/plan-event`: relies on `src.request_identity` and `src.plans`; requires careful JWT/session verification and plan-event semantics.
- Shared research retrieval: confirm RPC arguments, visibility rules, and output shape before porting.
- Watchlists: creation calls `plans.check_alert_slot`, validates webhook destinations against public DNS, and assigns authenticated ownership. Do not port as a simple database proxy. Retrieval also computes matches from market/deal datasets in Python.

### Keep in Python

- Company analysis, financial profile and governance extraction.
- Valuation models, DCF/LBO, scenarios, simulation and XLSX generation.
- AI research and country/sector reports.
- Market ingestion, snapshots, intraday refresh and instruments.
- Deal/investor/company ranking and calculations that depend on local Python engines and datasets.
- Existing cron handlers until their authentication, scheduling, and runtime behavior have a tested replacement.

## Compatibility requirements

Before frontend routing is changed, each migrated handler must pass:
1. Same method, path, query/body contract, status codes, and response JSON as the current API.
2. CORS behavior tested from the production domain and the Cloudflare preview.
3. Secret values are server-side only; never place `DEAL_INTEL_API_SECRET` or service-role credentials in browser code.
4. Existing RPC permissions and secret checks remain authoritative.
5. Request-size validation, malformed JSON handling, rate/abuse controls, and timeout behavior are tested.
6. Existing Python route remains available as rollback until cutover is explicitly approved.

## Deployment plan

1. Develop and test functions locally from this branch.
2. No Supabase development branches currently exist for this project. Creating one may incur hourly compute and other usage charges; do not create one until the quoted cost is reviewed and accepted.
3. Deploy to an isolated Supabase development branch/project only if its cost is explicitly accepted.
4. Verify contracts against a non-production database.
5. Wire preview frontend to the isolated function URLs and run end-to-end tests.
6. Only after explicit approval, plan production function deployment and route cutover.

## Current implementation status

- `track`: handler, proxy-secret check, trusted visitor-IP handling, and 120/minute per-isolate throttle implemented; 14 handler/logic tests pass. Preview routing and Supabase gateway-header verification remain.
- `site-settings`: handler and normalization logic implemented; 6 handler/logic tests pass. First candidate for isolated preview integration.
- `result-feedback`: handler, proxy-secret check, salted client-IP hash, and database-backed 10/day limit preserved; 5 handler tests pass.
- CI run `47331689037`: all 25 Deno tests passed; all three handlers type-check.
- No hosted Edge Function deployment and no production database or configuration changes.
