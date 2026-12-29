# Restore MongoDB from a backup

## When to use it

Records or a whole collection are gone, for example after a `drop()` or a wrong delete. The target is to be back within 15 minutes. At most the changes since the last nightly backup are lost.

The commands use the `dev` environment.

## Find the backup

Backups taken by hand are in `./backups/` on the computer that ran the script. The nightly ones, taken at 02:00 UTC, are on the volume `mongodb-backup` and are kept for 7 days.

```bash
ls -lh backups/
kubectl get cronjob mongodb-backup -n dev
```

## Check that the archive can be read

A dry run reads the archive without changing data. It lists the databases and collections in it and fails if the file is broken or cut off.

```bash
kubectl exec -i -n dev mern-dev-mongodb-0 -- mongorestore --archive --gzip --dryRun --verbose < ./backups/mongodb-<timestamp>.archive.gz
```

## Restore

The script replaces each collection with the one in the backup (`mongorestore --drop`), so no record is there twice. Changes made after the backup are lost.

```bash
./scripts/mongo-restore.sh ./backups/mongodb-<timestamp>.archive.gz
```

## Check the result

Compare the number of records with the number before, and open the record list in the app. The backend needs no restart.

```bash
kubectl exec -n dev mern-dev-mongodb-0 -- mongosh --quiet --eval 'print("records:", db.getSiblingDB("sample_training").records.countDocuments())'
```
