variable "project_id" {
  type        = string
  description = "GCP project ID (from the active gcloud profile)."
}

variable "region" {
  type        = string
  description = "Default region; also used as BigQuery dataset location."
}

variable "environment" {
  type        = string
  description = "Deployment environment (dev, prod)."
}

variable "app_name" {
  type        = string
  description = "Application/platform short name, used in labels."
}

variable "bq_location" {
  type        = string
  description = "BigQuery datasets location (region or EU/US). Defaults to region."
  default     = ""
}
