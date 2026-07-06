#!/bin/bash
# In-container deployment logic. Runs inside the deployer image (gcloud,
# terraform, python already installed); the repo is mounted at /workspace and
# gcloud credentials/config persist in a Docker volume at /root/.config/gcloud.
# Launched by the host wrappers deploy.sh (macOS/Linux) and deploy.ps1 (Windows).
set -euo pipefail

APP_NAME="tfm-iadata"
PY=python3

# git considers the mounted repo "dubious" (owned by the host user); allow it so
# the short SHA can tag images (otherwise we fall back to a timestamp).
git config --global --add safe.directory /workspace >/dev/null 2>&1 || true

# --- Sanity: we must be at the repo root (mounted) ---------------------------
[ -d datasets ] || { echo "Error: 'datasets/' not found. Run the host launcher from the repo root."; exit 1; }
[ -f data/ingestion/Dockerfile ] || { echo "Error: 'data/ingestion/Dockerfile' not found."; exit 1; }
[ -f api/cloudbuild.yaml ] || { echo "Error: 'api/cloudbuild.yaml' not found."; exit 1; }

# --- Authenticate inside the container (creds persist in the mounted volume) --
if [ -z "$(gcloud auth list --filter=status:ACTIVE --format='value(account)' 2>/dev/null)" ]; then
  echo ""
  echo ">>> No active gcloud account. Opening login (copy the URL into your"
  echo "    browser and paste the verification code back here)..."
  gcloud auth login --no-launch-browser
fi

ADC_PATH="${CLOUDSDK_CONFIG:-$HOME/.config/gcloud}/application_default_credentials.json"
if [ ! -f "$ADC_PATH" ]; then
  echo ""
  echo ">>> No Application Default Credentials (needed by Terraform). Opening ADC login..."
  gcloud auth application-default login --no-launch-browser
fi

# --- Project / region (persist in the mounted config volume) -----------------
PROJECT_ID=$(gcloud config get-value project 2>/dev/null || true)
if [ -z "$PROJECT_ID" ] || [ "$PROJECT_ID" = "(unset)" ]; then
  read -p "GCP project id: " PROJECT_ID
  gcloud config set project "$PROJECT_ID" >/dev/null
fi
REGION=$(gcloud config get-value compute/region 2>/dev/null || true)
if [ -z "$REGION" ] || [ "$REGION" = "(unset)" ]; then
  read -p "GCP region (e.g. europe-west1): " REGION
  gcloud config set compute/region "$REGION" >/dev/null
fi

# Set the ADC quota/billing project. APIs like identitytoolkit (Firebase Auth)
# reject requests from user ADC that has no quota project, and the Python SDK
# used in the training phase relies on it too.
gcloud auth application-default set-quota-project "$PROJECT_ID" >/dev/null 2>&1 || true

echo ""
echo "========================================"
echo "  TFM-IA-DATA — full stack on GCP"
echo "========================================"
echo ""
read -p "Which environment do you want to deploy? (dev, prod): " ENV
[ -z "${ENV:-}" ] && { echo "Error: you must specify an environment."; exit 1; }
[ -d "infra/terraform/envs/$ENV" ] || { echo "Error: infra/terraform/envs/$ENV does not exist."; exit 1; }

STATE_BUCKET="${PROJECT_ID}-tfstate"
RAW_BUCKET="${PROJECT_ID}-raw-data-bucket-${ENV}"
REPO="${APP_NAME}-etl-${ENV}"
IMAGE_TAG="$(git -C /workspace rev-parse --short HEAD 2>/dev/null || date +%Y%m%d%H%M%S)"
IMAGE_URI="${REGION}-docker.pkg.dev/${PROJECT_ID}/${REPO}/etl:${IMAGE_TAG}"
FRONTEND_IMAGE_URI="${REGION}-docker.pkg.dev/${PROJECT_ID}/${REPO}/frontend:${IMAGE_TAG}"
API_IMAGE_URI="${REGION}-docker.pkg.dev/${PROJECT_ID}/${REPO}/api:${IMAGE_TAG}"

# Optional Google sign-in OAuth client, passed through by the host launcher via
# env. The Firebase Web API key is provisioned by Terraform (no manual value).
GOOGLE_SIGNIN_CLIENT_ID="${GOOGLE_SIGNIN_CLIENT_ID:-}"
GOOGLE_SIGNIN_CLIENT_SECRET="${GOOGLE_SIGNIN_CLIENT_SECRET:-}"

