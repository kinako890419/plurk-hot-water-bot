# GitHub Actions logs in to GCP with its OIDC token, then acts as the deployer
# service account. Only workflows of var.github_repo running on var.deploy_branch are accepted.

resource "google_iam_workload_identity_pool" "main" {
  workload_identity_pool_id = "github"
  display_name              = "GitHub Actions"

  depends_on = [google_project_service.main]
}

resource "google_iam_workload_identity_pool_provider" "main" {
  # checkov:skip=CKV_GCP_125: False positive. checkov does not substitute var.github_repo, so it cannot see the owner/repo in the sub claim; the condition pins this repo and branch.
  workload_identity_pool_id          = google_iam_workload_identity_pool.main.workload_identity_pool_id
  workload_identity_pool_provider_id = "github-oidc"
  display_name                       = "GitHub OIDC"

  attribute_mapping = {
    "google.subject"       = "assertion.sub"
    "attribute.repository" = "assertion.repository"
    "attribute.ref"        = "assertion.ref"
  }

  # GitHub's subject claim for a push/dispatch run: repo:<owner>/<repo>:ref:refs/heads/<branch>
  attribute_condition = "assertion.sub == 'repo:${var.github_repo}:ref:refs/heads/${var.deploy_branch}'"

  oidc {
    issuer_uri = "https://token.actions.githubusercontent.com"
  }
}

resource "google_service_account" "deployer" {
  account_id   = "${var.app_name}-deployer"
  display_name = "${var.app_name} GitHub Actions deployer"

  depends_on = [google_project_service.main]
}

resource "google_service_account_iam_member" "deployer_wif" {
  service_account_id = google_service_account.deployer.name
  role               = "roles/iam.workloadIdentityUser"
  member             = "principalSet://iam.googleapis.com/${google_iam_workload_identity_pool.main.name}/attribute.repository/${var.github_repo}"
}

# What the deployer can do: push images (registry.tf), open an IAP tunnel to the VM,
# log in to it with sudo, and nothing else.

resource "google_iap_tunnel_instance_iam_member" "deployer_tunnel" {
  zone     = google_compute_instance.main.zone
  instance = google_compute_instance.main.name
  role     = "roles/iap.tunnelResourceAccessor"
  member   = google_service_account.deployer.member
}

resource "google_compute_instance_iam_member" "deployer_os_admin" {
  zone          = google_compute_instance.main.zone
  instance_name = google_compute_instance.main.name
  role          = "roles/compute.osAdminLogin"
  member        = google_service_account.deployer.member
}

# OS Login into a VM that runs as a service account requires actAs on that service account.
resource "google_service_account_iam_member" "deployer_act_as_vm" {
  service_account_id = google_service_account.vm.name
  role               = "roles/iam.serviceAccountUser"
  member             = google_service_account.deployer.member
}

# gcloud compute ssh reads the instance and project metadata.
resource "google_project_iam_member" "deployer_compute_viewer" {
  project = var.project_id
  role    = "roles/compute.viewer"
  member  = google_service_account.deployer.member
}
