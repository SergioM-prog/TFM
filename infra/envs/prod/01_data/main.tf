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
