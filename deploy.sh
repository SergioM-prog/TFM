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
require_cmd gcloud    "Install the Google Cloud SDK (provides gcloud, gsutil, bq): https://cloud.google.com/sdk/docs/install"
require_cmd gsutil    "Install the Google Cloud SDK (provides gcloud, gsutil, bq): https://cloud.google.com/sdk/docs/install"
require_cmd bq        "Install the Google Cloud SDK (provides gcloud, gsutil, bq): https://cloud.google.com/sdk/docs/install"
require_cmd terraform "Install Terraform: https://developer.hashicorp.com/terraform/install"

# --- 2) A real Python interpreter (NOT the Microsoft Store shim) --------------
# On Windows the App Execution Alias under WindowsApps is not a real Python and
# breaks the Cloud SDK (e.g. "python3.13: command not found" from gsutil).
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
    fail "No Python interpreter found. Install Python 3 from https://www.python.org/downloads/ (or your package manager) so 'python'/'python3' is on PATH."
  fi
else
  # Point the Cloud SDK at the real interpreter so gcloud/gsutil/bq use it.
  export CLOUDSDK_PYTHON="$(command -v "$PY")"
fi

# --- 3) pandas (used by the data-prep script in PHASE 4) ----------------------
if [ -n "$PY" ]; then
  if ! "$PY" -c "import pandas" >/dev/null 2>&1; then
    fail "Python package 'pandas' is not available for '$PY'. Install it with: $PY -m pip install pandas"
  fi
fi

# --- 4) gcloud authentication (active account for gcloud/gsutil/bq) -----------
if command -v gcloud >/dev/null 2>&1; then
  if [ -z "$(gcloud auth list --filter=status:ACTIVE --format='value(account)' 2>/dev/null)" ]; then
    fail "No active gcloud account. Run: gcloud auth login"
  fi
fi

# --- 5) Application Default Credentials (used by Terraform's GCS backend) -----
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

# --- 6) datasets/ directory at repo root (used by PHASE 4) --------------------
[ -d datasets ] || fail "Missing 'datasets/' directory. Run deploy.sh from the repository root where 'datasets/' lives."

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
echo "  TFM-IA-DATA — BigQuery raw layer"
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
DATA_BUCKET="${PROJECT_ID}-${APP_NAME}-data-${ENV}"

echo ""
echo "Environment  : $ENV"
echo "Project      : $PROJECT_ID"
echo "Region       : $REGION"
echo "State bucket : gs://$STATE_BUCKET"
echo "Data bucket  : gs://$DATA_BUCKET"
echo ""
read -p "Continue with this deployment? (yes/no): " CONFIRM
[ "$CONFIRM" = "yes" ] || { echo "Cancelled."; exit 1; }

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
gcloud services enable bigquery.googleapis.com storage.googleapis.com --project="$PROJECT_ID"
echo "APIs enabled."

# =============================================================================
# PHASE 2 — Generate terraform.tfvars per layer
# =============================================================================
echo ""
echo ">>> PHASE 2: Generating terraform.tfvars..."
for LAYER in 00_base 01_data; do
  cat > "infra/terraform/envs/$ENV/$LAYER/terraform.tfvars" <<EOF
project_id  = "$PROJECT_ID"
region      = "$REGION"
environment = "$ENV"
app_name    = "$APP_NAME"
EOF
  echo "  wrote infra/envs/$ENV/$LAYER/terraform.tfvars"
done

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
# PHASE 3 — Base layer (ingestion bucket)
# =============================================================================
echo ""
echo ">>> PHASE 3: Base infrastructure..."
apply_layer 00_base

# =============================================================================
# PHASE 4 — Prepare + upload load-ready CSVs to GCS (idempotent)
# =============================================================================
echo ""
echo ">>> PHASE 4: Preparing and uploading data..."
# PY was resolved during preflight to a real Python interpreter.
"$PY" data/ingestion/prepare_bq_data.py --datasets-dir datasets --out-dir build/bq
gsutil -m rsync -r build/bq "gs://$DATA_BUCKET/load"
echo "Uploaded staged CSVs to gs://$DATA_BUCKET/load"

# =============================================================================
# PHASE 5 — Data layer (datasets + tables)
# =============================================================================
echo ""
echo ">>> PHASE 5: BigQuery datasets and tables..."
apply_layer 01_data

# =============================================================================
# PHASE 6 — Load data into BigQuery (idempotent: --replace)
# =============================================================================
echo ""
echo ">>> PHASE 6: Loading data into BigQuery..."

# table_id : dataset : staged_csv_basename
LOADS=(
  "raw_matches:raw_football_data:raw_matches.csv"
  "raw_standings:raw_football_data:raw_standings.csv"
  "raw_loans:raw_credit_data:raw_loans.csv"
  "diccionario_impago_credito:raw_credit_data:diccionario_impago_credito.csv"
  "raw_telco_customers:raw_telco_data:raw_telco_customers.csv"
  "raw_paysim_transactions:raw_paysim_data:raw_paysim_transactions.csv"
)

for entry in "${LOADS[@]}"; do
  IFS=":" read -r TABLE DATASET CSV <<< "$entry"
  if gsutil -q stat "gs://$DATA_BUCKET/load/$CSV"; then
    echo "  loading ${DATASET}.${TABLE} from $CSV ..."
    bq load --replace --source_format=CSV --skip_leading_rows=1 \
      --project_id="$PROJECT_ID" \
      "${DATASET}.${TABLE}" "gs://$DATA_BUCKET/load/$CSV"
  else
    echo "  skip ${DATASET}.${TABLE}: gs://$DATA_BUCKET/load/$CSV not present"
  fi
done
echo "Data load complete."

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
