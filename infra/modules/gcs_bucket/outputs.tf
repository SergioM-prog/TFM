output "name" {
  description = "Name of the created bucket."
  value       = google_storage_bucket.this.name
}

output "url" {
  description = "gs:// URL of the created bucket."
  value       = google_storage_bucket.this.url
}
