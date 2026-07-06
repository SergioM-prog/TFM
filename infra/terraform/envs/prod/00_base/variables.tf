variable "project_id" {
  type        = string
  description = "GCP project ID (from the active gcloud profile)."
  default     = "tfm-ms-497614"
}

variable "region" {
  type        = string
  description = "Default region for regional resources."
  default     = "europe-west1"
}

variable "environment" {
  type        = string
  description = "Deployment environment (dev, prod)."
  default     = "dev"
}
