#!/usr/bin/env bash
# Prepare GitHub OIDC identities for the manual Cloud Run preview.
# This creates IAM identities and enables APIs only; it does not deploy a service.
set -euo pipefail

PROJECT_ID="${1:-$(gcloud config get-value project 2>/dev/null)}"
REGION="${2:-us-central1}"
REPO="${3:-HenryMorganDibie/deal-intelligence-agent}"
POOL_ID="github-deal-intelligence"
PROVIDER_ID="github"
DEPLOY_SA_ID="deal-intel-cloudrun-deploy"
RUNTIME_SA_ID="deal-intel-cloudrun-runtime"

if [[ -z "$PROJECT_ID" ]]; then
  echo "Usage: $0 <gcp-project-id> [region] [github-repo]" >&2
  exit 2
fi

BILLING_ENABLED="$(gcloud billing projects describe "$PROJECT_ID" --format='value(billingEnabled)' 2>/dev/null || true)"
if [[ "${BILLING_ENABLED,,}" != "true" ]]; then
  echo "Project $PROJECT_ID does not have an active billing account. No APIs or IAM resources were changed." >&2
  exit 1
fi

PROJECT_NUMBER="$(gcloud projects describe "$PROJECT_ID" --format='value(projectNumber)')"
DEPLOY_EMAIL="$DEPLOY_SA_ID@$PROJECT_ID.iam.gserviceaccount.com"
RUNTIME_EMAIL="$RUNTIME_SA_ID@$PROJECT_ID.iam.gserviceaccount.com"

gcloud services enable \
  run.googleapis.com \
  cloudbuild.googleapis.com \
  artifactregistry.googleapis.com \
  secretmanager.googleapis.com \
  iam.googleapis.com \
  iamcredentials.googleapis.com \
  sts.googleapis.com \
  serviceusage.googleapis.com \
  --project "$PROJECT_ID"

create_service_account() {
  local account_id="$1"
  local display_name="$2"
  if ! gcloud iam service-accounts describe "$account_id@$PROJECT_ID.iam.gserviceaccount.com" --project "$PROJECT_ID" >/dev/null 2>&1; then
    gcloud iam service-accounts create "$account_id" --display-name "$display_name" --project "$PROJECT_ID"
  fi
}

create_service_account "$DEPLOY_SA_ID" "Deal Intelligence Cloud Run deployer"
create_service_account "$RUNTIME_SA_ID" "Deal Intelligence Cloud Run runtime"

for role in \
  roles/run.admin \
  roles/cloudbuild.builds.editor \
  roles/artifactregistry.writer \
  roles/secretmanager.admin \
  roles/serviceusage.serviceUsageAdmin; do
  gcloud projects add-iam-policy-binding "$PROJECT_ID" \
    --member="serviceAccount:$DEPLOY_EMAIL" --role="$role" --quiet >/dev/null
done

# The deploy identity may act as the runtime identity, but the running service
# itself receives no project-wide deployment or Secret Manager admin privileges.
gcloud iam service-accounts add-iam-policy-binding "$RUNTIME_EMAIL" \
  --project "$PROJECT_ID" \
  --member="serviceAccount:$DEPLOY_EMAIL" \
  --role="roles/iam.serviceAccountUser" --quiet >/dev/null

if ! gcloud iam workload-identity-pools describe "$POOL_ID" --location=global --project "$PROJECT_ID" >/dev/null 2>&1; then
  gcloud iam workload-identity-pools create "$POOL_ID" \
    --location=global --display-name="GitHub Actions - Deal Intelligence" --project "$PROJECT_ID"
fi

if ! gcloud iam workload-identity-pools providers describe "$PROVIDER_ID" \
  --location=global --workload-identity-pool="$POOL_ID" --project "$PROJECT_ID" >/dev/null 2>&1; then
  gcloud iam workload-identity-pools providers create-oidc "$PROVIDER_ID" \
    --location=global --workload-identity-pool="$POOL_ID" \
    --display-name="Deal Intelligence migration branch" \
    --issuer-uri="https://token.actions.githubusercontent.com" \
    --attribute-mapping="google.subject=assertion.sub,attribute.repository=assertion.repository,attribute.ref=assertion.ref" \
    --attribute-condition="assertion.repository=='$REPO' && assertion.ref=='refs/heads/cloudflare-migration-check'" \
    --project "$PROJECT_ID"
else
  gcloud iam workload-identity-pools providers update-oidc "$PROVIDER_ID" \
    --location=global --workload-identity-pool="$POOL_ID" \
    --display-name="Deal Intelligence migration branch" \
    --issuer-uri="https://token.actions.githubusercontent.com" \
    --attribute-mapping="google.subject=assertion.sub,attribute.repository=assertion.repository,attribute.ref=assertion.ref" \
    --attribute-condition="assertion.repository=='$REPO' && assertion.ref=='refs/heads/cloudflare-migration-check'" \
    --project "$PROJECT_ID"
fi

PRINCIPAL="principalSet://iam.googleapis.com/projects/$PROJECT_NUMBER/locations/global/workloadIdentityPools/$POOL_ID/attribute.repository/$REPO"
gcloud iam service-accounts add-iam-policy-binding "$DEPLOY_EMAIL" \
  --project "$PROJECT_ID" --member="$PRINCIPAL" \
  --role="roles/iam.workloadIdentityUser" --quiet >/dev/null

PROVIDER_RESOURCE="projects/$PROJECT_NUMBER/locations/global/workloadIdentityPools/$POOL_ID/providers/$PROVIDER_ID"

echo
echo "Cloud Run preview IAM is prepared. No service has been deployed."
echo "Set these GitHub repository values for $REPO:"
echo "  Variable GCP_PROJECT_ID=$PROJECT_ID"
echo "  Variable GCP_REGION=$REGION"
echo "  Variable CLOUD_RUN_RUNTIME_SERVICE_ACCOUNT=$RUNTIME_EMAIL"
echo "  Secret GCP_SERVICE_ACCOUNT=$DEPLOY_EMAIL"
echo "  Secret GCP_WORKLOAD_IDENTITY_PROVIDER=$PROVIDER_RESOURCE"

if command -v gh >/dev/null 2>&1 && gh auth status >/dev/null 2>&1; then
  gh variable set GCP_PROJECT_ID --repo "$REPO" --body "$PROJECT_ID"
  gh variable set GCP_REGION --repo "$REPO" --body "$REGION"
  gh variable set CLOUD_RUN_RUNTIME_SERVICE_ACCOUNT --repo "$REPO" --body "$RUNTIME_EMAIL"
  gh secret set GCP_SERVICE_ACCOUNT --repo "$REPO" --body "$DEPLOY_EMAIL"
  gh secret set GCP_WORKLOAD_IDENTITY_PROVIDER --repo "$REPO" --body "$PROVIDER_RESOURCE"
  echo "GitHub Actions variables and secrets were configured through gh."
else
  echo "GitHub CLI is not authenticated here; add the values above in repository Settings > Secrets and variables > Actions."
fi
