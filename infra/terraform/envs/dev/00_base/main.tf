module "raw_data_bucket" {
  source = "../../../modules/gcs"
  project_id    = var.project_id
  name          = "${var.project_id}-raw-data-bucket-${var.environment}"
  location      = var.region
  force_destroy = var.environment == "dev"
}

module "model_artifacts_bucket" {
  source = "../../../modules/gcs"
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
