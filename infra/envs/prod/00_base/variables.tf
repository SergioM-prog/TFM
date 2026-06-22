variable "project_id" {
  type        = string
  description = "GCP project ID (from the active gcloud profile)."
}

variable "region" {
  type        = string
  description = "Default region for regional resources."
}

variable "environment" {
  type        = string
  description = "Deployment environment (dev, prod)."
}

variable "app_name" {
  type        = string
  description = "Application/platform short name, used in resource names."
}
