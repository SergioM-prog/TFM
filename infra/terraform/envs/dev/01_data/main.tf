locals {
  bq_location  = var.bq_location != "" ? var.bq_location : var.region
  is_dev       = var.environment == "dev"
  common_label = { app = var.app_name, env = var.environment, layer = "data" }

  # Deterministic references to 00_base resources (keeps layers decoupled).
  raw_bucket_name     = "${var.project_id}-raw-data-bucket-${var.environment}"
  etl_runner_sa_email = "etl-runner-${var.environment}@${var.project_id}.iam.gserviceaccount.com"
  api_sa_email        = "api-${var.environment}@${var.project_id}.iam.gserviceaccount.com"
}

# ---- Datasets (one per theme) ----

module "ds_football" {
  source                     = "../../../modules/bigquery_dataset"
  project_id                 = var.project_id
  dataset_id                 = "football_data"
  location                   = local.bq_location
  description                = "Premier League football data"
  delete_contents_on_destroy = local.is_dev
  labels                     = local.common_label
}

module "ds_credit" {
  source                     = "../../../modules/bigquery_dataset"
  project_id                 = var.project_id
  dataset_id                 = "credit_data"
  location                   = local.bq_location
  description                = "Credit-default data"
  delete_contents_on_destroy = local.is_dev
  labels                     = local.common_label
}

module "ds_telco" {
  source                     = "../../../modules/bigquery_dataset"
  project_id                 = var.project_id
  dataset_id                 = "telco_data"
  location                   = local.bq_location
  description                = "Telco churn data"
  delete_contents_on_destroy = local.is_dev
  labels                     = local.common_label
}

module "ds_paysim" {
  source                     = "../../../modules/bigquery_dataset"
  project_id                 = var.project_id
  dataset_id                 = "paysim_data"
  location                   = local.bq_location
  description                = "PaySim fraud data"
  delete_contents_on_destroy = local.is_dev
  labels                     = local.common_label
}

module "ml_monitoring" {
  source                     = "../../../modules/bigquery_dataset"
  project_id                 = var.project_id
  dataset_id                 = "ml_monitoring"
  location                   = local.bq_location
  description                = "ML monitoring data"
  delete_contents_on_destroy = local.is_dev
  labels                     = local.common_label
}

# Inbound data uploaded from the frontend for batch inference. A single generic
# table serves every model: the rows land model-ready (same ETL transformations
# as ingestion, target column excluded) with the raw payload stored as JSON.
module "ds_inbound" {
  source                     = "../../../modules/bigquery_dataset"
  project_id                 = var.project_id
  dataset_id                 = "inbound_data"
  location                   = local.bq_location
  description                = "Data uploaded from the frontend for batch inference"
  delete_contents_on_destroy = local.is_dev
  labels                     = local.common_label
}

# ---- Tables ----

module "tbl_matches" {
  source              = "../../../modules/bigquery_table"
  project_id          = var.project_id
  dataset_id          = module.ds_football.dataset_id
  table_id            = "matches"
  schema_file         = "matches.json"
  deletion_protection = !local.is_dev
  labels              = local.common_label
}

module "tbl_loans" {
  source              = "../../../modules/bigquery_table"
  project_id          = var.project_id
  dataset_id          = module.ds_credit.dataset_id
  table_id            = "loans"
  schema_file         = "loans.json"
  deletion_protection = !local.is_dev
  labels              = local.common_label
}

module "tbl_telco" {
  source              = "../../../modules/bigquery_table"
  project_id          = var.project_id
  dataset_id          = module.ds_telco.dataset_id
  table_id            = "telco_customers"
  schema_file         = "telco_customers.json"
  deletion_protection = !local.is_dev
  labels              = local.common_label
}

module "tbl_paysim" {
  source              = "../../../modules/bigquery_table"
  project_id          = var.project_id
  dataset_id          = module.ds_paysim.dataset_id
  table_id            = "paysim_transactions"
  schema_file         = "paysim_transactions.json"
  deletion_protection = !local.is_dev
  labels              = local.common_label
}

