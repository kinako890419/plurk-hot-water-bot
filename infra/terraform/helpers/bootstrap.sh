#!/usr/bin/env bash
# One-time setup (safe to re-run): state bucket -> terraform apply -> .env secret -> GitHub variables.
# Not called by Terraform; see infra/terraform/README.md.
set -euo pipefail

usage() {
  cat <<'EOF'
Usage: infra/terraform/helpers/bootstrap.sh <project-id>

Sets up GCP hosting for the bot in an existing project (billing already linked):
  1. creates the Terraform state bucket gs://<project-id>-tfstate
  2. writes terraform.tfvars if missing, then runs terraform init + apply (asks before applying)
  3. uploads the repo's .env to Secret Manager if it changed, destroying older versions
  4. sets the GitHub repo variables used by .github/workflows/deploy.yml

Needs gcloud, terraform, gh and python3, and these logins:
  gcloud auth login
  gcloud auth application-default login
  gh auth login
EOF
}

case "${1:-}" in
  -h|--help) usage; exit 0 ;;
  ""|-*) usage >&2; exit 2 ;;
esac
[ $# -eq 1 ] || { usage >&2; exit 2; }

PROJECT="$1"
REGION=us-central1
TF_DIR="$(cd "$(dirname "$0")/.." && pwd)"
ROOT="$(cd "$TF_DIR/../.." && pwd)"
BUCKET="gs://$PROJECT-tfstate"
SECRET=hot-water-bot-env

step() { printf '\n== %s\n' "$*"; }
die() { echo "ERROR: $*" >&2; exit 1; }

for cmd in gcloud terraform gh python3; do
  command -v "$cmd" >/dev/null || die "$cmd is not installed"
done
gcloud auth application-default print-access-token >/dev/null 2>&1 \
  || die "run: gcloud auth application-default login"
gh auth status >/dev/null 2>&1 || die "run: gh auth login"
[ -f "$ROOT/.env" ] || die "$ROOT/.env not found"
REPO="$(cd "$ROOT" && gh repo view --json nameWithOwner -q .nameWithOwner)"

step "Project $PROJECT"
gcloud config set project "$PROJECT" >/dev/null
gcloud auth application-default set-quota-project "$PROJECT" >/dev/null 2>&1 || true
BILLING="$(gcloud billing projects describe "$PROJECT" --format='value(billingAccountName)')"
BILLING="${BILLING#billingAccounts/}"
[ -n "$BILLING" ] || die "no billing account linked to $PROJECT"
echo "billing account: $BILLING"
gcloud services enable storage.googleapis.com cloudresourcemanager.googleapis.com serviceusage.googleapis.com

step "Terraform state bucket $BUCKET"
if ! gcloud storage buckets describe "$BUCKET" >/dev/null 2>&1; then
  gcloud storage buckets create "$BUCKET" --location="$REGION" \
    --uniform-bucket-level-access --public-access-prevention
fi
gcloud storage buckets update "$BUCKET" --versioning >/dev/null

step "Terraform apply (review the plan, then answer yes)"
if [ ! -f "$TF_DIR/terraform.tfvars" ]; then
  printf 'project_id      = "%s"\ngithub_repo     = "%s"\nbilling_account = "%s"\n' \
    "$PROJECT" "$REPO" "$BILLING" > "$TF_DIR/terraform.tfvars"
fi
terraform -chdir="$TF_DIR" init -backend-config="bucket=${BUCKET#gs://}"
terraform -chdir="$TF_DIR" apply

step "Secret $SECRET from .env"
if gcloud secrets versions access latest --secret="$SECRET" 2>/dev/null | cmp -s - "$ROOT/.env"; then
  echo "unchanged, nothing to upload"
else
  gcloud secrets versions add "$SECRET" --data-file="$ROOT/.env" >/dev/null
  latest="$(gcloud secrets versions list "$SECRET" --filter='state=ENABLED' --sort-by='~createTime' --limit=1 --format='value(name.basename())')"
  # Destroy older versions so the free tier (6 active versions) is never exceeded.
  for v in $(gcloud secrets versions list "$SECRET" --filter='state!=DESTROYED' --format='value(name.basename())'); do
    [ "$v" = "$latest" ] || gcloud secrets versions destroy "$v" --secret="$SECRET" --quiet >/dev/null
  done
  echo "uploaded as version $latest"
fi

step "GitHub repo variables ($REPO)"
terraform -chdir="$TF_DIR" output -json github_variables \
  | python3 -c 'import json,sys; [print(k, v) for k, v in json.load(sys.stdin).items()]' \
  | while read -r key value; do
      gh variable set "$key" --body "$value" --repo "$REPO"
      echo "$key set"
    done

cat <<'EOF'

Done. Next:
  1. Stop the local bot, or two bots will reply to every plurk:  docker compose down
  2. Merge into master and push: GitHub Actions builds the image and deploys it.
  After changing .env later: re-run this script, then re-run the Deploy workflow.
EOF
