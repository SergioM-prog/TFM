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

variable "cors" {
  description = "CORS rules for the bucket (needed for browser uploads via signed URLs)."
  type = list(object({
    origin          = list(string)
    method          = list(string)
    response_header = list(string)
    max_age_seconds = number
  }))
  default = []
}
