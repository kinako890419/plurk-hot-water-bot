# Lets Docker's gcplogs driver send the bot's container logs to Cloud Logging.
resource "google_project_iam_member" "vm_log_writer" {
  project = var.project_id
  role    = "roles/logging.logWriter"
  member  = google_service_account.vm.member
}

# Turns on Log Analytics (SQL queries) for the project's existing _Default log bucket.
# Free to enable and to query, but it cannot be turned off again. Terraform adopts the
# bucket rather than creating it; destroying this only drops it from the state.
resource "google_logging_project_bucket_config" "main" {
  project          = var.project_id
  location         = "global"
  bucket_id        = "_Default"
  retention_days   = 30 # the free retention period
  enable_analytics = true

  depends_on = [google_project_service.main]
}
