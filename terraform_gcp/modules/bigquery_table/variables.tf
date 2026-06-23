variable "project_id" {
  type        = string
  description = "GCP project ID that owns the dataset."
}

variable "dataset_id" {
  type        = string
  description = "BigQuery dataset ID (e.g. raw_telco_data)."
}

variable "table_id" {
  type        = string
  description = "BigQuery table ID."
}

variable "schema_file" {
  type        = string
  description = "Path to a BigQuery JSON schema file."
}

variable "description" {
  type        = string
  description = "Human-readable table description."
  default     = ""
}

variable "deletion_protection" {
  type        = bool
  description = "Block table deletion via Terraform."
  default     = true
}

variable "labels" {
  type        = map(string)
  description = "Labels applied to the table."
  default     = {}
}
