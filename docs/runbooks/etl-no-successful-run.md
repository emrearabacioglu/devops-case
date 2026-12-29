# ETLNoSuccessfulRun

## What it means

The last successful run of the ETL is more than 2 hours old. It should run every hour, so at least two runs in a row are missing. The repositories in the app are out of date.

The commands use the `dev` environment. For another one, replace `dev` in the namespace and in `mern-dev`.

## First checks

```bash
kubectl get cronjob mern-dev-etl-job -n dev
kubectl get jobs,pods -n dev
```

If there are failed Jobs, go on with the runbook `etl-job-failed.md`.

## The CronJob is suspended

`SUSPEND` says `True`: nobody starts the ETL any more. Turn it on again.

```bash
kubectl patch cronjob mern-dev-etl-job -n dev -p '{"spec":{"suspend":false}}'
```

## An old run hangs and blocks the next ones

`ACTIVE` says `1` for a long time. The CronJob has `concurrencyPolicy: Forbid`, so no new run starts while an old one is still there. Read its log, delete it, and the next run starts on time.

```bash
kubectl logs -n dev -l job-name=<name of the job>
kubectl delete job <name of the job> -n dev
```

## The pod of the ETL stays Pending

The Job is there, but no node has room for its pod. Look at the events and at the nodes.

```bash
kubectl get events -n dev --sort-by=.lastTimestamp | tail
kubectl describe nodes | grep -A 8 'Allocated resources'
```
