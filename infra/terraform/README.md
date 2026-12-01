# infra/terraform

Hosts the bot on a free-tier GCP e2-micro VM and lets GitHub Actions deploy it on push to `master`.

```
push to master ─► GitHub Actions ─► build image ─► Artifact Registry
                                └─► gcloud compute ssh --tunnel-through-iap ─► VM: deploy.sh <sha>
                                       VM: .env from Secret Manager ─► docker run --network host
```

## What it creates

| File | Resources |
|---|---|
| `main.tf` | Enables the project APIs listed in `locals.tf` |
| `network.tf` | Custom VPC and a dual-stack subnet with external IPv6 and Private Google Access; firewall allowing SSH only from the IAP range |
| `vm.tf` | `e2-micro` VM (Debian 13, 30 GB standard disk, IPv6-only by default, OS Login) and its service account |
| `registry.tf` | Artifact Registry Docker repo keeping the 2 newest images |
| `secrets.tf` | Secret `hot-water-bot-env` holding the whole `.env` (created empty, see below) |
| `github.tf` | Workload Identity Federation for GitHub Actions (this repo, `deploy_branch` only) and the deployer service account |
| `budget.tf` | Monthly budget alert email (skipped when `billing_account` is empty) |
| `templates/startup.sh.tftpl` | VM startup script: installs Docker, writes `/opt/hot-water-bot/deploy.sh` |
| `helpers/install-tools.sh` | Installs terraform + gcloud and runs the logins, not called by Terraform |
| `helpers/bootstrap.sh` | One-time setup, not called by Terraform |

Everything stays in the free tier: the e2-micro, 30 GB standard disk, external IPv6, 1 GiB/month egress, under 0.5 GB of images and 1 secret version. An external IPv4 (`enable_external_ipv4 = true`) costs about $3.65/month.

**Why IPv6-only works:** Plurk (`www.plurk.com`, `comet.plurk.com`), Cloudflare Workers AI and the Google APIs all have IPv6. The container runs with `--network host` because Docker's default bridge network is IPv4-only. GitHub and ghcr.io have no IPv6, which is why images go to Artifact Registry and deploys come in over IAP instead of the VM pulling from GitHub.

**Why the secret value is not in Terraform:** Terraform only creates the empty secret, so `.env` never enters the state. `bootstrap.sh` uploads it with `gcloud`, only when it changed, and destroys older versions to stay within the 6 free active versions.

## Setup

Needs an existing project with billing linked, on Debian/Ubuntu.

```bash
infra/terraform/helpers/install-tools.sh            # installs terraform + gcloud, runs the gcloud/gh logins
infra/terraform/helpers/bootstrap.sh <project-id>   # preflight, state bucket, terraform apply, .env -> secret, GitHub variables
docker compose down                                 # stop the local bot, or two bots reply
git switch master && git merge dev && git push origin master   # first deploy
```

The preflight warns (and asks before continuing) if you aren't Owner of the project, can't manage budgets on the billing account (the budget alert is then skipped), or an organization policy restricts external IPs or workload identity providers.

`bootstrap.sh` is safe to re-run. After changing `.env`, re-run it, then re-run the *Deploy* workflow.

Running Terraform directly:

```bash
cd infra/terraform
terraform init -backend-config="bucket=<project-id>-tfstate"
terraform plan
```

## Operations

**Logs** go to Cloud Logging through Docker's `gcplogs` driver (kept 30 days, within the free 50 GiB/month).
Console → **Logging → Logs Explorer**, query:

```
resource.type="gce_instance"
logName="projects/<project-id>/logs/gcplogs-docker-driver"
jsonPayload.container.name="/hot-water-bot"
```

Each bot log line is one JSON string in `jsonPayload.message`; search it as text, e.g. `jsonPayload.message:"\"level\": \"ERROR\""`.

**Usage queries** (Logging → **Log Analytics**, SQL; free). Every bot reply logs `event: "reply"` with `resptype`, and LLM replies add `model`, `prompt_tokens`, `completion_tokens` and `neurons` (as reported by Cloudflare).

Replies and Neurons per feature:

```sql
WITH log AS (
  SELECT timestamp, SAFE.PARSE_JSON(JSON_VALUE(json_payload.message)) AS j
  FROM `<project-id>.global._Default._AllLogs`
  WHERE log_id = 'gcplogs-docker-driver'
)
SELECT
  JSON_VALUE(j.resptype) AS feature,
  COUNT(*) AS replies,
  SUM(SAFE_CAST(JSON_VALUE(j.prompt_tokens) AS INT64)) AS input_tokens,
  SUM(SAFE_CAST(JSON_VALUE(j.completion_tokens) AS INT64)) AS output_tokens,
  ROUND(SUM(SAFE_CAST(JSON_VALUE(j.neurons) AS FLOAT64)), 1) AS neurons
FROM log
WHERE JSON_VALUE(j.event) = 'reply'
GROUP BY feature
ORDER BY replies DESC
```

Neurons per day against the free 10,000 (Cloudflare resets at 00:00 UTC): same `WITH log AS (...)`, then

```sql
SELECT DATE(timestamp, 'UTC') AS day,
       ROUND(SUM(SAFE_CAST(JSON_VALUE(j.neurons) AS FLOAT64)), 1) AS neurons
FROM log
WHERE JSON_VALUE(j.event) = 'reply'
GROUP BY day
ORDER BY day DESC
```

```bash
# logs from the CLI
gcloud logging read 'logName="projects/<project-id>/logs/gcplogs-docker-driver"' --freshness 1h --format 'value(jsonPayload.message)'
gcloud compute ssh hot-water-bot --zone us-central1-a --tunnel-through-iap -- sudo docker logs -f hot-water-bot

# roll back to the previous image (the registry keeps 2)
gcloud compute ssh hot-water-bot --zone us-central1-a --tunnel-through-iap -- sudo /opt/hot-water-bot/deploy.sh <previous-sha>
```

## Inputs

| Name | Description | Type | Default |
|---|---|---|---|
| `app_name` | Base name for the VM, network, registry, secret and service accounts | `string` | `"hot-water-bot"` |
| `billing_account` | Billing account ID for the budget alert; empty skips the budget | `string` | `""` |
| `budget_amount` | Monthly budget alert amount, in the billing account's currency | `number` | `1` |
| `deploy_branch` | Only workflows on this branch can deploy | `string` | `"master"` |
| `enable_external_ipv4` | Attach an external IPv4 (about $3.65/month) | `bool` | `false` |
| `github_repo` | `owner/repo` allowed to deploy | `string` | required |
| `project_id` | Existing GCP project with billing linked | `string` | required |
| `region` | `us-west1`, `us-central1` or `us-east1` (free tier) | `string` | `"us-central1"` |
| `zone` | Zone inside `region` | `string` | `"us-central1-a"` |

## Outputs

| Name | Description |
|---|---|
| `github_variables` | Values for the GitHub repo variables used by `.github/workflows/deploy.yml` |
| `secret_id` | Secret that holds the bot's `.env` |
| `vm_ipv6` | External IPv6 address of the VM |
