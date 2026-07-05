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

output "tfm_backend_sa_email" {
  description = "Email of the tfm-backend (model/drift) runtime service account."
  value       = google_service_account.tfm_backend.email
}

output "tfm_bff_sa_email" {
  description = "Email of the tfm-frontend/BFF runtime service account."
  value       = google_service_account.tfm_bff.email
}
output "github_wif_provider" {
  description = "Nombre del provider WIF para el input workload_identity_provider del workflow."
  value       = google_iam_workload_identity_pool_provider.github.name
}

output "github_deployer_sa_email" {
  description = "Email del SA que impersona GitHub Actions."
  value       = google_service_account.github_deployer.email
}
