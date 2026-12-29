# MERN app and Python ETL on EKS, deployed by a Jenkins pipeline

**Technologies:** AWS (EKS, VPC, EBS, Elastic Load Balancing, S3), Terraform, Kubernetes, Helm, ingress-nginx, Jenkins, Docker, Docker Hub, Cypress, Prometheus Operator rules, MongoDB (`mongodump`, `mongorestore`), Node.js (Express), React, Python, PostgreSQL with pgvector, MCP, AI Connect, Claude

A React and Express app with a MongoDB database, and a Python ETL that reads repositories from the GitHub API every hour, on an EKS cluster. A Jenkins pipeline builds the three images, creates the cluster with Terraform, deploys everything with one Helm chart and tests the app in a browser at its public address. If that test fails, the release is rolled back.

MongoDB is backed up every night, and the restore was tested by deleting the data. Four alert rules watch the backend, the database and the ETL, each with its runbook, and a RAG assistant finds the right runbook for an alert.

Built as a technical case. The problems found in the app and their fixes are in [`docs/findings.md`](./docs/findings.md), the text of the case is in [`CASE_EN.md`](./CASE_EN.md).

## How it works

### From a build to a release

![Pipeline: build images, create the cluster, deploy, smoke test, browser test, with a rollback when a release fails](./docs/images/pipeline.svg)

### Inside the cluster

![Cluster: user traffic through the load balancer, the hourly ETL and the nightly backup](./docs/images/cluster.svg)

The access points and the request flow, step by step: [`docs/architecture.md`](./docs/architecture.md).

### Files

| File | What it does |
|---|---|
| `mern-project/client/` | The React app, its `Dockerfile` (build with Node, served by unprivileged nginx on `8080`), and the Cypress test with `Dockerfile.e2e`. |
| `mern-project/server/` | The Express API and its `Dockerfile`. It reads `ATLAS_URI`, `DB_NAME` and `PORT` from the environment. |
| `python-project/` | `ETL.py` and its `Dockerfile`. Writes the repositories to MongoDB with `github_id` as the key. |
| `mern-stack-chart/` | One Helm chart: Deployments for frontend and backend, StatefulSet for MongoDB, CronJob and post-deploy Job for the ETL, Ingress. `values-dev.yaml`, `values-test.yaml` and `values-prod.yaml` set replicas and resources. |
| `terraform/` | VPC (3 public + 3 private subnets, NAT gateway) and EKS with a managed node group, each in its own module. |
| `Jenkinsfile` | The pipeline above. The environment (`dev`, `test`, `prod`) is a build parameter. |
| `k8s/backup/mongodb-backup-cronjob.yaml` | The nightly backup and the volume it writes to. |
| `scripts/mongo-backup.sh`, `scripts/mongo-restore.sh` | Backup and restore by hand. |
| `monitoring/prometheus-rules.yaml` | `PrometheusRule` with the four alert rules below. |
| `docs/runbooks/` | What to do when an alert fires, and how to restore the database. |
| `runbook-assistant/` | The assistant that finds the right runbook for an alert. |
| `docker-compose.yml` | The whole app on one computer. |

### Alert rules

| Alert | Fires when | For | Severity |
|---|---|---|---|
| `BackendUnavailable` | The backend has no available replica | 2m | `critical` |
| `MongoDBUnavailable` | The MongoDB pod is not ready, or there is no MongoDB pod at all | 2m | `critical` |
| `ETLJobFailed` | A run of the ETL failed | 1m | `warning` |
| `ETLNoSuccessfulRun` | The last successful run of the ETL is more than 2 hours old | 10m | `warning` |

Each alert has a runbook with the causes and the commands: [`docs/runbooks`](./docs/runbooks). Thresholds and routing: [`docs/alerting.md`](./docs/alerting.md).

### Runbook assistant

