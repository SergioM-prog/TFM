variable "project_id" {
  type        = string
  description = "GCP project ID (from the active gcloud profile)."
  default     = "tfm-ms-497614"
}

variable "region" {
  type        = string
  description = "Default region; also used as BigQuery dataset location."
  default     = "europe-west1"
}

variable "environment" {
  type        = string
  description = "Deployment environment (dev, prod)."
  default     = "dev"
}

variable "app_name" {
  type        = string
  description = "Application/platform short name, used in labels."
  default     = "tfm"
}

variable "bq_location" {
  type        = string
  description = "BigQuery datasets location (region or EU/US). Defaults to region."
  default     = "europe-west1"
}
