output "dataset_id" {
  description = "ID of the created dataset."
  value       = google_bigquery_dataset.bq_dataset.dataset_id
}
