variable "project_id" {
  type        = string
  description = "GCP project ID (from the active gcloud profile)."
  default     = "tfm-ms-497614"
}

variable "region" {
  type        = string
  description = "Default region for Cloud Run services and jobs."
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

variable "image_uri" {
  type        = string
  description = "Full ETL container image URI (incl. tag), built and pushed by deploy.sh."
}

variable "api_image_uri" {
  type        = string
  description = "Full API container image URI (incl. tag), built and pushed by deploy.sh."
}

variable "frontend_image_uri" {
  type        = string
  description = "Full frontend container image URI (incl. tag), built and pushed by deploy.sh."
}

variable "google_signin_client_id" {
  type        = string
  description = "OAuth client id for Google sign-in. Empty disables the Google IdP."
  default     = ""
}

variable "google_signin_client_secret" {
  type        = string
  description = "OAuth client secret for Google sign-in."
  default     = ""
  sensitive   = true
}

variable "admin_bootstrap_email" {
  type        = string
  description = "Email seeded as the first administrator on deploy (dev bootstrap). Empty disables it."
  default     = ""
}
