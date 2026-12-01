# Holds the whole .env file.
# Terraform only creates the empty secret, the value is added with
#   gcloud secrets versions add hot-water-bot-env --data-file=.env
# so it never ends up in the Terraform state.
#
# Why not google_secret_manager_secret_version with the write-only secret_data_wo?
# It also keeps the value out of state, but every .env change would need a manual
# secret_data_wo_version bump, and old versions would pile up past the 6 free ones.
# helpers/bootstrap.sh uploads only when .env changed and destroys old versions.

resource "google_secret_manager_secret" "main" {
  secret_id = "${var.app_name}-env"

  replication {
    auto {}
  }

  depends_on = [google_project_service.main]
}

resource "google_secret_manager_secret_iam_member" "vm_accessor" {
  secret_id = google_secret_manager_secret.main.id
  role      = "roles/secretmanager.secretAccessor"
  member    = google_service_account.vm.member
}