# Email seeded as the first administrator of the app (dev bootstrap). Passed
# through from the host launcher; empty disables the bootstrap step.
ADMIN_BOOTSTRAP_EMAIL="${ADMIN_BOOTSTRAP_EMAIL:-}"

echo ""
echo "Environment  : $ENV"
echo "Project      : $PROJECT_ID"
echo "Region       : $REGION"
echo "State bucket : gs://$STATE_BUCKET"
echo "ETL image    : $IMAGE_URI"
echo "Front image  : $FRONTEND_IMAGE_URI"
echo "API image    : $API_IMAGE_URI"
echo ""
read -p "Continue with this deployment? (yes/no): " CONFIRM
[ "$CONFIRM" = "yes" ] || { echo "Cancelled."; exit 1; }

apply_layer() {
  local layer="$1"; shift
  local dir="infra/terraform/envs/$ENV/$layer"
  echo ""
  echo ">>> Applying layer $layer ..."
  terraform -chdir="$dir" init -reconfigure -input=false \
    -backend-config="bucket=$STATE_BUCKET" \
    -backend-config="prefix=tfstate/$ENV/$layer"
  terraform -chdir="$dir" validate
  terraform -chdir="$dir" apply -auto-approve "$@"
}

# PHASE 0 — Remote state bucket (idempotent)
echo ""
echo ">>> PHASE 0: Ensuring Terraform state bucket..."
if ! gsutil ls -b "gs://$STATE_BUCKET" >/dev/null 2>&1; then
  gsutil mb -p "$PROJECT_ID" -l "$REGION" "gs://$STATE_BUCKET"
  gsutil versioning set on "gs://$STATE_BUCKET"
  echo "Created gs://$STATE_BUCKET"
else
  echo "State bucket already exists."
fi

# PHASE 1 — Bootstrap the APIs Terraform itself needs to manage the rest
echo ""
echo ">>> PHASE 1: Bootstrapping Service Usage / Resource Manager APIs..."
gcloud services enable serviceusage.googleapis.com cloudresourcemanager.googleapis.com \
  --project="$PROJECT_ID"

# PHASE 2 — Base layer (APIs, buckets, Artifact Registry, service accounts)
echo ""
echo ">>> PHASE 2: Base infrastructure (00_base)..."
cat > "infra/terraform/envs/$ENV/00_base/terraform.tfvars" <<EOF
project_id  = "$PROJECT_ID"
region      = "$REGION"
environment = "$ENV"
EOF
apply_layer 00_base

# PHASE 3 — Build and push the container images
echo ""
echo ">>> PHASE 3: Building and pushing images (etl, frontend, api)..."
gcloud builds submit data/ingestion --tag "$IMAGE_URI" --project "$PROJECT_ID"
echo "Pushed $IMAGE_URI"
gcloud builds submit frontend --tag "$FRONTEND_IMAGE_URI" --project "$PROJECT_ID"
echo "Pushed $FRONTEND_IMAGE_URI"
gcloud builds submit . --config=api/cloudbuild.yaml \
  --substitutions="_IMAGE=${API_IMAGE_URI}" --project "$PROJECT_ID"
echo "Pushed $API_IMAGE_URI"

# PHASE 4 — Data layer (BigQuery datasets and tables)
echo ""
echo ">>> PHASE 4: BigQuery datasets and tables (01_data)..."
cat > "infra/terraform/envs/$ENV/01_data/terraform.tfvars" <<EOF
project_id  = "$PROJECT_ID"
region      = "$REGION"
environment = "$ENV"
app_name    = "$APP_NAME"
EOF
apply_layer 01_data

# PHASE 5 — Application layer (Cloud Run services/jobs, Eventarc, Firebase)
echo ""
echo ">>> PHASE 5: Application (02_app)..."
cat > "infra/terraform/envs/$ENV/02_app/terraform.tfvars" <<EOF
project_id                  = "$PROJECT_ID"
region                      = "$REGION"
environment                 = "$ENV"
app_name                    = "$APP_NAME"
image_uri                   = "$IMAGE_URI"
api_image_uri               = "$API_IMAGE_URI"
frontend_image_uri          = "$FRONTEND_IMAGE_URI"
google_signin_client_id     = "$GOOGLE_SIGNIN_CLIENT_ID"
google_signin_client_secret = "$GOOGLE_SIGNIN_CLIENT_SECRET"
admin_bootstrap_email       = "$ADMIN_BOOTSTRAP_EMAIL"
EOF
apply_layer 02_app

