# GCP BigQuery Migration (raw layer) — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.
>
> **Commits are the USER's responsibility.** Do NOT run `git commit`. Each task ends with a **Checkpoint** that states the suggested commit message; the user reviews and commits. Treat the checkpoint as a STOP-and-handoff point, not a git action.

**Goal:** Stand up the multi-dataset raw layer (football, credit, telco, paysim) in BigQuery via modular Terraform (3 layers, remote GCS state) and an idempotent `deploy.sh` driven by the active `gcloud` profile, while keeping local `docker-compose` (Postgres) working with the same unified `datasets/` folder.

**Architecture:** A single `datasets/` folder is the source of truth for raw CSVs. Terraform modules (`gcs_bucket`, `bigquery_dataset`, `bigquery_table`) are composed in per-environment layers (`00_base`, `01_data`) under `infra/envs/<env>/`. Terraform owns all DDL (datasets + tables with explicit JSON schemas); a separate load step only inserts rows. `deploy.sh` reads project/region from `gcloud`, ensures the TF-state bucket and APIs, generates `terraform.tfvars`, applies each layer, uploads CSVs to GCS, and `bq load --replace`s each table.

**Tech Stack:** Terraform (`hashicorp/google ~> 6.0`), BigQuery, Cloud Storage, `gcloud`/`bq`/`gsutil` CLIs, Bash, Python 3.11 + pandas (data prep + local ingest), Docker Compose + PostgreSQL 17 (local mode).

## Global Constraints

