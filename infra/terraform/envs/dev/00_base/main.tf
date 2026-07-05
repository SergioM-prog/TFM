module "raw_data_bucket" {
  source        = "../../../modules/gcs"
  project_id    = var.project_id
  name          = "${var.project_id}-raw-data-bucket-${var.environment}"
  location      = var.region
  force_destroy = var.environment == "dev"

  # Allow the frontend to upload CSVs straight to GCS via signed resumable URLs.
  # Location must be exposed so the browser can read the resumable session URI.
  cors = [{
    origin          = ["*"]
    method          = ["GET", "HEAD", "PUT", "POST", "OPTIONS"]
    response_header = ["Content-Type", "x-goog-resumable", "Location", "Range", "ETag"]
    max_age_seconds = 3600
  }]
}

module "model_artifacts_bucket" {
  source        = "../../../modules/gcs"
  project_id    = var.project_id
  name          = "${var.project_id}-model-artifacts-bucket-${var.environment}"
  location      = var.region
  force_destroy = var.environment == "dev"
}

# ---- ETL container image registry + runtime identity ----

module "etl_image_repo" {
  source        = "../../../modules/artifact_registry"
  project_id    = var.project_id
  location      = var.region
  repository_id = "tfm-iadata-etl-${var.environment}"
  description   = "ETL container images for Cloud Run jobs"
}

# Runtime service account used by the ETL Cloud Run jobs.
resource "google_service_account" "etl_runner" {
  project      = var.project_id
  account_id   = "etl-runner-${var.environment}"
  display_name = "ETL Cloud Run runtime SA (${var.environment})"
}

# Write to BigQuery tables and run load jobs.
resource "google_project_iam_member" "etl_bq_data_editor" {
  project = var.project_id
  role    = "roles/bigquery.dataEditor"
  member  = "serviceAccount:${google_service_account.etl_runner.email}"
}

resource "google_project_iam_member" "etl_bq_job_user" {
  project = var.project_id
  role    = "roles/bigquery.jobUser"
  member  = "serviceAccount:${google_service_account.etl_runner.email}"
}

# Read the source CSVs from the raw-data bucket (scoped to that bucket).
resource "google_storage_bucket_iam_member" "etl_raw_reader" {
  bucket = module.raw_data_bucket.name
  role   = "roles/storage.objectViewer"
  member = "serviceAccount:${google_service_account.etl_runner.email}"
}

# ---- Backend API runtime identity ----

# Runtime service account for the API Cloud Run service.
resource "google_service_account" "api" {
  project      = var.project_id
  account_id   = "api-${var.environment}"
  display_name = "Backend API Cloud Run service SA (${var.environment})"
}

# Sign GCS upload URLs keylessly: the SA mints its own signing tokens via the
# IAM signBlob API (Token Creator on itself), so no key file is needed.
resource "google_service_account_iam_member" "api_token_creator" {
  service_account_id = google_service_account.api.name
  role               = "roles/iam.serviceAccountTokenCreator"
  member             = "serviceAccount:${google_service_account.api.email}"
}

# Create/overwrite the uploaded objects in the raw bucket (the signed URLs the
# API issues are authorized with this SA's permissions).
resource "google_storage_bucket_iam_member" "api_raw_writer" {
  bucket = module.raw_data_bucket.name
  role   = "roles/storage.objectAdmin"
  member = "serviceAccount:${google_service_account.api.email}"
}

# ---- Serving stack (tfm-backend / tfm-frontend) runtime identities ----
# SAs dedicados de mínimo privilegio (sustituyen al SA de Compute por defecto).

# Backend privado: carga el champion de Vertex e infiere; lee drift de BigQuery.
resource "google_service_account" "tfm_backend" {
  project      = var.project_id
  account_id   = "tfm-backend-${var.environment}"
  display_name = "tfm-backend (modelo/drift) Cloud Run SA (${var.environment})"
}

