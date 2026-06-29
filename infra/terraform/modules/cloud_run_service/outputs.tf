output "name" {
  description = "Name of the created Cloud Run Service."
  value       = google_cloud_run_v2_service.service.name
}

output "uri" {
  description = "Public URL of the Cloud Run Service."
  value       = google_cloud_run_v2_service.service.uri
}
