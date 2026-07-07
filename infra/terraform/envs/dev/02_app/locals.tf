locals {
  is_dev       = var.environment == "dev"
  common_label = { app = var.app_name, env = var.environment, layer = "app" }

  # Deterministic references to resources owned by 00_base / 01_data (kept as
  # strings so the app layer stays decoupled from the other layers' state).
  raw_bucket_name     = "${var.project_id}-raw-data-bucket-${var.environment}"
  etl_runner_sa_email = "etl-runner-${var.environment}@${var.project_id}.iam.gserviceaccount.com"
  api_sa_email        = "api-${var.environment}@${var.project_id}.iam.gserviceaccount.com"
  training_sa_email   = "training-${var.environment}@${var.project_id}.iam.gserviceaccount.com"

  inbound_dataset   = "inbound_data"
  inbound_table     = "inbound"
  predictions_table = "predictions"

  # App users + per-model permissions (admin panel), owned by 01_data.
  app_dataset = "app_data"
}
