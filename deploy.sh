#!/bin/bash
set -euo pipefail

APP_NAME="tfm-iadata"

# =============================================================================
# PREFLIGHT — verify every dependency before doing anything, fail fast & clear
# =============================================================================
# Accumulate ALL problems and report them together, so the user can fix the
# whole environment in one pass instead of re-running and hitting them one by
# one. Nothing is installed or logged-in automatically: we only verify and
# instruct.

PREFLIGHT_ERRORS=()

# fail <message>: queue a human-readable, actionable problem.
fail() {
  PREFLIGHT_ERRORS+=("$1")
}

# require_cmd <command> <install hint>: ensure a binary is on PATH.
require_cmd() {
  command -v "$1" >/dev/null 2>&1 || fail "Missing '$1' on PATH. $2"
}

echo ""
echo ">>> PREFLIGHT: checking dependencies..."

# --- 1) Required binaries -----------------------------------------------------
require_cmd bash      "It ships with Git Bash on Windows: https://git-scm.com/download/win"
require_cmd gcloud    "Install the Google Cloud SDK (provides gcloud, gsutil): https://cloud.google.com/sdk/docs/install"
require_cmd gsutil    "Install the Google Cloud SDK (provides gcloud, gsutil): https://cloud.google.com/sdk/docs/install"
require_cmd terraform "Install Terraform: https://developer.hashicorp.com/terraform/install"

# --- 2) A real Python interpreter (NOT the Microsoft Store shim) --------------
# On Windows the App Execution Alias under WindowsApps is not a real Python and
# breaks the Cloud SDK (e.g. gsutil). The ETL itself builds and runs in Cloud
# Build / Cloud Run, so Python is only needed here so gsutil works.
PY=""
PY_SHIM_ONLY=0
for cand in python3 python; do
  if command -v "$cand" >/dev/null 2>&1; then
    cand_path=$(command -v "$cand")
    case "$cand_path" in
      *WindowsApps*) PY_SHIM_ONLY=1; continue ;;
    esac
    PY="$cand"
    break
  fi
done

if [ -z "$PY" ]; then
  if [ "$PY_SHIM_ONLY" -eq 1 ]; then
    fail "Only the Microsoft Store Python shim (under WindowsApps) was found; it is not a real interpreter. Install a real Python from https://www.python.org/downloads/ and make sure it is on PATH ahead of WindowsApps."
  else
    fail "No Python interpreter found. Install Python 3 from https://www.python.org/downloads/ (or your package manager) so 'python'/'python3' is on PATH (gsutil needs it)."
  fi
else
  # Point the Cloud SDK at the real interpreter so gcloud/gsutil use it.
  export CLOUDSDK_PYTHON="$(command -v "$PY")"
fi

# --- 3) gcloud authentication (active account for gcloud/gsutil) --------------
if command -v gcloud >/dev/null 2>&1; then
  if [ -z "$(gcloud auth list --filter=status:ACTIVE --format='value(account)' 2>/dev/null)" ]; then
    fail "No active gcloud account. Run: gcloud auth login"
  fi
fi

# --- 4) Application Default Credentials (used by Terraform's GCS backend) -----
# gcloud/gsutil use the user OAuth login; Terraform's google provider + GCS
# backend use ADC, which are configured separately.
adc_found=0
[ -n "${GOOGLE_APPLICATION_CREDENTIALS:-}" ] && adc_found=1
for adc in \
  "${CLOUDSDK_CONFIG:+$CLOUDSDK_CONFIG/application_default_credentials.json}" \
  "$HOME/.config/gcloud/application_default_credentials.json" \
  "${APPDATA:+$APPDATA/gcloud/application_default_credentials.json}"; do
  [ -n "$adc" ] && [ -f "$adc" ] && adc_found=1
done
if [ "$adc_found" -eq 0 ]; then
  fail "No Application Default Credentials (ADC) found for Terraform. Run: gcloud auth application-default login  (optionally: gcloud auth application-default set-quota-project <PROJECT_ID>)"
fi

