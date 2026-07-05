module "raw_data_bucket" {
  source        = "../../../modules/gcs"
  project_id    = var.project_id
  name          = "${var.project_id}-raw-data-bucket-${var.environment}"
  location      = var.region
  force_destroy = var.environment == "dev"

  # Allow the frontend to upload CSVs straight to GCS via signed resumable URLs.
  # Location must be exposed so the browser can read the resumable session URI.
  cors = [{
    origin          = ["*"]
    method          = ["GET", "HEAD", "PUT", "POST", "OPTIONS"]
    response_header = ["Content-Type", "x-goog-resumable", "Location", "Range", "ETag"]
    max_age_seconds = 3600
  }]

  depends_on = [google_project_service.enabled]
}

module "model_artifacts_bucket" {
  source        = "../../../modules/gcs"
  project_id    = var.project_id
  name          = "${var.project_id}-model-artifacts-bucket-${var.environment}"
  location      = var.region
  force_destroy = var.environment == "dev"

  depends_on = [google_project_service.enabled]
}
