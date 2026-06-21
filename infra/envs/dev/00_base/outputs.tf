output "data_bucket_name" {
  description = "Name of the ingestion bucket used to stage CSVs for BigQuery."
  value       = module.data_bucket.name
}
