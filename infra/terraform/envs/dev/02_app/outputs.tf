output "api_url" {
  description = "Public URL of the unified API Cloud Run service."
  value       = module.api_service.uri
}

output "frontend_url" {
  description = "Public URL of the frontend Cloud Run service."
  value       = module.frontend_service.uri
}

output "firebase_auth_domain" {
  description = "Firebase Auth domain used by the SPA."
  value       = "${var.project_id}.firebaseapp.com"
}

output "etl_jobs" {
  description = "Created Cloud Run Job names (ETL + inbound inference)."
  value = [
    module.etl_job_credit.name,
    module.etl_job_paysim.name,
    module.etl_job_telco.name,
    module.etl_job_inbound.name,
  ]
}
