resource "google_service_account" "vm" {
  account_id   = "${var.app_name}-vm"
  display_name = "${var.app_name} VM"

  depends_on = [google_project_service.main]
}

resource "google_compute_instance" "main" {
  # checkov:skip=CKV_GCP_38: Customer-managed keys need Cloud KMS (paid); Google-default encryption applies.
  # checkov:skip=CKV_GCP_40: The bot needs outbound internet; the external IP is the free IPv6, and the firewall only allows IAP SSH in.
  name         = var.app_name
  machine_type = "e2-micro" # free tier
  zone         = var.zone
  tags         = [var.app_name]

  allow_stopping_for_update = true

  metadata = {
    enable-oslogin         = "TRUE"
    block-project-ssh-keys = "TRUE" # SSH only through OS Login
    startup-script = templatefile("${path.module}/templates/startup.sh.tftpl", {
      project_id    = var.project_id
      registry_host = local.registry_host
      image         = local.image
      secret_id     = google_secret_manager_secret.main.secret_id
    })
  }

  boot_disk {
    initialize_params {
      image = "debian-cloud/debian-13" # ships with gcloud
      size  = 30                       # GB; free tier: 30 GB-months
      type  = "pd-standard"            # free tier covers standard, not balanced
    }
  }

  network_interface {
    subnetwork = google_compute_subnetwork.main.id
    stack_type = "IPV4_IPV6"

    # External IPv6: free.
    ipv6_access_config {
      network_tier = "PREMIUM"
    }

    # External IPv4: $0.005/hour, only when enable_external_ipv4 = true.
    dynamic "access_config" {
      for_each = var.enable_external_ipv4 ? [1] : []
      content {
        network_tier = "PREMIUM"
      }
    }
  }

  service_account {
    email  = google_service_account.vm.email
    scopes = ["cloud-platform"] # access is limited by IAM roles, not by scopes
  }

  shielded_instance_config {
    enable_secure_boot = true
  }

  lifecycle {
    # A newer Debian image in the family should not recreate the VM.
    ignore_changes = [boot_disk[0].initialize_params[0].image]
  }
}
