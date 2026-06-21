variable "project_id" {
  type        = string
  description = "GCP project ID that owns the dataset."
}

variable "dataset_id" {
  type        = string
  description = "BigQuery dataset ID (e.g. raw_telco_data)."
}

variable "location" {
  type        = string
  description = "BigQuery dataset location (region or EU/US)."
}

variable "description" {
  type        = string
  description = "Human-readable dataset description."
  default     = ""
}

variable "delete_contents_on_destroy" {
  type        = bool
  description = "Delete tables when the dataset is destroyed."
  default     = false
}

variable "labels" {
  type        = map(string)
  description = "Labels applied to the dataset."
  default     = {}
}
