# ---- Unified API Cloud Run Service (public; JWT-protected in the app) ----

module "api_service" {
  source                = "../../../modules/cloud_run_service"
  project_id            = var.project_id
  location              = var.region
  name                  = "api-${var.environment}"
  image                 = var.api_image_uri
  container_port        = 8080
  cpu                   = "1"
  memory                = "512Mi"
  min_instances         = 0
  max_instances         = 2
  allow_unauthenticated = true
  service_account       = local.api_sa_email
  deletion_protection   = !local.is_dev
  labels                = local.common_label
  env = {
    GCP_PROJECT_ID           = var.project_id
    GCP_REGION               = var.region
    RAW_BUCKET               = local.raw_bucket_name
    INBOUND_PREFIX           = "inbound"
    INBOUND_JOB_NAME         = module.etl_job_inbound.name
    ALLOWED_MODELS           = "credit,telco,paysim"
    ALLOWED_ORIGINS          = "*"
    SIGNER_SERVICE_ACCOUNT   = local.api_sa_email
    MAX_UPLOAD_MB            = "2048"
    BQ_INBOUND_DATASET       = local.inbound_dataset
    BQ_INBOUND_TABLE         = local.inbound_table
    BQ_PREDICTIONS_TABLE     = local.predictions_table
    FIREBASE_PROJECT_ID      = var.project_id
    TRAINING_SERVICE_ACCOUNT = local.training_sa_email
    # User management (admin panel): permission store + Firebase invite email.
    ENV                   = var.environment
    BQ_APP_DATASET        = local.app_dataset
    FIREBASE_API_KEY      = data.google_firebase_web_app_config.panel.api_key
    ADMIN_BOOTSTRAP_EMAIL = var.admin_bootstrap_email
  }
}

# Let the API submit training pipelines that run as the dedicated training SA
# (the /models/{id}/retrain endpoint), which requires actAs on that SA.
resource "google_service_account_iam_member" "api_actas_training" {
  service_account_id = "projects/${var.project_id}/serviceAccounts/${local.training_sa_email}"
  role               = "roles/iam.serviceAccountUser"
  member             = "serviceAccount:${local.api_sa_email}"
}

# Let the API run the inbound job with env overrides (run.jobs.runWithOverrides).
resource "google_cloud_run_v2_job_iam_member" "api_run_inbound" {
  project  = var.project_id
  location = var.region
  name     = module.etl_job_inbound.name
  role     = "roles/run.developer"
  member   = "serviceAccount:${local.api_sa_email}"
}

# Let the API read the inbound/predictions data back for the inference-history
# view: jobUser to run queries (project level) + dataViewer scoped to the dataset.
resource "google_project_iam_member" "api_bq_job_user" {
  project = var.project_id
  role    = "roles/bigquery.jobUser"
  member  = "serviceAccount:${local.api_sa_email}"
}

resource "google_bigquery_dataset_iam_member" "api_inbound_viewer" {
  project    = var.project_id
  dataset_id = local.inbound_dataset
  role       = "roles/bigquery.dataViewer"
  member     = "serviceAccount:${local.api_sa_email}"
}

# The API also writes soft-delete markers, but only to the inbound_archived
# table. Grant write at table scope (not the whole dataset) for least privilege.
resource "google_bigquery_table_iam_member" "api_archived_editor" {
  project    = var.project_id
  dataset_id = local.inbound_dataset
  table_id   = "inbound_archived"
  role       = "roles/bigquery.dataEditor"
  member     = "serviceAccount:${local.api_sa_email}"
}

# The observability endpoints (/projects/* and /models/{id}/drift) read the
# monitoring tables (data_drift, model_performance, training_runs).
resource "google_bigquery_dataset_iam_member" "api_monitoring_viewer" {
  project    = var.project_id
  dataset_id = "ml_monitoring"
  role       = "roles/bigquery.dataViewer"
  member     = "serviceAccount:${local.api_sa_email}"
}

# The Datasets tab (/projects/{id}/dataset) reads the model-ready tables of each
# project (schema, row count, null %). Grant dataViewer on those datasets. The
# *_ml datasets are created outside terraform (bootstrap_ml_datasets.py); the
# member grant works regardless of who manages the dataset.
resource "google_bigquery_dataset_iam_member" "api_modelready_viewer" {
  for_each   = toset(["credit_data", "telco_ml", "paysim_ml"])
  project    = var.project_id
  dataset_id = each.value
  role       = "roles/bigquery.dataViewer"
  member     = "serviceAccount:${local.api_sa_email}"
}

# Launching a retrain (POST /projects/{id}/retrain) creates a Vertex AI
# PipelineJob, which requires aiplatform.user in addition to actAs training SA.
resource "google_project_iam_member" "api_aiplatform_user" {
  project = var.project_id
  role    = "roles/aiplatform.user"
  member  = "serviceAccount:${local.api_sa_email}"
}

# The training pipeline logs each run to ml_monitoring.training_runs.
resource "google_bigquery_dataset_iam_member" "training_monitoring_writer" {
  project    = var.project_id
  dataset_id = "ml_monitoring"
  role       = "roles/bigquery.dataEditor"
  member     = "serviceAccount:${local.training_sa_email}"
}

# ---- Admin panel: user management + per-model permissions ----

# The API reads and writes users/permissions across the whole app_data dataset.
# (also holds the runtime `projects` registry table, created on first use.)
resource "google_bigquery_dataset_iam_member" "api_app_editor" {
  project    = var.project_id
  dataset_id = local.app_dataset
  role       = "roles/bigquery.dataEditor"
  member     = "serviceAccount:${local.api_sa_email}"
}

# User-created projects (POST /projects): the API loads uploaded CSVs into
# custom_data.<slug> and the Datasets tab reads them back. dataEditor = read + write.
# The training SA already has project-level dataViewer, so it can read these to train.
resource "google_bigquery_dataset_iam_member" "api_custom_editor" {
  project    = var.project_id
  dataset_id = "custom_data"
  role       = "roles/bigquery.dataEditor"
  member     = "serviceAccount:${local.api_sa_email}"
}

# Let the API create Firebase identities for new users (Admin SDK). Sending the
# invite email uses the Web API key (env), not IAM.
resource "google_project_iam_member" "api_firebaseauth_admin" {
  project = var.project_id
  role    = "roles/firebaseauth.admin"
  member  = "serviceAccount:${local.api_sa_email}"
}
