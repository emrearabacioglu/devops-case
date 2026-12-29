# BackendUnavailable

## What it means

The backend has had no available replica for 2 minutes. The page still opens, because the frontend is a separate deployment, but the API status and the record list stay empty: ingress-nginx answers `503` for `/record` and `/healthcheck`.

The commands use the `dev` environment. For another one, replace `dev` in the namespace and in `mern-dev`.

## First checks

```bash
kubectl get pods -n dev -l app=mern-dev-backend
kubectl describe pod -n dev -l app=mern-dev-backend
kubectl logs -n dev deploy/mern-dev-backend --previous
```

The status of the pod says where to go on: `CrashLoopBackOff`, `ImagePullBackOff`, `Pending` or `OOMKilled`.

## CrashLoopBackOff: the backend cannot reach MongoDB

The log says `MongoDB connection failed`. The backend exits when its first connection fails, and Kubernetes starts it again and again. The cause is the database, so go on with the runbook `mongodb-unavailable.md`. The backend comes back by itself once MongoDB answers. To skip the waiting time between two restarts:

```bash
kubectl rollout restart deploy/mern-dev-backend -n dev
```

## ImagePullBackOff: the image tag does not exist

The events of the pod name the image that could not be pulled. Compare the tag with the tags on Docker Hub. The tag is `v1.0.<Jenkins build number>`. Go back to the previous release, then look at the push stage of the Jenkins build.

```bash
kubectl get deploy mern-dev-backend -n dev -o jsonpath='{.spec.template.spec.containers[0].image}'
helm rollback mern-dev -n dev
```

## Pending or OOMKilled: not enough CPU or memory

`Pending` with `Insufficient cpu` or `Insufficient memory` in the events: no node has room for the pod. Add a node or lower the requests in the values file. `OOMKilled`: the container went over its memory limit. Raise the limit in the values file and deploy again.

```bash
kubectl describe nodes | grep -A 8 'Allocated resources'
```

## It started right after a deployment

Bring back the previous release first and look for the cause afterwards.

```bash
helm history mern-dev -n dev
helm rollback mern-dev -n dev
kubectl rollout status deploy/mern-dev-backend -n dev
```
