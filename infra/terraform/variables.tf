variable "app_name" {
  description = "Base name for the VM, network, registry, secret and service accounts."
  type        = string
  default     = "hot-water-bot"
}

variable "billing_account" {
  description = "Billing account ID (XXXXXX-XXXXXX-XXXXXX) for the budget alert. Empty skips the budget."
  type        = string
  default     = ""
}

variable "budget_amount" {
  description = "Monthly budget alert amount, in the billing account's own currency."
  type        = number
  default     = 1
}

variable "deploy_branch" {
  description = "Only GitHub Actions workflows running on this branch can deploy."
  type        = string
  default     = "master"
}

variable "enable_external_ipv4" {
  description = "Attach an external IPv4 address (about $3.65/month). false keeps the VM IPv6-only, which is free."
  type        = bool
  default     = false
}

variable "github_repo" {
  description = "GitHub repository (owner/repo) allowed to deploy through Workload Identity Federation."
  type        = string

  validation {
    condition     = can(regex("^[^/]+/[^/]+$", var.github_repo))
    error_message = "Use the owner/repo form."
  }
}

variable "project_id" {
  description = "Existing GCP project with a billing account linked."
  type        = string
}

variable "region" {
  description = "Region for the VM, network and registry. Must be an e2-micro free-tier region."
  type        = string
  default     = "us-central1"

  validation {
    condition     = contains(["us-west1", "us-central1", "us-east1"], var.region)
    error_message = "The e2-micro is only free in us-west1, us-central1 or us-east1."
  }
}

variable "zone" {
  description = "Zone for the VM, inside var.region."
  type        = string
  default     = "us-central1-a"

  validation {
    condition     = startswith(var.zone, "${var.region}-")
    error_message = "The zone must be in var.region."
  }
}
