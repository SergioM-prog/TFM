locals {
  bq_location  = var.bq_location != "" ? var.bq_location : var.region
  is_dev       = var.environment == "dev"
  common_label = { app = var.app_name, env = var.environment, layer = "data" }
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

# Application data: managed users and their per-model permissions (admin panel).
module "ds_app" {
  source                     = "../../../modules/bigquery_dataset"
  project_id                 = var.project_id
  dataset_id                 = "app_data"
  location                   = local.bq_location
  description                = "App users and per-model permissions (admin panel)"
  delete_contents_on_destroy = local.is_dev
  labels                     = local.common_label
}

# Model-ready tables of user-created projects (POST /projects). One table per
# project; the API loads the uploaded CSV here and the training pipeline reads it.
module "ds_custom" {
  source                     = "../../../modules/bigquery_dataset"
  project_id                 = var.project_id
  dataset_id                 = "custom_data"
  location                   = local.bq_location
  description                = "Model-ready datasets of user-created projects"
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

# Training-run history written by the training pipeline (log_training_run).
# The frontend lists per-project experiments from this table.
module "tbl_training_runs" {
  source              = "../../../modules/bigquery_table"
  project_id          = var.project_id
  dataset_id          = module.ml_monitoring.dataset_id
  table_id            = "training_runs"
  schema_file         = "training_runs.json"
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

# Batch-inference results written by the inbound Cloud Run Job. One row per
# scored input row, keyed by the upload batch id.
module "tbl_predictions" {
  source              = "../../../modules/bigquery_table"
  project_id          = var.project_id
  dataset_id          = module.ds_inbound.dataset_id
  table_id            = "predictions"
  schema_file         = "predictions.json"
  deletion_protection = !local.is_dev
  labels              = local.common_label
}

# Soft-delete markers: batch ids the user archived from the inference history.
# The inbound/predictions rows are preserved; the history query filters these out.
module "tbl_inbound_archived" {
  source              = "../../../modules/bigquery_table"
  project_id          = var.project_id
  dataset_id          = module.ds_inbound.dataset_id
  table_id            = "inbound_archived"
  schema_file         = "inbound_archived.json"
  deletion_protection = !local.is_dev
  labels              = local.common_label
}

# Managed users of the app (identity + admin flag).
module "tbl_app_users" {
  source              = "../../../modules/bigquery_table"
  project_id          = var.project_id
  dataset_id          = module.ds_app.dataset_id
  table_id            = "app_users"
  schema_file         = "app_users.json"
  deletion_protection = !local.is_dev
  labels              = local.common_label
}

# Per-user, per-model permissions (view inferences / run new inferences).
module "tbl_user_model_permissions" {
  source              = "../../../modules/bigquery_table"
  project_id          = var.project_id
  dataset_id          = module.ds_app.dataset_id
  table_id            = "user_model_permissions"
  schema_file         = "user_model_permissions.json"
  deletion_protection = !local.is_dev
  labels              = local.common_label
}