module "tbl_model_performance" {
  source              = "../../../modules/bigquery_table"
  project_id          = var.project_id
  dataset_id          = module.ml_monitoring.dataset_id
  table_id            = "model_performance"
  schema_file         = "model_performance.json"
  deletion_protection = !local.is_dev
  labels              = local.common_label
}

module "tbl_data_drift" {
  source              = "../../../modules/bigquery_table"
  project_id          = var.project_id
  dataset_id          = module.ml_monitoring.dataset_id
  table_id            = "data_drift"
  schema_file         = "data_drift.json"
  deletion_protection = !local.is_dev
  labels              = local.common_label
}

module "tbl_inbound" {
  source              = "../../../modules/bigquery_table"
  project_id          = var.project_id
  dataset_id          = module.ds_inbound.dataset_id
  table_id            = "inbound"
  schema_file         = "inbound.json"
  deletion_protection = !local.is_dev
  labels              = local.common_label
}

# ---- ETL Cloud Run Jobs (one image, one job per dataset) ----

module "etl_job_credit" {
  source              = "../../../modules/cloud_run_job"
  project_id          = var.project_id
  location            = var.region
  name                = "etl-credit-${var.environment}"
  image               = var.image_uri
  args                = ["--dataset", "credit"]
  service_account     = local.etl_runner_sa_email
  cpu                 = "4"
  memory              = "16Gi"
  timeout             = "600s"
  deletion_protection = !local.is_dev
  labels              = local.common_label
  env = {
    GCP_PROJECT_ID = var.project_id
    GCS_BUCKET     = local.raw_bucket_name
    BQ_DATASET_ID  = "credit_data"
    BQ_TABLE_ID    = "loans"
  }
  depends_on = [module.tbl_loans]
}

module "etl_job_paysim" {
  source              = "../../../modules/cloud_run_job"
  project_id          = var.project_id
  location            = var.region
  name                = "etl-paysim-${var.environment}"
  image               = var.image_uri
  args                = ["--dataset", "paysim"]
  service_account     = local.etl_runner_sa_email
  cpu                 = "2"
  memory              = "4Gi"
  timeout             = "300s"
  deletion_protection = !local.is_dev
  labels              = local.common_label
  env = {
    GCP_PROJECT_ID = var.project_id
    GCS_BUCKET     = local.raw_bucket_name
    BQ_DATASET_ID  = "paysim_data"
    BQ_TABLE_ID    = "paysim_transactions"
  }
  depends_on = [module.tbl_paysim]
}

module "etl_job_telco" {
  source              = "../../../modules/cloud_run_job"
  project_id          = var.project_id
  location            = var.region
  name                = "etl-telco-${var.environment}"
  image               = var.image_uri
  args                = ["--dataset", "telco"]
  service_account     = local.etl_runner_sa_email
  cpu                 = "1"
  memory              = "1Gi"
  timeout             = "180s"
  deletion_protection = !local.is_dev
  labels              = local.common_label
  env = {
    GCP_PROJECT_ID = var.project_id
    GCS_BUCKET     = local.raw_bucket_name
    BQ_DATASET_ID  = "telco_data"
    BQ_TABLE_ID    = "telco_customers"
  }
  depends_on = [module.tbl_telco]
}

# Inbound inference job: same image, mode --dataset inbound. The model id and
# the uploaded object's URI are injected per execution by the API as env
# overrides (INBOUND_MODEL_ID / INBOUND_SOURCE_URI), so the static env only
# sets the BigQuery target. Sized for the largest hold-out split (credit).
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
    GCP_PROJECT_ID = var.project_id
    GCS_BUCKET     = local.raw_bucket_name
    BQ_DATASET_ID  = "inbound_data"
    BQ_TABLE_ID    = "inbound"
  }
  depends_on = [module.tbl_inbound]
}

