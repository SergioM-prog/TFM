# ---- ETL Cloud Run Jobs (one image, one job per dataset) ----
# Ordering against the BigQuery tables (01_data) is guaranteed by deploy.sh,
# which applies 01_data before 02_app; no cross-layer depends_on is needed.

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
}