A RAG assistant in [`runbook-assistant/`](./runbook-assistant) finds the right runbook for an alert and writes the steps to take, with the commands and the source. The runbooks are stored in PostgreSQL with pgvector and searched by meaning and by word. It works in the terminal and in a chat page built with [AI Connect](https://github.com/tensorpass/aiconnect), which reaches the runbooks through an MCP server.

![The chat answers a 403 from GitHub with the steps of the right runbook](./docs/images/runbook-chat.png)

```bash
python assistant.py ask "BackendUnavailable: Backend deployment has no available replica"
```

### Decisions

- **Page and API under one address.** The React code called `http://localhost:5050`, which in the browser of a visitor is the visitor's own computer. The address now comes from `REACT_APP_API_URL`. In the cluster it stays empty, so the page calls its own host and the Ingress sends `/record` and `/healthcheck` to the backend.
- **The backend exits without a database.** If the first connection to MongoDB fails, it logs the error and exits with `1`, so Kubernetes starts it again.
- **One way into the cluster.** Only ingress-nginx has a load balancer. Frontend, backend and MongoDB are `ClusterIP` services.
- **One cluster, one namespace per environment.** The build parameter picks the namespace, the release name and the values file.
- **MongoDB as a StatefulSet.** The pod keeps its name and its EBS volume when it is restarted.
- **ETL as a CronJob, plus one run after each deploy.** It works for a few seconds an hour, so nothing has to run in between. A Helm hook starts it after each install and upgrade, so a new environment has data at once. `concurrencyPolicy: Forbid` keeps two runs from overlapping.
- **A failed ETL is a failed Job.** `raise_for_status()` stops the script as soon as the GitHub API answers with an error, so the log names the HTTP status, for example a rate limit, and the failed Job is what `ETLJobFailed` watches.
- **Two safety nets for a release.** `--wait --atomic` takes back a release whose pods don't start. A release that starts but doesn't work is caught by the Cypress test, which creates a record and looks for it in the API and in the list.
- **Own users in the images.** The frontend uses `nginx-unprivileged`, the backend the `node` user, the ETL a user of its own.
- **Unique image tags.** The tag is `v1.0.<BUILD_NUMBER>`, so each release points to its own images and a rollback brings back the old ones.
- **2 minutes before an alert.** Pods are not ready for a short time during a rolling update. For the ETL, one missed run is tolerated, two in a row are a problem.
- **MongoDB down also means no metrics.** If the pod itself is gone, its metric disappears. `absent()` covers that case.
- **Search by meaning and by word.** Meaning finds "the data is gone" under "restore", words find alert names and error codes. Both run in one PostgreSQL query.
- **Routing by severity.** The `severity` label decides the channel: `critical` for on-call, `warning` for the general one. The Alertmanager routes are in `docs/alerting.md`.

## Requirements

- Terraform, AWS CLI, `kubectl`, `helm`, Docker
- Jenkins with these tools available to the pipeline, and the credentials `jenkins_aws_access_key_id`, `jenkins_aws_access_secret_key` (AWS keys) and `docker-hub-repo` (Docker Hub user)
- An S3 bucket for the Terraform state, set in `terraform/backend.tf`
- `terraform/terraform.tfvars` with the values of the variables in `terraform/variables.tf`.
- The EBS CSI driver add-on on the cluster, with the `AmazonEBSCSIDriverPolicy`.

## Usage

On one computer:

```bash
docker compose up --build        # http://localhost:8080
```

On EKS, **Build with Parameters** on the Jenkins job and choose the environment. The backup and the alert rules are applied once, after the first deploy:

```bash
kubectl apply -f k8s/backup/mongodb-backup-cronjob.yaml
kubectl apply -f monitoring/prometheus-rules.yaml        # needs kube-prometheus-stack, see docs/alerting.md
```

Backup and restore by hand:

```bash
./scripts/mongo-backup.sh
./scripts/mongo-restore.sh ./backups/mongodb-<timestamp>.archive.gz
```

## Testing

- **Each release:** the pipeline waits for the rollout, then Cypress creates a record at the public address of the app and looks for it in the API and in the list.
- **ETL:** started a second time by hand, to see that it updates the repositories it already knows.
- **Runbook assistant:** a fixed list of ten questions with the runbook that has to be found, run again after each change.
- **Backup:** create a record, take a backup, drop the collection, check that the record is gone in the database and in the app, restore, check that it is back. Every step with its command: [`docs/backup-restore.md`](./docs/backup-restore.md).

## Result

- The pipeline ran through all stages, the Cypress test included.

  ![Jenkins stage view](./docs/screenshots/12-cicd-pipeline-success.png)

- In `prod`, 3 frontend pods, 3 backend pods and MongoDB were running with 0 restarts, and the ETL run was `Completed`.

  ![Pods in prod](./docs/screenshots/07-kubernetes-workloads.png)

- The second ETL run inserted 0 and updated 12 of 12 repositories.

  ![ETL log](./docs/screenshots/19-monitoring-or-upper-criteria.png)

- The assistant put the right runbook first for 9 of 10 questions, and among the first three sections for all 10. [An answer in full](./runbook-assistant/example-answer.md).

- The restore brought back all 13 documents in 1.5 seconds, against a target of 15 minutes.

  ![Restore](./docs/screenshots/17-restore-executed.png)

- The deleted record was back in the database and in the app.

  ![Restored record](./docs/screenshots/18-data-restored-verified.png)

More screenshots, step by step: [`TESLIM_KANITLARI.md`](./TESLIM_KANITLARI.md).
