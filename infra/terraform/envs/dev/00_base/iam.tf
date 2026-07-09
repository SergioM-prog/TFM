# ---- ETL runtime identity ----

# Runtime service account used by the ETL Cloud Run jobs.
resource "google_service_account" "etl_runner" {
  project      = var.project_id
  account_id   = "etl-runner-${var.environment}"
  display_name = "ETL Cloud Run runtime SA (${var.environment})"

  depends_on = [google_project_service.enabled]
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

  depends_on = [google_project_service.enabled]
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

# Read the compiled pipeline template (vertex_pipelines/<dataset>/training_pipeline.yaml)
# when launching a retrain (POST /projects/{id}/retrain), AND write uploaded model
# artifacts to vertex_pipelines/<dataset>/uploaded/ when registering a pretrained
# model from the panel (POST /models/{id}/upload). objectAdmin covers read + write.
resource "google_storage_bucket_iam_member" "api_artifacts_admin" {
  bucket = module.model_artifacts_bucket.name
  role   = "roles/storage.objectAdmin"
  member = "serviceAccount:${google_service_account.api.email}"
}

# ---- Vertex training pipeline identity ----
# Dedicated SA the training pipeline runs as, so a fresh project does not depend
# on the default compute SA having project Editor. Granted exactly what the
# pipeline needs: read BigQuery, write artifacts to the model-artifacts bucket,
# and use Vertex AI (which includes uploading models to the registry).
resource "google_service_account" "training" {
  project      = var.project_id
  account_id   = "training-${var.environment}"
  display_name = "Vertex training pipeline SA (${var.environment})"

  depends_on = [google_project_service.enabled]
}

resource "google_project_iam_member" "training_aiplatform_user" {
  project = var.project_id
  role    = "roles/aiplatform.user"
  member  = "serviceAccount:${google_service_account.training.email}"
}

resource "google_project_iam_member" "training_bq_data_viewer" {
  project = var.project_id
  role    = "roles/bigquery.dataViewer"
  member  = "serviceAccount:${google_service_account.training.email}"
}

resource "google_project_iam_member" "training_bq_job_user" {
  project = var.project_id
  role    = "roles/bigquery.jobUser"
  member  = "serviceAccount:${google_service_account.training.email}"
}

resource "google_storage_bucket_iam_member" "training_artifacts_admin" {
  bucket = module.model_artifacts_bucket.name
  role   = "roles/storage.objectAdmin"
  member = "serviceAccount:${google_service_account.training.email}"
}
