variable "project_id" {
  type        = string
  description = "GCP project ID that owns the job."
}

variable "location" {
  type        = string
  description = "Cloud Run location (region)."
}

variable "name" {
  type        = string
  description = "Cloud Run Job name."
}

variable "image" {
  type        = string
  description = "Container image URI (incl. tag) the job runs."
}

variable "args" {
  type        = list(string)
  description = "Container args (e.g. [\"--dataset\", \"credit\"])."
  default     = []
}

variable "service_account" {
  type        = string
  description = "Runtime service account email."
}

variable "cpu" {
  type        = string
  description = "CPU limit (e.g. \"1\", \"4\")."
  default     = "1"
}

variable "memory" {
  type        = string
  description = "Memory limit (e.g. \"512Mi\", \"16Gi\")."
  default     = "512Mi"
}

variable "timeout" {
  type        = string
  description = "Per-task timeout; the job is killed if exceeded (e.g. \"600s\")."
  default     = "600s"
}

variable "max_retries" {
  type        = number
  description = "Max retries per task on failure."
  default     = 0
}

variable "env" {
  type        = map(string)
  description = "Environment variables passed to the container."
  default     = {}
}

variable "deletion_protection" {
  type        = bool
  description = "Block job deletion via Terraform."
  default     = false
}

variable "labels" {
  type        = map(string)
  description = "Labels applied to the job."
  default     = {}
}
