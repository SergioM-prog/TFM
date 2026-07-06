# Inbound ingest + inference job: same ETL image, mode --dataset inbound. The
# model id and the uploaded object's URI are injected per execution by the API
# as env overrides (INBOUND_MODEL_ID / INBOUND_SOURCE_URI / INBOUND_BATCH_ID).
# After landing the model-ready rows in inbound_data.inbound, the job loads the
# champion and writes scored rows to inbound_data.predictions. Sized for the
# largest hold-out split (credit).
module "etl_job_inbound" {
  source              = "../../../modules/cloud_run_job"
  project_id          = var.project_id
  location            = var.region
  name                = "etl-inbound-${var.environment}"
  image               = var.image_uri
  args                = ["--dataset", "inbound"]
  service_account     = local.etl_runner_sa_email
  cpu                 = "2"
  memory              = "8Gi"
  timeout             = "600s"
  deletion_protection = !local.is_dev
  labels              = local.common_label
  env = {
    GCP_PROJECT_ID       = var.project_id
    GCP_REGION           = var.region
    GCS_BUCKET           = local.raw_bucket_name
    BQ_DATASET_ID        = local.inbound_dataset
    BQ_TABLE_ID          = local.inbound_table
    BQ_PREDICTIONS_TABLE = local.predictions_table
    MODEL_DISPLAY_NAME   = "impago-credito-lgbm"
  }
}

# The inbound job now also runs inference: it must read the champion artifacts
# from Vertex AI / the model-artifacts bucket. BigQuery write access is already
# granted to etl-runner in 00_base (roles/bigquery.dataEditor + jobUser).
resource "google_project_iam_member" "etl_vertex_user" {
  project = var.project_id
  role    = "roles/aiplatform.user"
  member  = "serviceAccount:${local.etl_runner_sa_email}"
}

resource "google_storage_bucket_iam_member" "etl_model_reader" {
  bucket = "${var.project_id}-model-artifacts-bucket-${var.environment}"
  role   = "roles/storage.objectViewer"
  member = "serviceAccount:${local.etl_runner_sa_email}"
}
