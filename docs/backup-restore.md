# Backup and restore of MongoDB

The steps to follow when data is gone: [`runbooks/mongodb-restore.md`](./runbooks/mongodb-restore.md).

## Approach

| | |
|---|---|
| Method | `mongodump` and `mongorestore` with one compressed archive (`--archive --gzip`). One file is easy to move and to check. |
| Every night | The CronJob in [`k8s/backup/mongodb-backup-cronjob.yaml`](../k8s/backup/mongodb-backup-cronjob.yaml), at 02:00 UTC, to an EBS volume of its own |
| By hand | [`scripts/mongo-backup.sh`](../scripts/mongo-backup.sh), to `./backups/` on the computer that runs it, for example before a change |
| What is in it | The records of the app and the repositories of the ETL |
| Kept for | 7 days, older archives are deleted at each run |
| Access | MongoDB is reachable from inside the cluster only. A backup needs the right to `kubectl exec` in the namespace. |

## Targets

| | Target | Measured |
|---|---|---|
| Data that may be lost (RPO) | 24 hours | 0, the backup was taken right before the data was deleted |
| Time to restore (RTO) | 15 minutes | 1.49 seconds |

## Commands

```bash
# Backup by hand
./scripts/mongo-backup.sh

# Nightly backup: install it, and start one run at once
kubectl apply -f k8s/backup/mongodb-backup-cronjob.yaml
kubectl create job --from=cronjob/mongodb-backup backup-manual -n dev
kubectl logs -n dev -l job-name=backup-manual

# Restore
./scripts/mongo-restore.sh ./backups/mongodb-<timestamp>.archive.gz
```

A backup is checked twice: before the restore with a dry run (`mongorestore --dryRun`), which reads the whole archive, and after it by the number of records and in the app.

## The restore test

Run from end to end in `dev`, each step with its screenshot:

| Step | Result | Screenshot |
|---|---|---|
| Create a record in the app | The record is in the list | [13](./screenshots/13-backup-record-created.png) |
| Take a backup | An archive with 13 documents | [14](./screenshots/14-backup-taken.png) |
| Drop the collection | Dropped | [15](./screenshots/15-collection-dropped.png) |
| Look for the data | 0 records in the database, an empty list in the app | [16](./screenshots/16-data-missing-after-drop.png) |
| Restore | 13 documents restored, 0 failed | [17](./screenshots/17-restore-executed.png) |
| Look again | The record is back in the database and in the app | [18](./screenshots/18-data-restored-verified.png) |
