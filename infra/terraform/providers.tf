provider "google" {
  project = var.project_id
  region  = var.region
  zone    = var.zone

  # The budget API needs a quota project when Terraform runs with user credentials.
  user_project_override = true
  billing_project       = var.project_id
}