- **No hardcoded values** in Terraform: every project/region/name flows through `variables.tf` + generated `terraform.tfvars`. Verbatim provider: `hashicorp/google`, `version = "~> 6.0"`, `required_version >= 1.5`.
- **Terraform owns DDL** (datasets + tables). The load step performs **data only** (`bq load`), never DDL nor schema autodetect.
- **Raw layer = all columns typed `STRING`** in BigQuery (mirrors the repo's raw philosophy of `VARCHAR`/`TEXT`; avoids load-time type failures).
- **Idempotent end-to-end:** re-running `deploy.sh` must not error or duplicate data. Mechanisms: remote GCS state, `gcloud services enable` (repeatable), `gsutil mb` only-if-absent, `gsutil rsync`, declarative Terraform, `bq load --replace` (WRITE_TRUNCATE).
- **Missing large CSVs** (`df_completo_cr.csv`, paysim) must be **skipped without failing** the deploy.
- **BigQuery field names** must match `^[A-Za-z_][A-Za-z0-9_]*$` (standings year columns become `y2000`…`y2016`).
- **Dual mode, no regression:** `docker compose up` must still build the local Postgres DB and ingest all four themes from `datasets/`.
- **Commits:** performed by the user, not the worker.

---

## File Structure

**New / created:**
```
datasets/                                  # unified source of truth (Task 1)
  premier_league/ ...csv
  impago_credito/ ExplicacionVariables.csv (+ df_completo_cr.csv gitignored)
  telco_churn/    WA_Fn-UseC_-Telco-Customer-Churn.csv
  paysim_fraud/   (paysim_clean_initial.csv gitignored)
  README.md
infra/
  modules/
    gcs_bucket/        {main.tf,variables.tf,outputs.tf}        # Task 2
    bigquery_dataset/  {main.tf,variables.tf,outputs.tf}       # Task 3
    bigquery_table/    {main.tf,variables.tf,outputs.tf}       # Task 4
  envs/
    dev/
      00_base/  {providers.tf,variables.tf,main.tf,outputs.tf} # Task 6 (terraform.tfvars generated)
      01_data/  {providers.tf,variables.tf,main.tf,outputs.tf,schemas/*.json}  # Tasks 5,7
    prod/
      00_base/  01_data/                                        # Task 8 (mirror of dev)
02_Scripts/
  prepare_bq_data.py                       # Task 9 (football normalization + staging)
  ingest_telco.py                          # Task 11
  ingest_paysim.py                         # Task 11
deploy.sh                                  # Task 10 (repo root)
```

**Modified:**
```
.gitignore                                 # Task 1 (new big-file paths)
01_DataBase/init.sql                       # Task 11 (telco + paysim schemas/tables)
02_Scripts/ingest_data.py                  # Task 11 (read from datasets/)
02_Scripts/ingest_credit_data.py           # Task 11 (read from datasets/)
docker-compose.yaml                        # Task 11 (volume + pipeline command)
README.md                                  # Task 12
```

**Verification note:** A full `terraform apply` / `deploy.sh` run requires a real authenticated GCP project and is executed by the user. Worker-side verification is limited to static checks: `terraform fmt -check`, `terraform init -backend=false && terraform validate`, `bash -n`, `python -m py_compile`. These are the "tests" referenced in each task.

---

## Task 1: Unify datasets into `datasets/`

**Files:**
- Create: `datasets/premier_league/` (relocate from `data/raw/Datasets/premier_league/`)
- Create: `datasets/impago_credito/ExplicacionVariables.csv` (relocate)
- Create: `datasets/telco_churn/WA_Fn-UseC_-Telco-Customer-Churn.csv` (relocate)
- Create: `datasets/paysim_fraud/.gitkeep`
- Create: `datasets/README.md`
- Modify: `.gitignore`

**Interfaces:**
- Produces: the canonical raw-data root `datasets/<theme>/` consumed by Tasks 9, 10, 11.

- [ ] **Step 1: Create the unified folders and relocate present CSVs**

```bash
mkdir -p datasets/premier_league datasets/impago_credito datasets/telco_churn datasets/paysim_fraud
git mv data/raw/Datasets/premier_league/*.csv datasets/premier_league/
git mv data/raw/Datasets/impago_credito/ExplicacionVariables.csv datasets/impago_credito/
git mv INGES_TELCO/WA_Fn-UseC_-Telco-Customer-Churn.csv datasets/telco_churn/
touch datasets/paysim_fraud/.gitkeep
```
If `df_completo_cr.csv` exists locally (gitignored), move it too: `mv data/raw/Datasets/impago_credito/df_completo_cr.csv datasets/impago_credito/ 2>/dev/null || true`. Same for any local `paysim_clean_initial.csv` → `datasets/paysim_fraud/`.

- [ ] **Step 2: Add big-file ignores for the new locations**

Append to `.gitignore`:
```gitignore
# Unified datasets — large raw files (kept out of git)
datasets/impago_credito/df_completo_cr.csv
datasets/paysim_fraud/paysim_clean_initial.csv
```

- [ ] **Step 3: Document the unified data root**

Create `datasets/README.md`:
```markdown
# datasets/ — unified raw data (source of truth)

One subfolder per theme. Both local mode (`docker compose up` → Postgres) and
cloud mode (`./deploy.sh` → BigQuery) read raw CSVs from here.

| Theme | Folder | Raw file(s) | In git? |
|---|---|---|---|
| Premier League (football) | `premier_league/` | `20*.csv`, `EPLStandings.csv` | yes |
| Impago de crédito | `impago_credito/` | `df_completo_cr.csv` (~1.1 GB), `ExplicacionVariables.csv` | only the dictionary |
| Telco churn | `telco_churn/` | `WA_Fn-UseC_-Telco-Customer-Churn.csv` | yes |
| PaySim fraud | `paysim_fraud/` | `paysim_clean_initial.csv` (~470 MB) | no |

Large files (`df_completo_cr.csv`, `paysim_clean_initial.csv`) are gitignored;
the pipelines skip them without failing when absent.
```

- [ ] **Step 4: Verify structure and git state**

Run:
```bash
ls -R datasets/
git status --short
```
Expected: the four theme folders exist; `premier_league/*.csv`, `impago_credito/ExplicacionVariables.csv`, `telco_churn/WA_Fn-UseC_-Telco-Customer-Churn.csv` show as renamed (`R`) in git; gitignored big files (if present) do NOT appear.

- [ ] **Step 5: Checkpoint (commit — user)**

Suggested message: `refactor: unify raw datasets under datasets/ and update gitignore`

---

## Task 2: Terraform module `gcs_bucket`

**Files:**
- Create: `infra/modules/gcs_bucket/variables.tf`
- Create: `infra/modules/gcs_bucket/main.tf`
- Create: `infra/modules/gcs_bucket/outputs.tf`

**Interfaces:**
- Produces: `module.<x>.name`, `module.<x>.url`. Inputs: `project_id`, `name`, `location`, `force_destroy` (default `false`).

- [ ] **Step 1: Write `variables.tf`**

```hcl
variable "project_id" {
  type        = string
  description = "GCP project ID that owns the bucket."
}

variable "name" {
  type        = string
  description = "Globally-unique bucket name."
}

variable "location" {
  type        = string
  description = "Bucket location (region or multi-region)."
}

variable "force_destroy" {
  type        = bool
  description = "Allow deleting a non-empty bucket on destroy."
  default     = false
}
```

- [ ] **Step 2: Write `main.tf`**

```hcl
resource "google_storage_bucket" "this" {
  name                        = var.name
  project                     = var.project_id
  location                    = var.location
  force_destroy               = var.force_destroy
  uniform_bucket_level_access = true
}
```

- [ ] **Step 3: Write `outputs.tf`**

```hcl
output "name" {
  description = "Name of the created bucket."
  value       = google_storage_bucket.this.name
}

output "url" {
  description = "gs:// URL of the created bucket."
  value       = google_storage_bucket.this.url
}
```

- [ ] **Step 4: Verify formatting**

Run: `terraform -chdir=infra/modules/gcs_bucket fmt -check`
Expected: no output, exit 0. (A bare module without a provider block is validated together with its caller layer in Task 6.)

- [ ] **Step 5: Checkpoint (commit — user)**

Suggested message: `feat(infra): add reusable gcs_bucket module`

---

## Task 3: Terraform module `bigquery_dataset`

**Files:**
- Create: `infra/modules/bigquery_dataset/variables.tf`
- Create: `infra/modules/bigquery_dataset/main.tf`
- Create: `infra/modules/bigquery_dataset/outputs.tf`

**Interfaces:**
- Produces: `module.<x>.dataset_id`. Inputs: `project_id`, `dataset_id`, `location`, `description` (default `""`), `delete_contents_on_destroy` (default `false`), `labels` (default `{}`).

- [ ] **Step 1: Write `variables.tf`**

```hcl
variable "project_id" {
  type        = string
  description = "GCP project ID that owns the dataset."
}

variable "dataset_id" {
  type        = string
  description = "BigQuery dataset ID (e.g. raw_telco_data)."
}

variable "location" {
  type        = string
  description = "BigQuery dataset location (region or EU/US)."
}

variable "description" {
  type        = string
  description = "Human-readable dataset description."
  default     = ""
}

variable "delete_contents_on_destroy" {
  type        = bool
  description = "Delete tables when the dataset is destroyed."
  default     = false
}

variable "labels" {
  type        = map(string)
  description = "Labels applied to the dataset."
  default     = {}
}
```

- [ ] **Step 2: Write `main.tf`**

```hcl
resource "google_bigquery_dataset" "this" {
  project                    = var.project_id
  dataset_id                 = var.dataset_id
  location                   = var.location
  description                = var.description
  delete_contents_on_destroy = var.delete_contents_on_destroy
  labels                     = var.labels
}
```

- [ ] **Step 3: Write `outputs.tf`**

```hcl
output "dataset_id" {
  description = "ID of the created dataset."
  value       = google_bigquery_dataset.this.dataset_id
}
```

- [ ] **Step 4: Verify formatting**

Run: `terraform -chdir=infra/modules/bigquery_dataset fmt -check`
Expected: no output, exit 0.

- [ ] **Step 5: Checkpoint (commit — user)**

Suggested message: `feat(infra): add reusable bigquery_dataset module`

---

## Task 4: Terraform module `bigquery_table`

**Files:**
- Create: `infra/modules/bigquery_table/variables.tf`
- Create: `infra/modules/bigquery_table/main.tf`
- Create: `infra/modules/bigquery_table/outputs.tf`

**Interfaces:**
- Produces: `module.<x>.table_id`. Inputs: `project_id`, `dataset_id`, `table_id`, `schema_file` (path to a BQ JSON schema), `description` (default `""`), `deletion_protection` (default `true`), `labels` (default `{}`).

- [ ] **Step 1: Write `variables.tf`**

```hcl
variable "project_id" {
  type        = string
  description = "GCP project ID that owns the table."
}

variable "dataset_id" {
  type        = string
  description = "Parent BigQuery dataset ID."
}

variable "table_id" {
  type        = string
  description = "BigQuery table ID."
}

variable "schema_file" {
  type        = string
  description = "Path to a BigQuery JSON schema file."
}

variable "description" {
  type        = string
  description = "Human-readable table description."
  default     = ""
}

variable "deletion_protection" {
  type        = bool
  description = "Block table deletion via Terraform."
  default     = true
}

variable "labels" {
  type        = map(string)
  description = "Labels applied to the table."
  default     = {}
}
```

- [ ] **Step 2: Write `main.tf`**

```hcl
resource "google_bigquery_table" "this" {
  project             = var.project_id
  dataset_id          = var.dataset_id
  table_id            = var.table_id
  description         = var.description
  deletion_protection = var.deletion_protection
  schema              = file(var.schema_file)
  labels              = var.labels
}
```

- [ ] **Step 3: Write `outputs.tf`**

```hcl
output "table_id" {
  description = "ID of the created table."
  value       = google_bigquery_table.this.table_id
}
```

- [ ] **Step 4: Verify formatting**

Run: `terraform -chdir=infra/modules/bigquery_table fmt -check`
Expected: no output, exit 0.

- [ ] **Step 5: Checkpoint (commit — user)**

Suggested message: `feat(infra): add reusable bigquery_table module`

---

## Task 5: BigQuery schema JSON files

**Files:**
- Create: `infra/envs/dev/01_data/schemas/raw_matches.json`
- Create: `infra/envs/dev/01_data/schemas/raw_standings.json`
- Create: `infra/envs/dev/01_data/schemas/raw_loans.json`
- Create: `infra/envs/dev/01_data/schemas/diccionario_impago_credito.json`
- Create: `infra/envs/dev/01_data/schemas/raw_telco_customers.json`
- Create: `infra/envs/dev/01_data/schemas/raw_paysim_transactions.json`

**Interfaces:**
- Produces: schema files consumed by Task 7 (`bigquery_table` calls) and Task 9 (CSV column order must match these files exactly, in order).
- All fields are `{"type":"STRING","mode":"NULLABLE"}`.

- [ ] **Step 1: Write `raw_matches.json`** (25 fields, order = prepared CSV order)

```json
[
  {"name": "season", "type": "STRING", "mode": "NULLABLE"},
  {"name": "div", "type": "STRING", "mode": "NULLABLE"},
  {"name": "match_date", "type": "STRING", "mode": "NULLABLE"},
  {"name": "match_time", "type": "STRING", "mode": "NULLABLE"},
  {"name": "hometeam", "type": "STRING", "mode": "NULLABLE"},
  {"name": "awayteam", "type": "STRING", "mode": "NULLABLE"},
  {"name": "fthg", "type": "STRING", "mode": "NULLABLE"},
  {"name": "ftag", "type": "STRING", "mode": "NULLABLE"},
  {"name": "ftr", "type": "STRING", "mode": "NULLABLE"},
  {"name": "hthg", "type": "STRING", "mode": "NULLABLE"},
  {"name": "htag", "type": "STRING", "mode": "NULLABLE"},
  {"name": "htr", "type": "STRING", "mode": "NULLABLE"},
  {"name": "referee", "type": "STRING", "mode": "NULLABLE"},
  {"name": "h_shot", "type": "STRING", "mode": "NULLABLE"},
  {"name": "a_shot", "type": "STRING", "mode": "NULLABLE"},
  {"name": "hst", "type": "STRING", "mode": "NULLABLE"},
  {"name": "ast", "type": "STRING", "mode": "NULLABLE"},
  {"name": "hf", "type": "STRING", "mode": "NULLABLE"},
  {"name": "af", "type": "STRING", "mode": "NULLABLE"},
  {"name": "hc", "type": "STRING", "mode": "NULLABLE"},
  {"name": "ac", "type": "STRING", "mode": "NULLABLE"},
  {"name": "hy", "type": "STRING", "mode": "NULLABLE"},
  {"name": "ay", "type": "STRING", "mode": "NULLABLE"},
  {"name": "hr", "type": "STRING", "mode": "NULLABLE"},
  {"name": "ar", "type": "STRING", "mode": "NULLABLE"}
]
```

- [ ] **Step 2: Write `raw_standings.json`** (team + y2000…y2016)

```json
[
  {"name": "team", "type": "STRING", "mode": "NULLABLE"},
  {"name": "y2000", "type": "STRING", "mode": "NULLABLE"},
  {"name": "y2001", "type": "STRING", "mode": "NULLABLE"},
  {"name": "y2002", "type": "STRING", "mode": "NULLABLE"},
  {"name": "y2003", "type": "STRING", "mode": "NULLABLE"},
  {"name": "y2004", "type": "STRING", "mode": "NULLABLE"},
  {"name": "y2005", "type": "STRING", "mode": "NULLABLE"},
  {"name": "y2006", "type": "STRING", "mode": "NULLABLE"},
  {"name": "y2007", "type": "STRING", "mode": "NULLABLE"},
  {"name": "y2008", "type": "STRING", "mode": "NULLABLE"},
  {"name": "y2009", "type": "STRING", "mode": "NULLABLE"},
  {"name": "y2010", "type": "STRING", "mode": "NULLABLE"},
  {"name": "y2011", "type": "STRING", "mode": "NULLABLE"},
  {"name": "y2012", "type": "STRING", "mode": "NULLABLE"},
  {"name": "y2013", "type": "STRING", "mode": "NULLABLE"},
  {"name": "y2014", "type": "STRING", "mode": "NULLABLE"},
  {"name": "y2015", "type": "STRING", "mode": "NULLABLE"},
  {"name": "y2016", "type": "STRING", "mode": "NULLABLE"}
]
```

- [ ] **Step 3: Write `raw_loans.json`** (38 fields, names from `01_DataBase/init.sql`, excluding the synthetic `loan_id`)

```json
[
  {"name": "puntuacion_crediticia_min", "type": "STRING", "mode": "NULLABLE"},
  {"name": "puntuacion_crediticia_max", "type": "STRING", "mode": "NULLABLE"},
  {"name": "importe_solicitado", "type": "STRING", "mode": "NULLABLE"},
  {"name": "importe_financiado", "type": "STRING", "mode": "NULLABLE"},
  {"name": "ratio_prestamo_ingresos", "type": "STRING", "mode": "NULLABLE"},
  {"name": "tipo_interes", "type": "STRING", "mode": "NULLABLE"},
  {"name": "plazo_prestamo", "type": "STRING", "mode": "NULLABLE"},
  {"name": "antiguedad_laboral", "type": "STRING", "mode": "NULLABLE"},
  {"name": "ingresos_anuales", "type": "STRING", "mode": "NULLABLE"},
  {"name": "finalidad_prestamo", "type": "STRING", "mode": "NULLABLE"},
  {"name": "estado_prestamo", "type": "STRING", "mode": "NULLABLE"},
  {"name": "cuota_mensual", "type": "STRING", "mode": "NULLABLE"},
  {"name": "estado_verificacion_ingresos", "type": "STRING", "mode": "NULLABLE"},
  {"name": "fecha_emision", "type": "STRING", "mode": "NULLABLE"},
  {"name": "plan_pagos_activo", "type": "STRING", "mode": "NULLABLE"},
  {"name": "impago_ultimos_2_anios", "type": "STRING", "mode": "NULLABLE"},
  {"name": "fecha_primera_linea_credito", "type": "STRING", "mode": "NULLABLE"},
  {"name": "consultas_credito_ultimos_6_meses", "type": "STRING", "mode": "NULLABLE"},
  {"name": "lineas_credito_abiertas", "type": "STRING", "mode": "NULLABLE"},
  {"name": "registros_publicos_negativos", "type": "STRING", "mode": "NULLABLE"},
  {"name": "saldo_credito_revolving", "type": "STRING", "mode": "NULLABLE"},
  {"name": "porcentaje_uso_credito_revolving", "type": "STRING", "mode": "NULLABLE"},
  {"name": "total_lineas_credito", "type": "STRING", "mode": "NULLABLE"},
  {"name": "capital_pendiente", "type": "STRING", "mode": "NULLABLE"},
  {"name": "total_pagado", "type": "STRING", "mode": "NULLABLE"},
  {"name": "capital_pagado", "type": "STRING", "mode": "NULLABLE"},
  {"name": "intereses_pagados", "type": "STRING", "mode": "NULLABLE"},
  {"name": "fecha_ultimo_pago", "type": "STRING", "mode": "NULLABLE"},
  {"name": "importe_ultimo_pago", "type": "STRING", "mode": "NULLABLE"},
  {"name": "fecha_proximo_pago", "type": "STRING", "mode": "NULLABLE"},
  {"name": "tipo_solicitud", "type": "STRING", "mode": "NULLABLE"},
  {"name": "cuentas_hipotecarias", "type": "STRING", "mode": "NULLABLE"},
  {"name": "bancarrotas_publicas", "type": "STRING", "mode": "NULLABLE"},
  {"name": "grado_riesgo", "type": "STRING", "mode": "NULLABLE"},
  {"name": "tipo_vivienda", "type": "STRING", "mode": "NULLABLE"},
  {"name": "puntuacion_crediticia_media", "type": "STRING", "mode": "NULLABLE"},
  {"name": "importe_no_financiado", "type": "STRING", "mode": "NULLABLE"},
  {"name": "ratio_financiacion", "type": "STRING", "mode": "NULLABLE"}
]
```

> NOTE for Task 9: confirm `df_completo_cr.csv` column order matches this list. If the CSV order differs, the prep step must reorder columns to this exact sequence before upload (bq load maps CSV columns to schema by position).

- [ ] **Step 4: Write `diccionario_impago_credito.json`**

```json
[
  {"name": "nombre", "type": "STRING", "mode": "NULLABLE"},
  {"name": "explicacion", "type": "STRING", "mode": "NULLABLE"}
]
```

- [ ] **Step 5: Write `raw_telco_customers.json`** (21 fields, CSV header order)

```json
[
  {"name": "customerID", "type": "STRING", "mode": "NULLABLE"},
  {"name": "gender", "type": "STRING", "mode": "NULLABLE"},
  {"name": "SeniorCitizen", "type": "STRING", "mode": "NULLABLE"},
  {"name": "Partner", "type": "STRING", "mode": "NULLABLE"},
  {"name": "Dependents", "type": "STRING", "mode": "NULLABLE"},
  {"name": "tenure", "type": "STRING", "mode": "NULLABLE"},
  {"name": "PhoneService", "type": "STRING", "mode": "NULLABLE"},
  {"name": "MultipleLines", "type": "STRING", "mode": "NULLABLE"},
  {"name": "InternetService", "type": "STRING", "mode": "NULLABLE"},
  {"name": "OnlineSecurity", "type": "STRING", "mode": "NULLABLE"},
  {"name": "OnlineBackup", "type": "STRING", "mode": "NULLABLE"},
  {"name": "DeviceProtection", "type": "STRING", "mode": "NULLABLE"},
  {"name": "TechSupport", "type": "STRING", "mode": "NULLABLE"},
  {"name": "StreamingTV", "type": "STRING", "mode": "NULLABLE"},
  {"name": "StreamingMovies", "type": "STRING", "mode": "NULLABLE"},
  {"name": "Contract", "type": "STRING", "mode": "NULLABLE"},
  {"name": "PaperlessBilling", "type": "STRING", "mode": "NULLABLE"},
  {"name": "PaymentMethod", "type": "STRING", "mode": "NULLABLE"},
  {"name": "MonthlyCharges", "type": "STRING", "mode": "NULLABLE"},
  {"name": "TotalCharges", "type": "STRING", "mode": "NULLABLE"},
  {"name": "Churn", "type": "STRING", "mode": "NULLABLE"}
]
```

- [ ] **Step 6: Write `raw_paysim_transactions.json`** (8 fields, clean CSV order)

```json
[
  {"name": "step", "type": "STRING", "mode": "NULLABLE"},
  {"name": "type", "type": "STRING", "mode": "NULLABLE"},
  {"name": "amount", "type": "STRING", "mode": "NULLABLE"},
  {"name": "oldbalanceOrg", "type": "STRING", "mode": "NULLABLE"},
  {"name": "newbalanceOrig", "type": "STRING", "mode": "NULLABLE"},
  {"name": "oldbalanceDest", "type": "STRING", "mode": "NULLABLE"},
  {"name": "newbalanceDest", "type": "STRING", "mode": "NULLABLE"},
  {"name": "isFraud", "type": "STRING", "mode": "NULLABLE"}
]
```

- [ ] **Step 7: Verify JSON validity**

Run: `for f in infra/envs/dev/01_data/schemas/*.json; do python -c "import json,sys; json.load(open(sys.argv[1])); print('ok', sys.argv[1])" "$f"; done`
Expected: `ok ...` printed for all six files, exit 0.

- [ ] **Step 8: Checkpoint (commit — user)**

Suggested message: `feat(infra): add BigQuery raw-table schemas`

---

## Task 6: `dev/00_base` layer (ingestion bucket + remote state)

**Files:**
- Create: `infra/envs/dev/00_base/providers.tf`
- Create: `infra/envs/dev/00_base/variables.tf`
- Create: `infra/envs/dev/00_base/main.tf`
- Create: `infra/envs/dev/00_base/outputs.tf`
- (Not committed; generated by `deploy.sh`): `infra/envs/dev/00_base/terraform.tfvars`

**Interfaces:**
- Consumes: `module.gcs_bucket` (Task 2).
- Produces: ingestion bucket named `${project_id}-${app_name}-data-${environment}`; output `data_bucket_name` consumed by `deploy.sh` (Task 10).

- [ ] **Step 1: Write `providers.tf`** (remote GCS backend; bucket/prefix passed at init by `deploy.sh`)

```hcl
terraform {
  required_version = ">= 1.5"

  required_providers {
    google = {
      source  = "hashicorp/google"
      version = "~> 6.0"
    }
  }

  backend "gcs" {}
}

provider "google" {
  project = var.project_id
  region  = var.region
}
```

- [ ] **Step 2: Write `variables.tf`**

```hcl
variable "project_id" {
  type        = string
  description = "GCP project ID (from the active gcloud profile)."
}

variable "region" {
  type        = string
  description = "Default region for regional resources."
}

variable "environment" {
  type        = string
  description = "Deployment environment (dev, prod)."
}

variable "app_name" {
  type        = string
  description = "Application/platform short name, used in resource names."
}
```

- [ ] **Step 3: Write `main.tf`**

```hcl
module "data_bucket" {
  source = "../../../modules/gcs_bucket"

  project_id    = var.project_id
  name          = "${var.project_id}-${var.app_name}-data-${var.environment}"
  location      = var.region
  force_destroy = var.environment == "dev"
}
```

- [ ] **Step 4: Write `outputs.tf`**

```hcl
output "data_bucket_name" {
  description = "Name of the ingestion bucket used to stage CSVs for BigQuery."
  value       = module.data_bucket.name
}
```

- [ ] **Step 5: Verify formatting and validation (no backend, no remote calls)**

Run:
```bash
terraform -chdir=infra/envs/dev/00_base fmt -check
terraform -chdir=infra/envs/dev/00_base init -backend=false -input=false
terraform -chdir=infra/envs/dev/00_base validate
```
Expected: `fmt` clean; `init` downloads the google provider; `validate` prints "Success! The configuration is valid."

- [ ] **Step 6: Checkpoint (commit — user)**

Suggested message: `feat(infra): add dev 00_base layer (ingestion bucket, gcs backend)`

---

## Task 7: `dev/01_data` layer (BigQuery datasets + tables)

**Files:**
- Create: `infra/envs/dev/01_data/providers.tf`
- Create: `infra/envs/dev/01_data/variables.tf`
- Create: `infra/envs/dev/01_data/main.tf`
- Create: `infra/envs/dev/01_data/outputs.tf`
- Uses: `infra/envs/dev/01_data/schemas/*.json` (Task 5)

**Interfaces:**
- Consumes: `module.bigquery_dataset` (Task 3), `module.bigquery_table` (Task 4), schema files (Task 5).
- Produces: datasets `raw_football_data`, `raw_credit_data`, `raw_telco_data`, `raw_paysim_data` and their tables; outputs consumed by `deploy.sh` (Task 10) to drive `bq load`.

- [ ] **Step 1: Write `providers.tf`** (identical pattern to Task 6)

```hcl
terraform {
  required_version = ">= 1.5"

  required_providers {
    google = {
      source  = "hashicorp/google"
      version = "~> 6.0"
    }
  }

  backend "gcs" {}
}

provider "google" {
  project = var.project_id
  region  = var.region
}
```

- [ ] **Step 2: Write `variables.tf`**

```hcl
variable "project_id" {
  type        = string
  description = "GCP project ID (from the active gcloud profile)."
}

variable "region" {
  type        = string
  description = "Default region; also used as BigQuery dataset location."
}

variable "environment" {
  type        = string
  description = "Deployment environment (dev, prod)."
}

variable "app_name" {
  type        = string
  description = "Application/platform short name, used in labels."
}

variable "bq_location" {
  type        = string
  description = "BigQuery datasets location (region or EU/US). Defaults to region."
  default     = ""
}
```

- [ ] **Step 3: Write `main.tf`** (datasets + tables via modules; `deletion_protection` off in dev)

```hcl
locals {
  bq_location  = var.bq_location != "" ? var.bq_location : var.region
  is_dev       = var.environment == "dev"
  common_label = { app = var.app_name, env = var.environment, layer = "data" }
}

# ---- Datasets (one per theme) ----
module "ds_football" {
  source                     = "../../../modules/bigquery_dataset"
  project_id                 = var.project_id
  dataset_id                 = "raw_football_data"
  location                   = local.bq_location
  description                = "Raw Premier League data"
  delete_contents_on_destroy = local.is_dev
  labels                     = local.common_label
}

module "ds_credit" {
  source                     = "../../../modules/bigquery_dataset"
  project_id                 = var.project_id
  dataset_id                 = "raw_credit_data"
  location                   = local.bq_location
  description                = "Raw credit-default data and dictionary"
  delete_contents_on_destroy = local.is_dev
  labels                     = local.common_label
}

module "ds_telco" {
  source                     = "../../../modules/bigquery_dataset"
  project_id                 = var.project_id
  dataset_id                 = "raw_telco_data"
  location                   = local.bq_location
  description                = "Raw telco churn data"
  delete_contents_on_destroy = local.is_dev
  labels                     = local.common_label
}

module "ds_paysim" {
  source                     = "../../../modules/bigquery_dataset"
  project_id                 = var.project_id
  dataset_id                 = "raw_paysim_data"
  location                   = local.bq_location
  description                = "Raw PaySim fraud data"
  delete_contents_on_destroy = local.is_dev
  labels                     = local.common_label
}

# ---- Tables ----
module "tbl_raw_matches" {
  source              = "../../../modules/bigquery_table"
  project_id          = var.project_id
  dataset_id          = module.ds_football.dataset_id
  table_id            = "raw_matches"
  schema_file         = "${path.module}/schemas/raw_matches.json"
  deletion_protection = !local.is_dev
  labels              = local.common_label
}

module "tbl_raw_standings" {
  source              = "../../../modules/bigquery_table"
  project_id          = var.project_id
  dataset_id          = module.ds_football.dataset_id
  table_id            = "raw_standings"
  schema_file         = "${path.module}/schemas/raw_standings.json"
  deletion_protection = !local.is_dev
  labels              = local.common_label
}

module "tbl_raw_loans" {
  source              = "../../../modules/bigquery_table"
  project_id          = var.project_id
  dataset_id          = module.ds_credit.dataset_id
  table_id            = "raw_loans"
  schema_file         = "${path.module}/schemas/raw_loans.json"
  deletion_protection = !local.is_dev
  labels              = local.common_label
}

module "tbl_diccionario" {
  source              = "../../../modules/bigquery_table"
  project_id          = var.project_id
  dataset_id          = module.ds_credit.dataset_id
  table_id            = "diccionario_impago_credito"
  schema_file         = "${path.module}/schemas/diccionario_impago_credito.json"
  deletion_protection = !local.is_dev
  labels              = local.common_label
}

module "tbl_raw_telco" {
  source              = "../../../modules/bigquery_table"
  project_id          = var.project_id
  dataset_id          = module.ds_telco.dataset_id
  table_id            = "raw_telco_customers"
  schema_file         = "${path.module}/schemas/raw_telco_customers.json"
  deletion_protection = !local.is_dev
  labels              = local.common_label
}

module "tbl_raw_paysim" {
  source              = "../../../modules/bigquery_table"
  project_id          = var.project_id
  dataset_id          = module.ds_paysim.dataset_id
  table_id            = "raw_paysim_transactions"
  schema_file         = "${path.module}/schemas/raw_paysim_transactions.json"
  deletion_protection = !local.is_dev
  labels              = local.common_label
}
```

- [ ] **Step 4: Write `outputs.tf`**

```hcl
output "datasets" {
  description = "Created BigQuery dataset IDs."
  value = [
    module.ds_football.dataset_id,
    module.ds_credit.dataset_id,
    module.ds_telco.dataset_id,
    module.ds_paysim.dataset_id,
  ]
}
```

- [ ] **Step 5: Verify formatting and validation**

Run:
```bash
terraform -chdir=infra/envs/dev/01_data fmt -check
terraform -chdir=infra/envs/dev/01_data init -backend=false -input=false
terraform -chdir=infra/envs/dev/01_data validate
```
Expected: `fmt` clean; `validate` → "Success! The configuration is valid." (`file()` reads the schema JSONs at plan time; they must exist from Task 5.)

- [ ] **Step 6: Checkpoint (commit — user)**

Suggested message: `feat(infra): add dev 01_data layer (BigQuery datasets + raw tables)`

---

## Task 8: `prod` scaffold

**Files:**
- Create: `infra/envs/prod/00_base/{providers.tf,variables.tf,main.tf,outputs.tf}`
- Create: `infra/envs/prod/01_data/{providers.tf,variables.tf,main.tf,outputs.tf,schemas/*.json}`

**Interfaces:**
- Identical to dev; `environment` value `prod` flips `is_dev`-gated behaviors (deletion protection ON, no force_destroy, no delete_contents).

- [ ] **Step 1: Mirror the dev layers into prod**

```bash
mkdir -p infra/envs/prod
cp -r infra/envs/dev/00_base infra/envs/prod/00_base
cp -r infra/envs/dev/01_data infra/envs/prod/01_data
# Remove any generated state/tfvars artifacts that must not be copied
rm -f infra/envs/prod/00_base/terraform.tfvars infra/envs/prod/01_data/terraform.tfvars
rm -rf infra/envs/prod/00_base/.terraform infra/envs/prod/01_data/.terraform
```
The `.tf` files are environment-agnostic (all environment-specific values arrive via `terraform.tfvars` generated by `deploy.sh`), so no edits are needed — only the copy.

- [ ] **Step 2: Verify prod validates**

Run:
```bash
terraform -chdir=infra/envs/prod/00_base init -backend=false -input=false && terraform -chdir=infra/envs/prod/00_base validate
terraform -chdir=infra/envs/prod/01_data init -backend=false -input=false && terraform -chdir=infra/envs/prod/01_data validate
```
Expected: both print "Success! The configuration is valid."

- [ ] **Step 3: Checkpoint (commit — user)**

Suggested message: `feat(infra): scaffold prod environment (mirror of dev)`

---

## Task 9: `prepare_bq_data.py` (football normalization + load staging)

**Files:**
- Create: `02_Scripts/prepare_bq_data.py`

**Interfaces:**
- Consumes: `datasets/<theme>/` raw CSVs (Task 1), schema column orders (Task 5).
- Produces: a staging dir `build/bq/` containing one load-ready, header-included CSV per table, with columns in the **exact order** of the matching schema JSON. Files produced only for themes whose source CSVs are present. Consumed by `deploy.sh` (Task 10).
- CLI: `python 02_Scripts/prepare_bq_data.py --datasets-dir datasets --out-dir build/bq`

- [ ] **Step 1: Write the prep script**

```python
"""Build load-ready CSVs for BigQuery from the unified datasets/ folder.

Each output CSV has a header and its columns in the exact order of the
matching BigQuery JSON schema, so `bq load` maps columns by position
correctly. Missing source files are skipped (not an error).
"""
from __future__ import annotations

import argparse
import glob
import os

import pandas as pd

MATCH_COLUMNS = [
    "season", "div", "match_date", "match_time", "hometeam", "awayteam",
    "fthg", "ftag", "ftr", "hthg", "htag", "htr", "referee",
    "h_shot", "a_shot", "hst", "ast", "hf", "af", "hc", "ac",
    "hy", "ay", "hr", "ar",
]
STANDINGS_COLUMNS = ["team"] + [f"y{y}" for y in range(2000, 2017)]


def _write(df: pd.DataFrame, out_dir: str, name: str) -> None:
    path = os.path.join(out_dir, name)
    df.to_csv(path, index=False)
    print(f"  wrote {path} ({len(df)} rows)")


def prepare_football(datasets_dir: str, out_dir: str) -> None:
    base = os.path.join(datasets_dir, "premier_league")
    season_files = sorted(glob.glob(os.path.join(base, "**", "20*.csv"), recursive=True))
    frames = []
    for f in season_files:
        season = os.path.splitext(os.path.basename(f))[0]
        df = pd.read_csv(f, encoding="unicode_escape")
        df.columns = [c.lower() for c in df.columns]
        df = df.rename(columns={"date": "match_date", "time": "match_time",
                                "hs": "h_shot", "as": "a_shot"})
        df["season"] = season
        df = df.reindex(columns=MATCH_COLUMNS)
        frames.append(df)
    if frames:
        _write(pd.concat(frames, ignore_index=True), out_dir, "raw_matches.csv")
    else:
        print("  football: no season CSVs found, skipping raw_matches")

    standings = os.path.join(base, "EPLStandings.csv")
    if os.path.exists(standings):
        df = pd.read_csv(standings)
        df.columns = ["team"] + [f"y{c}" for c in df.columns[1:]]
        df = df.reindex(columns=STANDINGS_COLUMNS)
        _write(df, out_dir, "raw_standings.csv")
    else:
        print("  football: EPLStandings.csv not found, skipping raw_standings")


def passthrough(src: str, out_dir: str, name: str) -> None:
    """Copy a CSV as-is (already schema-aligned) if present."""
    if os.path.exists(src):
        df = pd.read_csv(src, dtype=str, keep_default_na=False)
        _write(df, out_dir, name)
    else:
        print(f"  skip (absent): {src}")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--datasets-dir", default="datasets")
    parser.add_argument("--out-dir", default="build/bq")
    args = parser.parse_args()
    os.makedirs(args.out_dir, exist_ok=True)

    print("Preparing football...")
    prepare_football(args.datasets_dir, args.out_dir)

    print("Preparing credit...")
    passthrough(os.path.join(args.datasets_dir, "impago_credito", "df_completo_cr.csv"),
                args.out_dir, "raw_loans.csv")
    passthrough(os.path.join(args.datasets_dir, "impago_credito", "ExplicacionVariables.csv"),
                args.out_dir, "diccionario_impago_credito.csv")

    print("Preparing telco...")
    passthrough(os.path.join(args.datasets_dir, "telco_churn", "WA_Fn-UseC_-Telco-Customer-Churn.csv"),
                args.out_dir, "raw_telco_customers.csv")

    print("Preparing paysim...")
    passthrough(os.path.join(args.datasets_dir, "paysim_fraud", "paysim_clean_initial.csv"),
                args.out_dir, "raw_paysim_transactions.csv")

    print("Done.")


if __name__ == "__main__":
    main()
```

> NOTE: `raw_loans.csv` passthrough assumes `df_completo_cr.csv` already carries the 38 columns in the `raw_loans.json` order. During execution, verify with `head -1`; if the header differs, add a `reindex(columns=LOAN_COLUMNS)` like football. The credit dictionary CSV may be `nombre,explicacion`; if its header differs, rename to those two names.

- [ ] **Step 2: Verify it compiles**

Run: `python -m py_compile 02_Scripts/prepare_bq_data.py`
Expected: exit 0, no output.

- [ ] **Step 3: Smoke-test on present data (football + telco are in git)**

Run: `python 02_Scripts/prepare_bq_data.py --datasets-dir datasets --out-dir build/bq && head -1 build/bq/raw_matches.csv && head -1 build/bq/raw_telco_customers.csv`
Expected: prints written rows; `raw_matches.csv` header equals the 25 `MATCH_COLUMNS`; `raw_telco_customers.csv` header equals the 21 telco columns. Absent themes (credit big file, paysim) print "skip (absent)".

- [ ] **Step 4: Ensure the staging dir is ignored by git**

Append to `.gitignore`:
```gitignore
# Generated BigQuery load-staging artifacts
build/
```

- [ ] **Step 5: Checkpoint (commit — user)**

Suggested message: `feat(scripts): add prepare_bq_data.py for BigQuery load staging`

---

## Task 10: `deploy.sh` (cloud orchestration)

**Files:**
- Create: `deploy.sh` (repo root)

**Interfaces:**
- Consumes: active `gcloud` profile (`project`, `compute/region`); `infra/` layers (Tasks 6–8); `prepare_bq_data.py` (Task 9); schema files (Task 5).
- Produces: deployed BigQuery raw layer; no outputs consumed by later tasks.

- [ ] **Step 1: Write `deploy.sh`**

```bash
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
[ -d "infra/envs/$ENV" ] || { echo "Error: infra/envs/$ENV does not exist."; exit 1; }

# --- Configuration from the active gcloud profile ---
PROJECT_ID=$(gcloud config get-value project 2>/dev/null)
REGION=$(gcloud config get-value compute/region 2>/dev/null)
[ -z "$PROJECT_ID" ] || [ "$PROJECT_ID" = "(unset)" ] && { echo "Error: no gcloud project set. Run: gcloud config set project <id>"; exit 1; }
[ -z "$REGION" ] || [ "$REGION" = "(unset)" ] && { echo "Error: no gcloud region set. Run: gcloud config set compute/region <region>"; exit 1; }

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
  cat > "infra/envs/$ENV/$LAYER/terraform.tfvars" <<EOF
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
  local dir="infra/envs/$ENV/$layer"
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
python 02_Scripts/prepare_bq_data.py --datasets-dir datasets --out-dir build/bq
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
    terraform -chdir="infra/envs/$ENV/01_data" destroy -auto-approve
    terraform -chdir="infra/envs/$ENV/00_base" destroy -auto-approve
    echo "Destroy complete."
  else
    echo "Destroy cancelled."
  fi
fi

echo ""
echo "Deployment finished for environment '$ENV'."
```

- [ ] **Step 2: Verify shell syntax**

Run: `bash -n deploy.sh`
Expected: exit 0, no output.

- [ ] **Step 3: Make it executable**

Run: `chmod +x deploy.sh && git update-index --chmod=+x deploy.sh 2>/dev/null || true`
Expected: file is executable.

- [ ] **Step 4: Checkpoint (commit — user)**

Suggested message: `feat: add deploy.sh to provision and load the BigQuery raw layer`

> **User-run end-to-end verification (requires authenticated GCP project):**
> `gcloud auth login && gcloud config set project <id> && gcloud config set compute/region <region>`, then `./deploy.sh` (env `dev`). Confirm datasets/tables exist (`bq ls raw_telco_data`) and a re-run produces no errors and identical row counts (`bq query --use_legacy_sql=false 'SELECT COUNT(*) FROM raw_telco_data.raw_telco_customers'`). This is the acceptance test for criteria 4 and 5; it is performed by the user, not the worker.

---

## Task 11: Local mode — extend Postgres to all four themes from `datasets/`

**Files:**
- Modify: `01_DataBase/init.sql` (add telco + paysim schemas/tables)
- Modify: `02_Scripts/ingest_data.py` (read from `datasets/premier_league`)
- Modify: `02_Scripts/ingest_credit_data.py` (read from `datasets/impago_credito`)
- Create: `02_Scripts/ingest_telco.py`
- Create: `02_Scripts/ingest_paysim.py`
- Modify: `docker-compose.yaml` (mount `datasets/`, run new ingest steps)

**Interfaces:**
- Consumes: `datasets/<theme>/` (Task 1).
- Produces: a local Postgres DB with raw tables for all four themes, mirroring the BigQuery raw layer. No regression to existing football/credit ingest.

- [ ] **Step 1: Add telco + paysim schemas to `init.sql`**

Append to `01_DataBase/init.sql`:
```sql
-- ============================================================================
-- Telco churn — raw layer (all columns TEXT)
-- ============================================================================
CREATE SCHEMA IF NOT EXISTS raw_telco_data;

CREATE TABLE IF NOT EXISTS raw_telco_data.raw_telco_customers (
    "customerID"       TEXT,
    gender             TEXT,
    "SeniorCitizen"    TEXT,
    "Partner"          TEXT,
    "Dependents"       TEXT,
    tenure             TEXT,
    "PhoneService"     TEXT,
    "MultipleLines"    TEXT,
    "InternetService"  TEXT,
    "OnlineSecurity"   TEXT,
    "OnlineBackup"     TEXT,
    "DeviceProtection" TEXT,
    "TechSupport"      TEXT,
    "StreamingTV"      TEXT,
    "StreamingMovies"  TEXT,
    "Contract"         TEXT,
    "PaperlessBilling" TEXT,
    "PaymentMethod"    TEXT,
    "MonthlyCharges"   TEXT,
    "TotalCharges"     TEXT,
    "Churn"            TEXT
);

-- ============================================================================
-- PaySim fraud — raw layer (all columns TEXT)
-- ============================================================================
CREATE SCHEMA IF NOT EXISTS raw_paysim_data;

CREATE TABLE IF NOT EXISTS raw_paysim_data.raw_paysim_transactions (
    step             TEXT,
    type             TEXT,
    amount           TEXT,
    "oldbalanceOrg"  TEXT,
    "newbalanceOrig" TEXT,
    "oldbalanceDest" TEXT,
    "newbalanceDest" TEXT,
    "isFraud"        TEXT
);
```

- [ ] **Step 2: Repoint football ingest to `datasets/`**

In `02_Scripts/ingest_data.py`, change the raw path line:
```python
    raw_data_path = "/app/data/raw/Datasets/premier_league"
```
to:
```python
    raw_data_path = "/app/datasets/premier_league"
```

- [ ] **Step 3: Repoint credit ingest to `datasets/`**

In `02_Scripts/ingest_credit_data.py`, update the credit CSV and dictionary paths to the new locations under `/app/datasets/impago_credito/` (`df_completo_cr.csv` and `ExplicacionVariables.csv`). Keep the existing TRUNCATE+COPY (idempotent) behavior unchanged.

- [ ] **Step 4: Write `02_Scripts/ingest_telco.py`** (idempotent: replace)

```python
import os
import pandas as pd
from sqlalchemy import create_engine

CSV = "/app/datasets/telco_churn/WA_Fn-UseC_-Telco-Customer-Churn.csv"


def main() -> None:
    if not os.path.exists(CSV):
        print(f"telco: {CSV} not found, skipping.")
        return
    user = os.getenv("POSTGRES_USER", "postgres")
    password = os.getenv("POSTGRES_PASSWORD", "")
    db_name = os.getenv("POSTGRES_DB", "tfmsolutionsdb")
    host = "db"
    port = os.getenv("POSTGRES_PORT", "5432")
    engine = create_engine(f"postgresql://{user}:{password}@{host}:{port}/{db_name}")

    df = pd.read_csv(CSV, dtype=str, keep_default_na=False)
    df.to_sql("raw_telco_customers", con=engine, schema="raw_telco_data",
              if_exists="replace", index=False)
    print(f"telco: ingested {len(df)} rows into raw_telco_data.raw_telco_customers")


if __name__ == "__main__":
    main()
```

- [ ] **Step 5: Write `02_Scripts/ingest_paysim.py`** (idempotent: replace; skips if absent)

```python
import os
import pandas as pd
from sqlalchemy import create_engine

CSV = "/app/datasets/paysim_fraud/paysim_clean_initial.csv"


def main() -> None:
    if not os.path.exists(CSV):
        print(f"paysim: {CSV} not found, skipping.")
        return
    user = os.getenv("POSTGRES_USER", "postgres")
    password = os.getenv("POSTGRES_PASSWORD", "")
    db_name = os.getenv("POSTGRES_DB", "tfmsolutionsdb")
    host = "db"
    port = os.getenv("POSTGRES_PORT", "5432")
    engine = create_engine(f"postgresql://{user}:{password}@{host}:{port}/{db_name}")

    df = pd.read_csv(CSV, dtype=str, keep_default_na=False)
    df.to_sql("raw_paysim_transactions", con=engine, schema="raw_paysim_data",
              if_exists="replace", index=False, chunksize=50000, method="multi")
    print(f"paysim: ingested {len(df)} rows into raw_paysim_data.raw_paysim_transactions")


if __name__ == "__main__":
    main()
```

- [ ] **Step 6: Update `docker-compose.yaml`**

Change the `data_pipeline` service to mount the unified folder and run all ingests. Replace its `volumes` and `command`:
```yaml
    volumes:
     - ./datasets:/app/datasets
    command: sh -c "python ingest_data.py && python ingest_credit_data.py && python ingest_telco.py && python ingest_paysim.py"
```
Apply the same `./datasets:/app/datasets` volume to the `data_download` service if it still references the old path.

- [ ] **Step 7: Verify scripts compile and compose is valid**

Run:
```bash
python -m py_compile 02_Scripts/ingest_telco.py 02_Scripts/ingest_paysim.py 02_Scripts/ingest_data.py 02_Scripts/ingest_credit_data.py
docker compose config >/dev/null && echo "compose OK"
```
Expected: py_compile exit 0; `compose OK` printed.

- [ ] **Step 8: (Optional, user) Full local run**

Run: `docker compose up --build` then verify telco rows: `docker exec -it postgresdb_container psql -U postgres -d tfmsolutionsdb -c "SELECT COUNT(*) FROM raw_telco_data.raw_telco_customers;"`
Expected: ~7,043 rows. (Requires Docker; user-run.)

- [ ] **Step 9: Checkpoint (commit — user)**

Suggested message: `feat: extend local Postgres pipeline to telco + paysim from datasets/`

---

## Task 12: Documentation

**Files:**
- Modify: `README.md`

**Interfaces:** none (docs only).

- [ ] **Step 1: Update README structure and add a cloud section**

In `README.md`:
1. Update the "Estructura del repositorio" tree to show `datasets/`, `infra/`, and `deploy.sh`.
2. Replace references to `data/raw/Datasets/...` with `datasets/...`.
3. Add a new section **"☁️ Despliegue en GCP (BigQuery)"** documenting: prerequisites (`gcloud`, `bq`, `gsutil`, `terraform`, authenticated project + region), the 3-layer/module Terraform design, the rule **"Terraform crea datasets y tablas; el paso de carga solo inserta"**, remote GCS state, and the command:
```bash
./deploy.sh        # choose env (dev/prod), confirm; provisions + loads BigQuery
```
4. Note the dual mode: `docker compose up` (local Postgres) vs `./deploy.sh` (cloud BigQuery), both reading from `datasets/`.

- [ ] **Step 2: Verify the tree matches reality**

Run: `ls infra/modules infra/envs/dev/01_data/schemas datasets`
Expected: listing matches the paths named in the README.

- [ ] **Step 3: Checkpoint (commit — user)**

Suggested message: `docs: document datasets/ unification and GCP BigQuery deployment`

---

## Self-Review

**Spec coverage:**
- §2/§3 unify datasets → Task 1. ✓
- §4 Terraform modules + 3 layers → Tasks 2–8. ✓
- §5 Terraform owns DDL, load inserts only → Tasks 7 (tables) + 10 Phase 6 (`bq load`). ✓
- §6 deploy.sh phases + idempotency → Task 10. ✓
- §7 local dual mode no regression → Task 11. ✓
- §8 improvements (remote state, JSON schemas, single data source) → Tasks 6/7 (backend), 5 (schemas), 1 (datasets/). ✓
- §10 acceptance criteria → Task 10 user-run verification + Task 11 Step 8. ✓
- §2 credit dictionary placement: default into `raw_credit_data` (per spec §2 default) → Task 7 `tbl_diccionario`. ✓

**Placeholder scan:** No "TBD/TODO/implement later". Two explicit verification NOTEs (credit CSV column order; dictionary header) are conditional checks with concrete fallback actions, not placeholders.

**Type/name consistency:** Dataset IDs (`raw_football_data`, `raw_credit_data`, `raw_telco_data`, `raw_paysim_data`), table IDs, and schema filenames are identical across Tasks 5, 7, 10, 11. Staged CSV basenames in Task 9 (`raw_matches.csv`, `raw_standings.csv`, `raw_loans.csv`, `diccionario_impago_credito.csv`, `raw_telco_customers.csv`, `raw_paysim_transactions.csv`) match the `LOADS` array in Task 10. Standings columns `y2000…y2016` consistent across Task 5 schema, Task 9 prep, Task 11 init.sql. `app_name` flows from deploy.sh tfvars → variables → bucket name; no hardcoded values.

**Open decision deferred to execution (low risk):** exact column order of `df_completo_cr.csv` vs `raw_loans.json` — flagged in Tasks 5 & 9 with a concrete `reindex` fallback.