# --- 5) datasets/ and ETL build context exist --------------------------------
[ -d datasets ] || fail "Missing 'datasets/' directory. Run deploy.sh from the repository root where 'datasets/' lives."
[ -f data/ingestion/Dockerfile ] || fail "Missing 'data/ingestion/Dockerfile'. Run deploy.sh from the repository root."

# --- Report ------------------------------------------------------------------
if [ "${#PREFLIGHT_ERRORS[@]}" -gt 0 ]; then
  echo ""
  echo "Preflight failed. Fix the following before deploying:"
  echo ""
  i=1
  for e in "${PREFLIGHT_ERRORS[@]}"; do
    echo "  $i) $e"
    i=$((i + 1))
  done
  echo ""
  exit 1
fi
echo "Preflight OK."

echo ""
echo "========================================"
echo "  TFM-IA-DATA — ETL on Cloud Run"
echo "  Cloud deployment"
echo "========================================"
echo ""
read -p "Which environment do you want to deploy? (dev, prod): " ENV
[ -z "${ENV:-}" ] && { echo "Error: you must specify an environment."; exit 1; }
[ -d "infra/terraform/envs/$ENV" ] || { echo "Error: infra/terraform/envs/$ENV does not exist."; exit 1; }

# --- Configuration from the active gcloud profile ---
PROJECT_ID=$(gcloud config get-value project 2>/dev/null)
REGION=$(gcloud config get-value compute/region 2>/dev/null)
if [ -z "$PROJECT_ID" ] || [ "$PROJECT_ID" = "(unset)" ]; then
  echo "Error: no gcloud project set. Run: gcloud config set project <id>"; exit 1
fi
if [ -z "$REGION" ] || [ "$REGION" = "(unset)" ]; then
  echo "Error: no gcloud region set. Run: gcloud config set compute/region <region>"; exit 1
fi

STATE_BUCKET="${PROJECT_ID}-tfstate"
RAW_BUCKET="${PROJECT_ID}-raw-data-bucket-${ENV}"
REPO="${APP_NAME}-etl-${ENV}"
IMAGE_TAG="$(git rev-parse --short HEAD 2>/dev/null || date +%Y%m%d%H%M%S)"
IMAGE_URI="${REGION}-docker.pkg.dev/${PROJECT_ID}/${REPO}/etl:${IMAGE_TAG}"
BACKEND_IMAGE_URI="${REGION}-docker.pkg.dev/${PROJECT_ID}/${REPO}/backend:${IMAGE_TAG}"
BFF_IMAGE_URI="${REGION}-docker.pkg.dev/${PROJECT_ID}/${REPO}/bff:${IMAGE_TAG}"
# Heredados (en retirada): api-dev / frontend-dev. Se eliminan al retirar ese stack.
FRONTEND_IMAGE_URI="${REGION}-docker.pkg.dev/${PROJECT_ID}/${REPO}/frontend:${IMAGE_TAG}"
API_IMAGE_URI="${REGION}-docker.pkg.dev/${PROJECT_ID}/${REPO}/api:${IMAGE_TAG}"

echo ""
echo "Environment  : $ENV"
echo "Project      : $PROJECT_ID"
echo "Region       : $REGION"
echo "State bucket : gs://$STATE_BUCKET"
echo "Raw bucket   : gs://$RAW_BUCKET"
echo "ETL image    : $IMAGE_URI"
echo "Backend img  : $BACKEND_IMAGE_URI"
echo "BFF image    : $BFF_IMAGE_URI"
echo "Front image  : $FRONTEND_IMAGE_URI  (heredado)"
echo "API image    : $API_IMAGE_URI  (heredado)"
echo ""
read -p "Continue with this deployment? (yes/no): " CONFIRM
[ "$CONFIRM" = "yes" ] || { echo "Cancelled."; exit 1; }

