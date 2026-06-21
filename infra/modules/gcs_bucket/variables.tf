variable "project_id" {
  type        = string
  description = "GCP project ID that owns the bucket."
}

variable "name" {
  type        = string
  description = "Globally-unique bucket name."
}

variable "location" {
  type        = string
  description = "Bucket location (region or multi-region)."
}

variable "force_destroy" {
  type        = bool
  description = "Allow deleting a non-empty bucket on destroy."
  default     = false
}
