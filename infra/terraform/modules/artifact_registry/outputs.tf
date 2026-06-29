output "repository_id" {
  description = "ID of the created Artifact Registry repository."
  value       = google_artifact_registry_repository.repo.repository_id
}

output "docker_repo_path" {
  description = "Docker repo path (LOCATION-docker.pkg.dev/PROJECT/REPO)."
  value       = "${var.location}-docker.pkg.dev/${var.project_id}/${google_artifact_registry_repository.repo.repository_id}"
}
