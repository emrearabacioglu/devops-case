# MongoDBUnavailable

## What it means

The MongoDB pod has not been ready for 2 minutes, or there is no MongoDB pod at all. Records can be neither read nor written, and the ETL cannot save. `BackendUnavailable` often fires together with this alert: solve this one first.

The commands use the `dev` environment. For another one, replace `dev` in the namespace and in `mern-dev`.

## First checks

```bash
kubectl get pod mern-dev-mongodb-0 -n dev
kubectl describe pod mern-dev-mongodb-0 -n dev
kubectl get pvc -n dev
kubectl logs mern-dev-mongodb-0 -n dev --previous
```

## The volume claim is Pending

The claim `data-mern-dev-mongodb-0` is not `Bound`, so the pod cannot start. The EBS CSI driver creates the volume: check that its pods run and that it may create volumes (`AmazonEBSCSIDriverPolicy`).

```bash
kubectl describe pvc data-mern-dev-mongodb-0 -n dev
kubectl get pods -n kube-system -l app.kubernetes.io/name=aws-ebs-csi-driver
```

## Volume node affinity conflict: no node in the zone of the volume

The pod is `Pending` and its events say `volume node affinity conflict`. An EBS volume belongs to one availability zone, and there is no node with room in that zone. Compare the zone of the volume with the zones of the nodes and add a node there.

```bash
kubectl get pv -o custom-columns=CLAIM:.spec.claimRef.name,ZONE:.spec.nodeAffinity.required.nodeSelectorTerms[0].matchExpressions[0].values
kubectl get nodes -L topology.kubernetes.io/zone
```

## The disk is full

The log says `No space left on device`. See how full the volume is, then raise the size of the claim.

```bash
kubectl exec mern-dev-mongodb-0 -n dev -- df -h /data/db
```

## MongoDB runs again, but data is missing

Do not write to the database. Go on with the runbook `mongodb-restore.md`.
