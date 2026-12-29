# Logging and alerting

## Logs

Every component writes to stdout and stderr, so all logs are read the same way and a log collector can pick them up.

| Component | Command |
|---|---|
| Frontend | `kubectl logs -n dev deploy/mern-dev-frontend -f` |
| Backend | `kubectl logs -n dev deploy/mern-dev-backend -f` |
| MongoDB | `kubectl logs -n dev mern-dev-mongodb-0 -f` |
| ETL | `kubectl logs -n dev -l job-name=<job>` |
| The run before a crash | `kubectl logs -n dev <pod> --previous` |

The ETL logs a line for each repository, `INSERTED` or `UPDATED`, and a summary at the end:

```
2026-09-13T21:51:58 INFO [etl] UPDATED existing repo: java-maven-app (github_id=1355987220)
2026-09-13T21:51:58 INFO [etl] ETL run completed. Inserted: 0, Updated: 12, Total: 12
```

## Alerts

The rules are a `PrometheusRule` for the Prometheus Operator: [`monitoring/prometheus-rules.yaml`](../monitoring/prometheus-rules.yaml).

| Alert | Fires when | For | Severity | Runbook |
|---|---|---|---|---|
| `BackendUnavailable` | The backend has no available replica | 2m | `critical` | [backend-unavailable](./runbooks/backend-unavailable.md) |
| `MongoDBUnavailable` | The MongoDB pod is not ready, or there is none | 2m | `critical` | [mongodb-unavailable](./runbooks/mongodb-unavailable.md) |
| `ETLJobFailed` | A run of the ETL failed | 1m | `warning` | [etl-job-failed](./runbooks/etl-job-failed.md) |
| `ETLNoSuccessfulRun` | The last successful run is more than 2 hours old | 10m | `warning` | [etl-no-successful-run](./runbooks/etl-no-successful-run.md) |

### Why these times

- **2 minutes for the backend and MongoDB.** During a rolling update pods are not ready for a short time. 2 minutes leave that out and still catch a real outage.
- **1 minute for a failed ETL.** The Job has already ended, there is nothing to wait for.
- **2 hours without a successful ETL.** It runs every hour. One missed run is tolerated, two in a row are a problem.

### Install

```bash
helm repo add prometheus-community https://prometheus-community.github.io/helm-charts
helm upgrade --install monitoring prometheus-community/kube-prometheus-stack \
  --namespace monitoring --create-namespace --wait
kubectl apply -f monitoring/prometheus-rules.yaml
kubectl port-forward -n monitoring svc/monitoring-kube-prometheus-prometheus 9090:9090   # http://localhost:9090/alerts
```

### Routing

Alertmanager routes by the `severity` label: `critical` to the on-call channel, `warning` to the general one. The webhook address comes from a Kubernetes Secret.

```yaml
route:
  group_by: ["alertname", "namespace"]
  group_wait: 30s
  repeat_interval: 4h
  receiver: default
  routes:
    - matchers: ['severity="critical"']
      receiver: oncall
receivers:
  - name: default
    slack_configs:
      - api_url_file: /etc/alertmanager/secrets/slack-webhook
        channel: "#alerts"
  - name: oncall
    slack_configs:
      - api_url_file: /etc/alertmanager/secrets/slack-webhook
        channel: "#alerts-critical"
```
