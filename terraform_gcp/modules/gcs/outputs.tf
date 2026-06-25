output "name" {
  description = "Name of the created bucket."
  value       = google_storage_bucket.gcs_bucket.name
}

output "url" {
  description = "gs:// URL of the created bucket."
  value       = google_storage_bucket.gcs_bucket.url
}
