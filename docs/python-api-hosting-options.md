# Python API hosting decision

## Why the API cannot stay on Cloudflare Workers Free

The Python API bundle now fits under Cloudflare's upload-size limit, but live preview tests showed `CpuLimitExceeded` while importing the existing FastAPI route stack. Workers Free has a 10 ms CPU allowance per request. The frontend and lightweight Supabase Edge Functions can remain on Cloudflare; the full Python API needs a conventional Python runtime or a paid Worker plan.

## Hosting options

| Option | Cost model | Relevant constraints | Assessment |
|---|---|---|---|
| Cloud Run | $0 while within the monthly free tier; billing account required | Request-based free tier in `us-central1`: 2 million requests, 180,000 vCPU-seconds and 360,000 GiB-seconds. Usage beyond the free tier is billed. | Best managed option if a GCP billing account is available and usage is monitored |
| Oracle Cloud Always Free VM | Always Free resource allowance | Up to 2 OCPUs and 12 GB RAM on Ampere A1; VM capacity can be unavailable in a region. Requires VM, OS, firewall and tunnel maintenance. | Best option if the requirement is a strict $0 monthly hosting bill and the account can provision capacity |
| Render Free | $0 | 0.1 CPU, 512 MB RAM, 750 instance hours/month; spins down after 15 idle minutes and takes about a minute to wake. Render says Free services are for testing/hobby use, not production. | Useful for a disposable preview, not recommended as the production API |

Sources: [Cloud Run pricing](https://cloud.google.com/run/pricing), [Oracle Always Free resources](https://docs.oracle.com/en-us/iaas/Content/FreeTier/freetier_topic-Always_Free_Resources.htm), [Render Free services](https://render.com/docs/free), [Render compute plans](https://render.com/docs/compute-plans).

## Recommended deployment profile

Use the checked-in Dockerfile as the portable API image. If GCP billing is available, deploy a Cloud Run preview with:

- Request-based billing, minimum instances `0`, maximum instances `1`
- `1` vCPU, `1 GiB` memory, concurrency `20`, request timeout `300` seconds
- Region `us-central1` to use the published free-tier rates
- Supabase as the persistent data store; `/tmp` is only for ephemeral cache/temp files
- API and web-proxy secrets stored in Secret Manager, not committed or baked into the image
- Cloud Billing budget alerts and usage monitoring

This is **not a guaranteed hard $0 cap**. Cloud Run bills usage beyond the free tier; budget alerts notify but do not automatically stop spend. The `max-instances=1` and `min-instances=0` settings reduce exposure but do not eliminate it.

If a billing account is not acceptable, use an Oracle Always Free VM and a Cloudflare Tunnel instead. That avoids the Cloud Run overage model but requires the account owner to provision and maintain the VM. No VM or GCP project has been created from this branch.

## Branch-only status

- `Dockerfile` builds the existing FastAPI app with Uvicorn and includes the Python source, reference datasets and docs it needs.
- `python-api-container-check.yml` validates the Oracle Compose/Tunnel config, builds x86_64 and ARM64 images, then runs the x86_64 image with a 1-vCPU/1-GiB limit and smoke-tests health plus 12 read routes against Supabase. Latest successful run: `47359452368`.
- `cloud-run-api-preview.yml` is intended to be manual-only and preview-only. It must not be run until the project, billing decision, workload identity and Secret Manager permissions are configured.
- The frontend's API base must be set to the deployed preview URL before authenticated end-to-end testing.
- No production DNS, Cloud Run service, Oracle VM, Supabase deployment, API secret or `main` branch change is made by these files.

## Cloud Run preview setup checklist

The manual workflow is intentionally not runnable until the account owner creates and configures the GCP resources. The free-tier allowance is shared across projects on the billing account, so usage by other services reduces what remains for this API.

1. Create a GCP project and link a billing account. Enable Cloud Run, Cloud Build, Artifact Registry, Secret Manager, IAM Credentials, Security Token Service and Service Usage APIs.
2. Create a deployment service account and a separate runtime service account. Set the runtime account email in the GitHub repository variable `CLOUD_RUN_RUNTIME_SERVICE_ACCOUNT`.
3. Grant the deployment account the required Cloud Run, Cloud Build, Artifact Registry and Secret Manager administration permissions, plus `roles/iam.serviceAccountUser` on the runtime account.
4. Create a Workload Identity Pool and OIDC provider for GitHub Actions. Restrict its attribute condition to repository `HenryMorganDibie/deal-intelligence-agent` and ref `refs/heads/cloudflare-migration-check`. Grant that principal `roles/iam.workloadIdentityUser` on the deployment service account.
5. Set GitHub repository variable `GCP_PROJECT_ID`, optional `GCP_REGION`, and `CLOUD_RUN_RUNTIME_SERVICE_ACCOUNT`. Set GitHub secrets `GCP_WORKLOAD_IDENTITY_PROVIDER` and `GCP_SERVICE_ACCOUNT`. Existing `DEAL_INTEL_API_SECRET` and `DEAL_INTEL_WEB_SECRET` secrets are required; LLM provider secrets are optional but required for their corresponding AI features.
6. Run **Cloud Run Python API preview** manually and explicitly confirm the billing/deployment input. The workflow creates/updates Secret Manager versions, deploys only `deal-intelligence-api-preview`, and smoke-tests it.
7. Copy the resulting `run.app` URL from the workflow summary into GitHub repository variable `PYTHON_API_BASE_URL`. This makes the Cloudflare frontend preview use the new API origin.

The deployment service account needs permission to create/update Secret Manager secrets and set their IAM policies. The workflow grants the runtime account `roles/secretmanager.secretAccessor` on each secret it uses. Keep the service account scoped to this project and preview workload.

## Oracle Always Free deployment path

For a strict no-monthly-hosting-bill route, the repository also includes `docker-compose.oracle.yml` and `deploy/oracle-api.env.example`.

1. Provision an Oracle Always Free Ampere A1 VM (up to 2 OCPUs/12 GB RAM) with an Ubuntu ARM64 image in the account's home region. If Oracle reports no host capacity, try another availability domain or wait; do not upgrade to a paid account just to get capacity.
2. Install Docker Engine and the Docker Compose plugin. Keep inbound firewall access limited to SSH; the API port is not published to the VM's public interface.
3. In Cloudflare Zero Trust, create a separate preview Tunnel and add a public hostname such as `api-preview.deal-intelligence.app` routing to `http://api:8080`. Copy the Tunnel token.
4. Clone this branch on the VM. Copy `deploy/oracle-api.env.example` to a protected env file outside the repository (for example `/opt/deal-intelligence-api/.env`), fill in the existing API/web secrets and Tunnel token, and set file permissions to `600`.
5. Start the stack with `docker compose --env-file /opt/deal-intelligence-api/.env -f docker-compose.oracle.yml up -d --build`. The API is only exposed to the internal Compose network; Cloudflare Tunnel is the only public ingress.
6. Verify `https://api-preview.deal-intelligence.app/api/health` and the countries/deals/investors routes. Then set the GitHub repository variable `PYTHON_API_BASE_URL` to `https://api-preview.deal-intelligence.app` to route the Cloudflare frontend preview through it.

Do not change the production `api.deal-intelligence.app` hostname or DNS record until the preview has passed the end-to-end tests and the production cutover is explicitly approved. Oracle Always Free is still subject to account eligibility, home-region capacity and Oracle's published Always Free limits; it requires ongoing VM maintenance.
