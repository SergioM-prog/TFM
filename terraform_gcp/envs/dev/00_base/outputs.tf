output "raw_data_bucket_name" {
  description = "Name of the raw data bucket for staging CSVs."
  value       = module.raw_data_bucket.name
}

output "model_artifacts_bucket_name" {
  description = "Name of the model artifacts bucket."
  value       = module.model_artifacts_bucket.name
}