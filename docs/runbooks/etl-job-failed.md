# ETLJobFailed

## What it means

A run of the hourly ETL ended with an error. The app keeps working, but the repositories in MongoDB are not brought up to date.

The commands use the `dev` environment. For another one, replace `dev` in the namespace and in `mern-dev`.

## First checks

```bash
kubectl get jobs -n dev
kubectl logs -n dev -l job-name=<name of the failed job>
```

The last lines of the log name the error.

## 403 from the GitHub API: rate limit

The log ends with `403 Client Error: rate limit exceeded`. The ETL calls the GitHub API without signing in, which GitHub limits to 60 requests an hour for one IP address, and every pod leaves the cluster through the address of the NAT gateway. The limit is lifted within the hour and the next run works again. If it comes back, find out what else calls GitHub from this cluster.

## ServerSelectionTimeoutError: MongoDB does not answer

The ETL reached GitHub but not the database. Go on with the runbook `mongodb-unavailable.md`, then start the ETL by hand.

## Start the ETL by hand

```bash
kubectl create job --from=cronjob/mern-dev-etl-job mern-dev-etl-job-manual -n dev
kubectl logs -n dev -l job-name=mern-dev-etl-job-manual -f
```

A good run ends with `ETL run completed`. A second run adds nothing twice, it updates the repositories by their `github_id`.

## The alert stays on after the fix

The alert counts failed Jobs, and Kubernetes keeps the last 3 of them. Delete the failed Job once the cause is solved.

```bash
kubectl delete job <name of the failed job> -n dev
```
