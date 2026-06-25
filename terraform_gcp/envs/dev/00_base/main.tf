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
