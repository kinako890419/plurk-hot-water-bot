#!/usr/bin/env bash
# Installs terraform and gcloud (Debian/Ubuntu, apt) and runs the logins bootstrap.sh needs.

set -euo pipefail

usage() {
  cat <<'EOF'
Usage: infra/terraform/helpers/install-tools.sh

On Debian/Ubuntu (uses sudo):
  1. adds the HashiCorp and Google Cloud apt repositories, installs terraform and google-cloud-cli
  2. logs in where needed (each opens a browser):
       gcloud auth login
       gcloud auth application-default login   (credentials Terraform uses)
       gh auth login
Then run: infra/terraform/helpers/bootstrap.sh <project-id>
EOF
}

case "${1:-}" in
  -h|--help) usage; exit 0 ;;
  "") ;;
  *) usage >&2; exit 2 ;;
esac

step() { printf '\n== %s\n' "$*"; }
die() { echo "ERROR: $*" >&2; exit 1; }

[ -f /etc/os-release ] || die "not a Debian/Ubuntu system (no /etc/os-release)"
# shellcheck source=/dev/null
. /etc/os-release
# Ubuntu derivatives (Linux Mint, Pop!_OS, ...) set ID_LIKE and UBUNTU_CODENAME;
# apt repos must use the Ubuntu codename (Mint 22.x "zena" -> "noble").
case " ${ID:-} ${ID_LIKE:-} " in
  *" ubuntu "*) FALLBACK=noble; CODENAME="${UBUNTU_CODENAME:-${VERSION_CODENAME:-noble}}" ;;
  *" debian "*) FALLBACK=bookworm; CODENAME="${VERSION_CODENAME:-bookworm}" ;;
  *) die "only Debian/Ubuntu-based systems are supported; install terraform and gcloud manually" ;;
esac
command -v curl >/dev/null || die "curl is not installed"
command -v gpg >/dev/null || die "gpg is not installed"

add_repo() { # name keyring key_url list_line
  local name="$1" keyring="$2" key_url="$3" line="$4"
  if [ ! -f "$keyring" ]; then
    curl -fsSL "$key_url" | sudo gpg --dearmor -o "$keyring"
  fi
  if [ ! -f "/etc/apt/sources.list.d/$name.list" ]; then
    echo "$line" | sudo tee "/etc/apt/sources.list.d/$name.list" >/dev/null
  fi
}

step "terraform and gcloud"
packages=()
if ! command -v terraform >/dev/null; then
  # HashiCorp has no repo for brand-new releases yet; fall back to the latest LTS/stable one.
  codename="$CODENAME"
  if ! curl -fsI "https://apt.releases.hashicorp.com/dists/$codename/Release" >/dev/null 2>&1; then
    echo "HashiCorp has no apt repo for '$codename', using '$FALLBACK'"
    codename="$FALLBACK"
  fi
  add_repo hashicorp /usr/share/keyrings/hashicorp-archive-keyring.gpg \
    https://apt.releases.hashicorp.com/gpg \
    "deb [signed-by=/usr/share/keyrings/hashicorp-archive-keyring.gpg] https://apt.releases.hashicorp.com $codename main"
  packages+=(terraform)
fi
if ! command -v gcloud >/dev/null; then
  add_repo google-cloud-sdk /usr/share/keyrings/cloud.google.gpg \
    https://packages.cloud.google.com/apt/doc/apt-key.gpg \
    "deb [signed-by=/usr/share/keyrings/cloud.google.gpg] https://packages.cloud.google.com/apt cloud-sdk main"
  packages+=(google-cloud-cli)
fi
if [ ${#packages[@]} -gt 0 ]; then
  sudo apt-get update
  sudo apt-get install -y "${packages[@]}"
fi
terraform version | head -1
gcloud version 2>/dev/null | head -1
command -v gh >/dev/null || die "gh is not installed: sudo apt-get install gh"
command -v python3 >/dev/null || die "python3 is not installed"

step "Logins"
if [ -z "$(gcloud auth list --filter=status:ACTIVE --format='value(account)')" ]; then
  gcloud auth login
fi
echo "gcloud: $(gcloud auth list --filter=status:ACTIVE --format='value(account)')"
if ! gcloud auth application-default print-access-token >/dev/null 2>&1; then
  gcloud auth application-default login
fi
echo "application-default credentials: ok"
if ! gh auth status >/dev/null 2>&1; then
  gh auth login
fi
echo "gh: ok"

cat <<'EOF'

Done. Next: infra/terraform/helpers/bootstrap.sh <project-id>
EOF
