# SA de la pipeline de entrenamiento de Vertex. Reconciliado a código (existía en
# el estado desplegado pero no estaba versionado). Mínimo privilegio para entrenar
# y registrar modelos + leer datos y escribir artefactos.
resource "google_service_account" "training" {
  project      = var.project_id
  account_id   = "training-${var.environment}"
  display_name = "Vertex training pipeline SA (${var.environment})"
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