# ---- Backend API Cloud Run Service ----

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
    GCP_PROJECT_ID         = var.project_id
    GCP_REGION             = var.region
    RAW_BUCKET             = local.raw_bucket_name
    INBOUND_PREFIX         = "inbound"
    INBOUND_JOB_NAME       = module.etl_job_inbound.name
    ALLOWED_MODELS         = "credit,telco,paysim"
    ALLOWED_ORIGINS        = "*"
    SIGNER_SERVICE_ACCOUNT = local.api_sa_email
    MAX_UPLOAD_MB          = "2048"
    BQ_INBOUND_DATASET     = module.ds_inbound.dataset_id
    BQ_INBOUND_TABLE       = module.tbl_inbound.table_id
  }
}

# Let the API run the inbound job with env overrides (run.jobs.runWithOverrides).
resource "google_cloud_run_v2_job_iam_member" "api_run_inbound" {
  project  = var.project_id
  location = var.region
  name     = module.etl_job_inbound.name
  role     = "roles/run.developer"
  member   = "serviceAccount:${local.api_sa_email}"
}

# Let the API read the inbound data back for the inference-history view:
# jobUser to run queries (project level) + dataViewer scoped to the dataset.
resource "google_project_iam_member" "api_bq_job_user" {
  project = var.project_id
  role    = "roles/bigquery.jobUser"
  member  = "serviceAccount:${local.api_sa_email}"
}

resource "google_bigquery_dataset_iam_member" "api_inbound_viewer" {
  project    = var.project_id
  dataset_id = module.ds_inbound.dataset_id
  role       = "roles/bigquery.dataViewer"
  member     = "serviceAccount:${local.api_sa_email}"
}

# ---- Eventarc: GCS upload -> API /events ----

data "google_project" "current" {
  project_id = var.project_id
}

# Cloud Storage events are delivered through Pub/Sub: the GCS service agent must
# be allowed to publish.
resource "google_project_iam_member" "gcs_pubsub_publisher" {
  project = var.project_id
  role    = "roles/pubsub.publisher"
  member  = "serviceAccount:service-${data.google_project.current.number}@gs-project-accounts.iam.gserviceaccount.com"
}

# Identity Eventarc uses to deliver events and invoke the API service.
resource "google_project_iam_member" "api_event_receiver" {
  project = var.project_id
  role    = "roles/eventarc.eventReceiver"
  member  = "serviceAccount:${local.api_sa_email}"
}

resource "google_cloud_run_v2_service_iam_member" "api_eventarc_invoker" {
  project  = var.project_id
  location = var.region
  name     = module.api_service.name
  role     = "roles/run.invoker"
  member   = "serviceAccount:${local.api_sa_email}"
}

# Fire the API's /events endpoint whenever an object is finalized in the raw
# bucket. The prefix (inbound/<model>/) is filtered inside the handler, since
# storage triggers only filter by bucket.
resource "google_eventarc_trigger" "inbound_upload" {
  name     = "inbound-upload-${var.environment}"
  project  = var.project_id
  location = var.region
  labels   = local.common_label

  matching_criteria {
    attribute = "type"
    value     = "google.cloud.storage.object.v1.finalized"
  }
  matching_criteria {
    attribute = "bucket"
    value     = local.raw_bucket_name
  }

  destination {
    cloud_run_service {
      service = module.api_service.name
      region  = var.region
      path    = "/events"
    }
  }

  service_account = local.api_sa_email

  depends_on = [
    google_project_iam_member.gcs_pubsub_publisher,
    google_project_iam_member.api_event_receiver,
    google_cloud_run_v2_service_iam_member.api_eventarc_invoker,
  ]
}

# ---- Frontend Cloud Run Service (public; mock data for now) ----

module "frontend_service" {
  source                = "../../../modules/cloud_run_service"
  project_id            = var.project_id
  location              = var.region
  name                  = "frontend-${var.environment}"
  image                 = var.frontend_image_uri
  container_port        = 80
  cpu                   = "1"
  memory                = "512Mi"
  min_instances         = 0
  max_instances         = 2
  allow_unauthenticated = true
  deletion_protection   = !local.is_dev
  labels                = local.common_label
  # Injected into env-config.js at container startup so the SPA calls the API.
  env = {
    API_BASE_URL = module.api_service.uri
  }
}
