# Cloudflare migration readiness

**Status: not merge-ready.** The frontend preview is working, but the replacement Python API has not passed a deployed Cloudflare runtime test.

## What is validated

- The Next.js frontend builds with vinext and deploys to an isolated Cloudflare Workers preview.
- Public routes and the account/sign-in page return HTTP 200 in the frontend preview.
- Frontend TypeScript, market tests, compatibility scan, and npm audit pass.
- The existing FastAPI app imports and serves the health route and core read routes in the local PyWrangler runtime.
- Supabase Edge Function source tests, Deno type checks, and the local PostgreSQL migration integration test have passed.

## Blocking issue

The complete Python API imports exceed Cloudflare Workers Free's 10 ms per-request CPU limit. A deployed Free Worker returned `CpuLimitExceeded` while importing the application modules. A separate attempt to configure a 30-second CPU limit was rejected by Cloudflare because CPU overrides require the Workers Paid plan.

Cloudflare's Workers Paid plan has a $5/month account minimum and a 30-second default CPU limit. See [Cloudflare Workers pricing](https://developers.cloudflare.com/workers/platform/pricing/).

The Python API preview workflow is deliberately gated by the GitHub Actions repository variable:

`CLOUDFLARE_WORKERS_PAID_ENABLED=true`

Until that variable is enabled after the plan upgrade, the workflow fails the merge-readiness check instead of reporting a misleading green result with the API deployment skipped.

## Preview routing

When the variable is enabled:

- The Python API preview deploys to `https://deal-intelligence-python-api-preview.henrymorgandibie.workers.dev`.
- The frontend preview is configured to proxy API requests to that Python Worker.
- The end-to-end smoke test checks health, countries, deals, investors, and Nigeria country detail through the frontend proxy.

When the variable is not enabled, the frontend preview retains the existing `https://api.deal-intelligence.app` API origin. That endpoint is still associated with the paused Vercel API and is not a working replacement.

## Supabase status

Nine Edge Functions and their tests are committed on this branch. They have not been deployed to the hosted Supabase project, and the rate-limit migration has not been applied. The frontend Edge Function switches remain off. They are not a substitute for the full Python API.

## Production safety

This branch does not change `main`, production DNS, production routes, the live Supabase schema, or the live Vercel projects. The Python Worker config is preview-only. No merge or production cutover has been performed.

## Required before merge

1. Enable Cloudflare Workers Paid on the account.
2. Set the GitHub Actions variable `CLOUDFLARE_WORKERS_PAID_ENABLED=true`.
3. Run the **Cloudflare Python API preview** workflow.
4. Confirm the deployed Python API smoke tests pass.
5. Confirm the frontend preview's API-proxy smoke tests pass against that Worker.
6. Prepare and review a separate production Worker/domain deployment plan before any production cutover.

A green frontend-only preview is not sufficient evidence to merge this migration.
