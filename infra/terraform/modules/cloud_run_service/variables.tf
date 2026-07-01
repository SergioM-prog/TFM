variable "project_id" {
  type        = string
  description = "GCP project ID that owns the service."
}

variable "location" {
  type        = string
  description = "Cloud Run location (region)."
}

variable "name" {
  type        = string
  description = "Cloud Run Service name."
}

variable "image" {
  type        = string
  description = "Container image URI (incl. tag) the service runs."
}

variable "container_port" {
  type        = number
  description = "Port the container listens on."
  default     = 8080
}

variable "cpu" {
  type        = string
  description = "CPU limit (e.g. \"1\")."
  default     = "1"
}

variable "memory" {
  type        = string
  description = "Memory limit (e.g. \"512Mi\")."
  default     = "512Mi"
}

variable "env" {
  type        = map(string)
  description = "Environment variables passed to the container."
  default     = {}
}

variable "service_account" {
  type        = string
  description = "Runtime service account email (empty = Cloud Run default SA)."
  default     = ""
}

variable "min_instances" {
  type        = number
  description = "Minimum instances (0 = scale to zero)."
  default     = 0
}

variable "max_instances" {
  type        = number
  description = "Maximum instances."
  default     = 2
}

variable "allow_unauthenticated" {
  type        = bool
  description = "Grant allUsers run.invoker (public access)."
  default     = false
}

variable "deletion_protection" {
  type        = bool
  description = "Block service deletion via Terraform."
  default     = false
}

variable "labels" {
  type        = map(string)
  description = "Labels applied to the service."
  default     = {}
}
