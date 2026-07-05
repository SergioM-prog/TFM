# ---- ETL container image registry ----

module "etl_image_repo" {
  source        = "../../../modules/artifact_registry"
  project_id    = var.project_id
  location      = var.region
  repository_id = "tfm-iadata-etl-${var.environment}"
  description   = "ETL container images for Cloud Run jobs"

  depends_on = [google_project_service.enabled]
}