# Helper: terraform apply for a layer with GCS backend
apply_layer() {
  local layer="$1"
  local dir="infra/terraform/envs/$ENV/$layer"
  echo ""
  echo ">>> Applying layer $layer ..."
  terraform -chdir="$dir" init -reconfigure -input=false \
    -backend-config="bucket=$STATE_BUCKET" \
    -backend-config="prefix=tfstate/$ENV/$layer"
  terraform -chdir="$dir" validate
  terraform -chdir="$dir" apply -auto-approve
}

# =============================================================================
# PHASE 0 — Remote state bucket (idempotent)
# =============================================================================
echo ""
echo ">>> PHASE 0: Ensuring Terraform state bucket..."
if ! gsutil ls -b "gs://$STATE_BUCKET" >/dev/null 2>&1; then
  gsutil mb -p "$PROJECT_ID" -l "$REGION" "gs://$STATE_BUCKET"
  gsutil versioning set on "gs://$STATE_BUCKET"
  echo "Created gs://$STATE_BUCKET"
else
  echo "State bucket already exists."
fi

# =============================================================================
# PHASE 1 — Enable APIs (idempotent)
# =============================================================================
echo ""
echo ">>> PHASE 1: Enabling GCP APIs..."
gcloud services enable \
  bigquery.googleapis.com \
  storage.googleapis.com \
  artifactregistry.googleapis.com \
  cloudbuild.googleapis.com \
  run.googleapis.com \
  eventarc.googleapis.com \
  pubsub.googleapis.com \
  iamcredentials.googleapis.com \
  cloudresourcemanager.googleapis.com \
  --project="$PROJECT_ID"
echo "APIs enabled."

# =============================================================================
# PHASE 2 — Base layer (buckets, Artifact Registry repo, runtime SA)
# =============================================================================
echo ""
echo ">>> PHASE 2: Base infrastructure..."
cat > "infra/terraform/envs/$ENV/00_base/terraform.tfvars" <<EOF
project_id  = "$PROJECT_ID"
region      = "$REGION"
environment = "$ENV"
EOF
apply_layer 00_base

# =============================================================================
# PHASE 3 — Build and push the ETL image to Artifact Registry
# =============================================================================
echo ""
echo ">>> PHASE 3: Building and pushing the container images..."
echo "  (Cloud Build pushes to Artifact Registry; if it fails on permissions,"
echo "   grant the Cloud Build service account roles/artifactregistry.writer.)"
gcloud builds submit data/ingestion \
  --tag "$IMAGE_URI" \
  --project "$PROJECT_ID"
echo "Pushed $IMAGE_URI"
# Backend (tfm-backend): contexto = raíz, Dockerfile en backend/. Build+push;
# el despliegue a Cloud Run lo hace Terraform.
gcloud builds submit . \
  --config=backend/cloudbuild.yaml \
  --substitutions=_IMAGE="$BACKEND_IMAGE_URI" \
  --project "$PROJECT_ID"
echo "Pushed $BACKEND_IMAGE_URI"
# Frontend + BFF (tfm-frontend): el SPA se compila dentro de bff/Dockerfile.
gcloud builds submit . \
  --config=bff/cloudbuild.yaml \
  --substitutions=_IMAGE="$BFF_IMAGE_URI" \
  --project "$PROJECT_ID"
echo "Pushed $BFF_IMAGE_URI"
# Heredados (en retirada): api-dev + frontend-dev.
gcloud builds submit frontend \
  --tag "$FRONTEND_IMAGE_URI" \
  --project "$PROJECT_ID"
echo "Pushed $FRONTEND_IMAGE_URI"
gcloud builds submit api \
  --tag "$API_IMAGE_URI" \
  --project "$PROJECT_ID"
echo "Pushed $API_IMAGE_URI"