# Leer el Model Registry y descargar los artefactos del champion.
resource "google_project_iam_member" "backend_aiplatform_user" {
  project = var.project_id
  role    = "roles/aiplatform.user"
  member  = "serviceAccount:${google_service_account.tfm_backend.email}"
}

# Ejecutar consultas de BigQuery (el dataViewer sobre ml_monitoring se concede
# en 01_data, scoped al dataset).
resource "google_project_iam_member" "backend_bq_job_user" {
  project = var.project_id
  role    = "roles/bigquery.jobUser"
  member  = "serviceAccount:${google_service_account.tfm_backend.email}"
}

# Descargar los artefactos del modelo desde GCS (bucket de artefactos/staging de
# Vertex). objectViewer a nivel de proyecto: cubre la ubicación real del champion.
resource "google_project_iam_member" "backend_storage_viewer" {
  project = var.project_id
  role    = "roles/storage.objectViewer"
  member  = "serviceAccount:${google_service_account.tfm_backend.email}"
}

# BFF público: solo necesita invocar el backend privado (binding en 01_data).
resource "google_service_account" "tfm_bff" {
  project      = var.project_id
  account_id   = "tfm-bff-${var.environment}"
  display_name = "tfm-frontend/BFF Cloud Run SA (${var.environment})"
}

# =============================================================================
# CI/CD — GitHub Actions deployer (Workload Identity Federation, keyless)
# El workflow .github/workflows/deploy.yml se autentica sin claves: impersona
# este SA vía OIDC de GitHub, restringido al repo javilopez0204/TFM-IA-DATA.
# =============================================================================

resource "google_service_account" "github_deployer" {
  project      = var.project_id
  account_id   = "github-deployer-${var.environment}"
  display_name = "GitHub Actions deployer (${var.environment})"
}

# Roles para construir imágenes y aplicar Terraform (dev: amplio pero acotado).
resource "google_project_iam_member" "deployer_roles" {
  for_each = toset([
    "roles/editor",                          # crear/actualizar la mayoría de recursos
    "roles/resourcemanager.projectIamAdmin", # bindings IAM a nivel de proyecto
    "roles/iam.serviceAccountAdmin",         # crear/gestionar Service Accounts
    "roles/iam.serviceAccountUser",          # actAs sobre los SAs de runtime (Cloud Run)
    "roles/run.admin",                       # Cloud Run (servicios/jobs + su IAM)
    "roles/artifactregistry.writer",         # push de imágenes
    "roles/cloudbuild.builds.editor",        # lanzar Cloud Build
    "roles/storage.admin",                   # estado de Terraform + buckets
  ])
  project = var.project_id
  role    = each.value
  member  = "serviceAccount:${google_service_account.github_deployer.email}"
}

resource "google_iam_workload_identity_pool" "github" {
  project                   = var.project_id
  workload_identity_pool_id = "github-pool-${var.environment}"
  display_name              = "GitHub Actions (${var.environment})"
}

resource "google_iam_workload_identity_pool_provider" "github" {
  project                            = var.project_id
  workload_identity_pool_id          = google_iam_workload_identity_pool.github.workload_identity_pool_id
  workload_identity_pool_provider_id = "github-provider"
  display_name                       = "GitHub OIDC"

  attribute_mapping = {
    "google.subject"       = "assertion.sub"
    "attribute.repository" = "assertion.repository"
  }
  # Solo tokens de ESTE repo pueden usar el proveedor.
  attribute_condition = "assertion.repository == 'javilopez0204/TFM-IA-DATA'"

  oidc {
    issuer_uri = "https://token.actions.githubusercontent.com"
  }
}

# Permite a las Actions del repo impersonar el SA deployer.
resource "google_service_account_iam_member" "deployer_wif" {
  service_account_id = google_service_account.github_deployer.name
  role               = "roles/iam.workloadIdentityUser"
  member             = "principalSet://iam.googleapis.com/${google_iam_workload_identity_pool.github.name}/attribute.repository/javilopez0204/TFM-IA-DATA"
}
