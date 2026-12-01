resource "google_artifact_registry_repository" "main" {
  # checkov:skip=CKV_GCP_84: Customer-managed keys need Cloud KMS (paid); Google-default encryption applies.
  repository_id = var.app_name
  location      = var.region
  format        = "DOCKER"

  # Keep the 2 newest images (current + one to roll back to) and delete the rest.
  cleanup_policy_dry_run = false

  cleanup_policies {
    id     = "keep-newest-2"
    action = "KEEP"
    most_recent_versions {
      keep_count = 2
    }
  }

  cleanup_policies {
    id     = "delete-older"
    action = "DELETE"
    condition {
      tag_state = "ANY"
    }
  }

  depends_on = [google_project_service.main]
}

resource "google_artifact_registry_repository_iam_member" "vm_reader" {
  location   = google_artifact_registry_repository.main.location
  repository = google_artifact_registry_repository.main.name
  role       = "roles/artifactregistry.reader"
  member     = google_service_account.vm.member
}

resource "google_artifact_registry_repository_iam_member" "deployer_writer" {
  location   = google_artifact_registry_repository.main.location
  repository = google_artifact_registry_repository.main.name
  role       = "roles/artifactregistry.writer"
  member     = google_service_account.deployer.member
}
