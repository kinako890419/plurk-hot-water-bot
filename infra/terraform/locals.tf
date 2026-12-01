locals {
  # APIs this configuration uses; enabled in main.tf.
  services = [
    "artifactregistry.googleapis.com",
    "billingbudgets.googleapis.com",
    "cloudresourcemanager.googleapis.com",
    "compute.googleapis.com",
    "iam.googleapis.com",
    "iamcredentials.googleapis.com",
    "iap.googleapis.com",
    "logging.googleapis.com",
    "oslogin.googleapis.com",
    "secretmanager.googleapis.com",
    "sts.googleapis.com",
  ]

  registry_host = "${google_artifact_registry_repository.main.location}-docker.pkg.dev"
  image         = "${local.registry_host}/${google_artifact_registry_repository.main.project}/${google_artifact_registry_repository.main.repository_id}/bot"
}
