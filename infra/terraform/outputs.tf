output "github_variables" {
  description = "Values for the GitHub repo variables used by .github/workflows/deploy.yml (none are sensitive). helpers/bootstrap.sh sets them."
  value = {
    GCP_DEPLOY_SA    = google_service_account.deployer.email
    GCP_IMAGE        = local.image
    GCP_PROJECT_ID   = google_compute_instance.main.project
    GCP_VM_NAME      = google_compute_instance.main.name
    GCP_WIF_PROVIDER = google_iam_workload_identity_pool_provider.main.name
    GCP_ZONE         = google_compute_instance.main.zone
  }
}

output "secret_id" {
  description = "Secret Manager secret that holds the bot's .env file."
  value       = google_secret_manager_secret.main.secret_id
}

output "vm_ipv6" {
  description = "External IPv6 address of the VM."
  value       = google_compute_instance.main.network_interface[0].ipv6_access_config[0].external_ipv6
}
