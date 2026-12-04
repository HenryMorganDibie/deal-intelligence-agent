# Cloudflare migration readiness

**Status: not merge-ready for production cutover.** The Cloudflare frontend and portable Python API container have passed isolated CI validation, but the API has not yet been deployed to a working external host and the frontend has not completed authenticated end-to-end testing against that host.

## What is validated

- The Next.js frontend builds with vinext and deploys to an isolated Cloudflare Workers preview.
- Public routes and the account/sign-in page return HTTP 200 in the frontend preview.
- Frontend TypeScript, market tests, compatibility scan and committed dependency audit pass.
- The existing FastAPI app works in the local PyWrangler runtime for the health and representative read routes.
- Supabase Edge Function source tests, Deno type checks, PostgreSQL migration integration tests and local Supabase Edge Runtime smoke tests passed.
- A portable Python API Docker image is committed. Container validation run `47357965045` built the image and returned HTTP 200 for authenticated health, countries, deals, investors and Nigeria country-detail smoke tests against the existing Supabase project.

## Hosting blocker and resolution path

The complete Python API cannot run on Cloudflare Workers Free. A deployed Worker returned `CpuLimitExceeded` while importing the FastAPI route stack under the 10 ms per-request CPU allowance. A separate attempt to configure a 30-second CPU limit was rejected because CPU overrides require Workers Paid.

The Python API therefore stays on a conventional Python runtime. The checked-in Dockerfile is the portable deployment unit.

### Preferred managed option: Cloud Run

The manual-only workflow `.github/workflows/cloud-run-api-preview.yml` deploys an isolated preview with request-based billing, zero minimum instances, one maximum instance, 1 vCPU, 1 GiB RAM, concurrency 20 and a 300-second timeout. It stores API secrets in Secret Manager and validates the health, countries, deals, investors and Nigeria routes.

Cloud Run's published free tier in `us-central1` includes 2 million requests, 180,000 vCPU-seconds and 360,000 GiB-seconds per month. **It is not a hard $0 cap**: a billing account is required and usage beyond the free tier can be billed. Maximum instances and budget alerts reduce exposure but do not guarantee no charges.

To deploy the preview, the repository owner must configure:
- Repository variable `GCP_PROJECT_ID`
- Repository variable `CLOUD_RUN_RUNTIME_SERVICE_ACCOUNT` (an existing runtime service account in the project)
- Optional repository variable `GCP_REGION` (defaults to `us-central1`)
- Secrets `GCP_WORKLOAD_IDENTITY_PROVIDER` and `GCP_SERVICE_ACCOUNT` (the GitHub OIDC deploy identity)
- Repository variable `CLOUD_RUN_RUNTIME_SERVICE_ACCOUNT` (a separate, least-privilege runtime service account with Secret Manager access only)
- Existing GitHub secrets `DEAL_INTEL_API_SECRET` and `DEAL_INTEL_WEB_SECRET`; optional LLM provider secrets are forwarded when present
- The deploy service account needs Cloud Run Admin, Cloud Build/Artifact Registry access, Secret Manager Admin, and Service Account User on the runtime service account. The runtime service account receives Secret Manager Secret Accessor on the secrets used by the service. Workload Identity Federation must be restricted to this repository and branch.

Then run **Cloud Run Python API preview** manually on `cloudflare-migration-check` and tick its explicit billing/deployment confirmation input. The workflow does not run on pushes and does not bind a production domain. The deploy identity needs Cloud Run Admin, Cloud Build/Artifact Registry permissions, Secret Manager Admin, and Service Account User on the runtime identity. The runtime identity is separate from the deployer and receives only Secret Manager access to the secrets mounted into the service.

### Strict $0 alternative: Oracle Cloud Always Free

Oracle documents up to 2 OCPUs and 12 GB RAM on an Ampere A1 VM under Always Free, subject to regional capacity. It avoids Cloud Run's usage-overage billing model, but requires the account owner to provision and maintain the VM, security updates, Docker and a Cloudflare Tunnel. No Oracle VM has been provisioned.

Render Free is not recommended as the production API: its current free web service is 0.1 CPU/512 MB, spins down after 15 minutes idle and can take about a minute to wake.

See [Python API hosting options](python-api-hosting-options.md) for source links and details.

## Preview routing

The Cloudflare frontend build chooses its API origin in this order:

1. Repository variable `PYTHON_API_BASE_URL`, when set to a validated Cloud Run or Oracle API URL
2. Repository variable `CLOUD_RUN_API_URL` as a Cloud Run-specific fallback
3. The isolated Cloudflare Python Worker preview, only when `CLOUDFLARE_WORKERS_PAID_ENABLED=true`
4. Existing `https://api.deal-intelligence.app` as the fallback

The fallback is still associated with the paused Vercel API and is **not** a working replacement. Do not point production traffic at the preview URL.

## Supabase status

Nine Edge Functions and their tests are committed on this branch. They have not been deployed to the hosted Supabase project, and the rate-limit migration has not been applied. The frontend Edge Function switches remain off. They are not a substitute for the full Python API.

## Production safety

This branch does not change `main`, production DNS, production routes, the live Supabase schema, or the live Vercel projects. No Cloud Run service or Oracle VM has been created. No merge or production cutover has been performed.

## Required before merge

1. Choose Cloud Run (with explicit acceptance of the billing-account/free-tier model) or Oracle Always Free (with VM ownership/maintenance).
2. Deploy the Python API preview and verify its authenticated routes against Supabase.
3. Set `CLOUD_RUN_API_URL` if Cloud Run is selected, then rebuild/deploy the Cloudflare frontend preview.
4. Test sign-up/sign-in, dashboard data, deals, countries, investors, companies, research, and the key create/update workflows against the new API.
5. Verify all required CI checks on the final branch head and inspect GitHub's actual PR mergeability before opening a merge.

A green frontend build or a locally passing container is not enough to merge the production cutover. The API host must be live and the frontend must use it successfully first.
