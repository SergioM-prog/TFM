variable "project_id" {
  type        = string
  description = "GCP project ID that owns the repository."
}

variable "location" {
  type        = string
  description = "Artifact Registry location (region)."
}

variable "repository_id" {
  type        = string
  description = "Repository ID (last path segment of the repo)."
}

variable "description" {
  type        = string
  description = "Human-readable repository description."
  default     = ""
}

variable "labels" {
  type        = map(string)
  description = "Labels applied to the repository."
  default     = {}
}