# =============================================================================
# PHASE 4 — Upload source CSVs from datasets/ to the raw bucket (idempotent)
# =============================================================================
# Maps each local dataset file to the GCS prefix its extractor reads from.
# Football is intentionally excluded (no model trained on it). Missing files are
# skipped (the large credit/paysim CSVs are gitignored): the matching ETL job
# then exits cleanly when the source is absent.
echo ""
echo ">>> PHASE 4: Uploading source CSVs to gs://$RAW_BUCKET ..."
UPLOADS=(
  "credit:datasets/credito_impago/df_completo_cr.csv:credit_data"
  "telco:datasets/telco_churn/WA_Fn-UseC_-Telco-Customer-Churn.csv:telco_data"
  "paysim:datasets/paysim_fraud/PS_20174392719_1491204439457_log.csv:paysim_data"
)
for entry in "${UPLOADS[@]}"; do
  IFS=":" read -r THEME LOCAL PREFIX <<< "$entry"
  if [ -f "$LOCAL" ]; then
    echo "  uploading $THEME: $LOCAL -> gs://$RAW_BUCKET/$PREFIX/"
    gsutil -m cp "$LOCAL" "gs://$RAW_BUCKET/$PREFIX/"
  else
    echo "  skip $THEME: $LOCAL not present locally"
  fi
done
echo "Source upload complete."

# =============================================================================
# PHASE 5 — Data layer (datasets, tables, Cloud Run Jobs)
# =============================================================================
echo ""
echo ">>> PHASE 5: BigQuery datasets/tables and Cloud Run Jobs..."
cat > "infra/terraform/envs/$ENV/01_data/terraform.tfvars" <<EOF
project_id        = "$PROJECT_ID"
region            = "$REGION"
environment       = "$ENV"
app_name          = "$APP_NAME"
image_uri          = "$IMAGE_URI"
backend_image_uri  = "$BACKEND_IMAGE_URI"
bff_image_uri      = "$BFF_IMAGE_URI"
frontend_image_uri = "$FRONTEND_IMAGE_URI"
api_image_uri      = "$API_IMAGE_URI"
EOF
# NOTA (solo la 1ª vez en un entorno ya desplegado a mano): tfm-backend y
# tfm-frontend ya existen; adóptalos en el estado con `terraform import` antes
# del primer apply para que Terraform no intente recrearlos.
apply_layer 01_data

# Surface the frontend and API URLs.
FRONTEND_URL=$(terraform -chdir="infra/terraform/envs/$ENV/01_data" output -raw tfm_frontend_url 2>/dev/null || true)
[ -n "$FRONTEND_URL" ] && echo "Frontend (BFF) deployed at: $FRONTEND_URL"
LEGACY_FE_URL=$(terraform -chdir="infra/terraform/envs/$ENV/01_data" output -raw frontend_url 2>/dev/null || true)
[ -n "$LEGACY_FE_URL" ] && echo "Frontend heredado at: $LEGACY_FE_URL"

# =============================================================================
# PHASE 6 — Execute the ETL jobs (optional)
# =============================================================================
echo ""
read -p "Run the ETL Cloud Run jobs now? (yes/no): " RUN_JOBS
if [ "$RUN_JOBS" = "yes" ]; then
  for THEME in credit paysim telco; do
    JOB="etl-${THEME}-${ENV}"
    echo "  executing $JOB ..."
    gcloud run jobs execute "$JOB" --region "$REGION" --project "$PROJECT_ID"
  done
  echo "Jobs started. Check progress in the Cloud Run console or with:"
  echo "  gcloud run jobs executions list --region $REGION --project $PROJECT_ID"
else
  echo "Skipped job execution. Run a job later with:"
  echo "  gcloud run jobs execute etl-<theme>-$ENV --region $REGION --project $PROJECT_ID"
fi

# =============================================================================
# OPTIONAL DESTROY — dev only
# =============================================================================
if [ "$ENV" = "dev" ]; then
  echo ""
  read -p "Run terraform destroy for dev? (destroy/no): " DESTROY
  if [ "$DESTROY" = "destroy" ]; then
    terraform -chdir="infra/terraform/envs/$ENV/01_data" destroy -auto-approve
    terraform -chdir="infra/terraform/envs/$ENV/00_base" destroy -auto-approve
    echo "Destroy complete."
  else
    echo "Destroy cancelled."
  fi
fi

echo ""
echo "Deployment finished for environment '$ENV'."
