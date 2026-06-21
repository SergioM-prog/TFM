module "data_bucket" {
  source = "../../../modules/gcs_bucket"

  project_id    = var.project_id
  name          = "${var.project_id}-${var.app_name}-data-${var.environment}"
  location      = var.region
  force_destroy = var.environment == "dev"
}
