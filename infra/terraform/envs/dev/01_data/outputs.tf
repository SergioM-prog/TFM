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
    module.etl_job_telco.name
  ]
}
