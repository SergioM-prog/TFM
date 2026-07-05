output "datasets" {
  description = "Created BigQuery dataset IDs."
  value = [
    module.ds_football.dataset_id,
    module.ds_credit.dataset_id,
    module.ds_telco.dataset_id,
    module.ds_paysim.dataset_id,
  ]
}

output "tfm_frontend_url" {
  description = "Public URL of the BFF/frontend (real model+drift stack)."
  value       = module.bff_service.uri
}

output "tfm_backend_url" {
  description = "URL of the private backend (model+drift)."
  value       = module.backend_service.uri
}
