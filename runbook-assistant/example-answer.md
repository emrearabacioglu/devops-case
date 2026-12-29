# An answer of the assistant

```bash
python assistant.py ask "ETLJobFailed: ETL CronJob run failed. The log ends with 403 Client Error: rate limit exceeded"
```

---

**What is wrong:** The ETL hit GitHub's rate limit. It calls the API without signing in, so it gets 60 requests an hour per IP address, and every pod in the cluster shares the NAT gateway's address. The app keeps working, but the repositories in MongoDB are not being updated.

The commands use `dev`. For another environment, replace `dev` in the namespace and in `mern-dev`.

**Steps**

1. **Wait for the next hourly run.** The limit is lifted within the hour, and the next run should work again. Check it with:
   ```bash
   kubectl get jobs -n dev
   kubectl logs -n dev -l job-name=<name of the new job>
   ```
   A good run ends with `ETL run completed`.

2. **Optional: start the ETL by hand** if you don't want to wait for the schedule. Do this only once the limit has lifted, or it will probably fail with the same 403.
   ```bash
   kubectl create job --from=cronjob/mern-dev-etl-job mern-dev-etl-job-manual -n dev
   kubectl logs -n dev -l job-name=mern-dev-etl-job-manual -f
   ```

3. **Clear the alert after a good run.** It counts failed Jobs, so it stays on until you delete the failed one:
   ```bash
   kubectl delete job <name of the failed job> -n dev
   ```

**If it comes back:** find out what else calls GitHub from this cluster, since it shares the same limit. The runbook gives no commands for that.

**Source:** `etl-job-failed.md`
