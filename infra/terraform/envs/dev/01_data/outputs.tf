output "datasets" {
  description = "Created BigQuery dataset IDs."
  value = [
    module.ds_football.dataset_id,
    module.ds_credit.dataset_id,
    module.ds_telco.dataset_id,
    module.ds_paysim.dataset_id,
    module.ml_monitoring.dataset_id
  ]
}

output "etl_jobs" {
  description = "Created ETL Cloud Run Job names."
  value = [
    module.etl_job_credit.name,
    module.etl_job_paysim.name,
    module.etl_job_telco.name,
    module.etl_job_inbound.name
  ]
}

output "frontend_url" {
  description = "Public URL of the frontend Cloud Run service."
  value       = module.frontend_service.uri
}

output "api_url" {
  description = "Public URL of the backend API Cloud Run service."
  value       = module.api_service.uri
}
