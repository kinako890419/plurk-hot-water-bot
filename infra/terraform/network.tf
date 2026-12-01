resource "google_compute_network" "main" {
  name                    = var.app_name
  auto_create_subnetworks = false # IPv6 subnets need a custom-mode network

  depends_on = [google_project_service.main]
}

resource "google_compute_subnetwork" "main" {
  # checkov:skip=CKV_GCP_26: VPC flow logs are billed per GiB; this network only holds one VM.
  name          = var.app_name
  network       = google_compute_network.main.id
  region        = var.region
  ip_cidr_range = "10.10.0.0/24"

  # External IPv6 is free; the VM reaches Plurk and Cloudflare over it.
  stack_type       = "IPV4_IPV6"
  ipv6_access_type = "EXTERNAL"

  # Lets the VM reach Google APIs (Artifact Registry, Secret Manager) without an external IPv4,
  # and keeps its IPv6 traffic to Google APIs inside Google's network.
  private_ip_google_access   = true
  private_ipv6_google_access = "ENABLE_OUTBOUND_VM_ACCESS_TO_GOOGLE"
}

# Only SSH through Identity-Aware Proxy; nothing else can connect in.
resource "google_compute_firewall" "iap_ssh" {
  name          = "${var.app_name}-allow-iap-ssh"
  network       = google_compute_network.main.name
  direction     = "INGRESS"
  source_ranges = ["35.235.240.0/20"]
  target_tags   = [var.app_name]

  allow {
    protocol = "tcp"
    ports    = ["22"]
  }
}
