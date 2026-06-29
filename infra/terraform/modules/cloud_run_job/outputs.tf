output "name" {
  description = "Name of the created Cloud Run Job."
  value       = google_cloud_run_v2_job.job.name
}

output "id" {
  description = "Fully-qualified ID of the created Cloud Run Job."
  value       = google_cloud_run_v2_job.job.id
}
