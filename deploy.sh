#!/bin/bash
set -euo pipefail

APP_NAME="tfm-iadata"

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
PY=python3; command -v python3 >/dev/null 2>&1 || PY=python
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
