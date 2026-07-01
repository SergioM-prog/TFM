output "raw_data_bucket_name" {
  description = "Name of the raw data bucket for staging CSVs."
  value       = module.raw_data_bucket.name
}

output "model_artifacts_bucket_name" {
  description = "Name of the model artifacts bucket."
  value       = module.model_artifacts_bucket.name
}

output "etl_image_repo_path" {
  description = "Artifact Registry docker repo path for ETL images."
  value       = module.etl_image_repo.docker_repo_path
}

output "etl_runner_sa_email" {
  description = "Email of the ETL Cloud Run runtime service account."
  value       = google_service_account.etl_runner.email
}

output "api_sa_email" {
  description = "Email of the backend API Cloud Run runtime service account."
  value       = google_service_account.api.email
}