API_URL=$(terraform -chdir="infra/terraform/envs/$ENV/02_app" output -raw api_url 2>/dev/null || true)
FRONTEND_URL=$(terraform -chdir="infra/terraform/envs/$ENV/02_app" output -raw frontend_url 2>/dev/null || true)
[ -n "$API_URL" ] && echo "API deployed at: $API_URL"
[ -n "$FRONTEND_URL" ] && echo "Frontend deployed at: $FRONTEND_URL"

# PHASE 5b — Seed the first administrator (dev only, idempotent). The endpoint
# self-guards: it acts only while no administrator exists yet.
if [ "$ENV" = "dev" ] && [ -n "$API_URL" ] && [ -n "$ADMIN_BOOTSTRAP_EMAIL" ]; then
  echo ""
  echo ">>> PHASE 5b: Seeding the first administrator ($ADMIN_BOOTSTRAP_EMAIL)..."
  BOOT_CODE=$(curl -s -o /tmp/bootstrap.out -w "%{http_code}" \
    -X POST "$API_URL/admin/bootstrap" || echo "000")
  case "$BOOT_CODE" in
    200|201) echo "Administrator created; a password-setup email was sent to $ADMIN_BOOTSTRAP_EMAIL." ;;
    409)     echo "An administrator already exists; skipping." ;;
    *)       echo "Bootstrap returned HTTP $BOOT_CODE: $(cat /tmp/bootstrap.out 2>/dev/null)" ;;
  esac
fi

# PHASE 6 — Upload source CSVs to the raw bucket (idempotent)
echo ""
echo ">>> PHASE 6: Uploading source CSVs to gs://$RAW_BUCKET ..."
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

# PHASE 7 — Run the ETL jobs and WAIT (data must be in BigQuery before training)
echo ""
echo ">>> PHASE 7: Running ETL jobs (blocking until each finishes)..."
for THEME in credit paysim telco; do
  JOB="etl-${THEME}-${ENV}"
  echo "  executing $JOB ..."
  gcloud run jobs execute "$JOB" --region "$REGION" --project "$PROJECT_ID" --wait
done
echo "ETL jobs finished; model-ready tables are populated."

# PHASE 8 — Train the first champion (blocking) once data is in BigQuery
echo ""
echo ">>> PHASE 8: Launching the training pipeline and waiting for a champion..."
TRAINING_SA="training-${ENV}@${PROJECT_ID}.iam.gserviceaccount.com"
# The deploy identity must be allowed to submit a job that runs as the training
# SA (actAs). Detect whether we are a user or a service account.
DEPLOY_ACCOUNT="$(gcloud config get-value account 2>/dev/null || true)"
case "$DEPLOY_ACCOUNT" in
  *gserviceaccount.com) DEPLOY_MEMBER="serviceAccount:$DEPLOY_ACCOUNT" ;;
  *)                    DEPLOY_MEMBER="user:$DEPLOY_ACCOUNT" ;;
esac
if [ -n "$DEPLOY_ACCOUNT" ]; then
  gcloud iam service-accounts add-iam-policy-binding "$TRAINING_SA" \
    --project "$PROJECT_ID" --member="$DEPLOY_MEMBER" \
    --role="roles/iam.serviceAccountUser" >/dev/null
fi
"$PY" -m mlops.pipelines.training_pipeline \
  --project "$PROJECT_ID" --region "$REGION" --env "$ENV" \
  --dataset impago_credito --service-account "$TRAINING_SA" --wait
echo "Training pipeline finished; the first champion is registered."

echo ""
echo "========================================"
echo "Deployment finished for environment '$ENV'."
[ -n "$FRONTEND_URL" ] && echo "Open the panel at: $FRONTEND_URL"
echo "========================================"

# OPTIONAL DESTROY — dev only (leaves nothing behind)
if [ "$ENV" = "dev" ]; then
  echo ""
  read -p "Run terraform destroy for dev (removes ALL resources)? (destroy/no): " DESTROY
  if [ "$DESTROY" = "destroy" ]; then
    terraform -chdir="infra/terraform/envs/$ENV/02_app" destroy -auto-approve
    terraform -chdir="infra/terraform/envs/$ENV/01_data" destroy -auto-approve
    terraform -chdir="infra/terraform/envs/$ENV/00_base" destroy -auto-approve
    echo "All layers destroyed."
    read -p "Also delete the Terraform state bucket gs://$STATE_BUCKET? (yes/no): " DROP_STATE
    if [ "$DROP_STATE" = "yes" ]; then
      gsutil -m rm -r "gs://$STATE_BUCKET" || true
      echo "State bucket removed. Nothing persists."
    fi
  else
    echo "Destroy cancelled."
  fi
fi
