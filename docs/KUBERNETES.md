# Kubernetes with Minikube

## Prerequisites

Docker, Minikube, and Helm installed locally. Use `minikube kubectl --` for Kubernetes commands. Start a single-node learning cluster:

```bash
minikube start --driver=docker
minikube addons enable storage-provisioner
minikube kubectl -- get nodes
```

## Deploy using raw manifests

```bash
minikube kubectl -- apply -f k8s/namespace.yaml
minikube kubectl -- -n mediflow create secret generic mediflow-secrets \
  --from-literal=secret-key="$(python3 -c 'import secrets; print(secrets.token_urlsafe(48))')" \
  --from-literal=postgres-password="$(python3 -c 'import secrets; print(secrets.token_urlsafe(24))')" \
  --from-literal=grafana-password="$(python3 -c 'import secrets; print(secrets.token_urlsafe(24))')"
docker build -t mediflow:dev .
minikube image load mediflow:dev
minikube kubectl -- apply -f k8s/postgres.yaml
minikube kubectl -- -n mediflow rollout status statefulset/postgres --timeout=180s
minikube kubectl -- apply -f k8s/app.yaml
minikube kubectl -- -n mediflow rollout status deployment/mediflow --timeout=180s
minikube kubectl -- -n mediflow get pods,svc,pvc
minikube kubectl -- -n mediflow port-forward service/mediflow 8000:8000
```

Open `http://127.0.0.1:8000`. Create the first administrator in another terminal:

```bash
minikube kubectl -- -n mediflow exec deploy/mediflow -- flask --app run.py create-admin
minikube kubectl -- -n mediflow exec deploy/mediflow -- flask --app run.py seed-demo
```

## Helm deployment

Create the namespace and secret as above, build/load an image, then:

```bash
helm lint ./helm/mediflow
helm upgrade --install mediflow ./helm/mediflow -n mediflow \
  --set image.repository=mediflow --set image.tag=dev --wait --timeout 5m
minikube kubectl -- -n mediflow rollout status deployment/mediflow
minikube kubectl -- -n mediflow port-forward service/mediflow 8000:8000
```

## Monitoring manifests

```bash
minikube kubectl -- apply -f k8s/monitoring.yaml
minikube kubectl -- -n mediflow port-forward service/prometheus 9090:9090
```

The monitoring manifest expects the `grafana-password` key in `mediflow-secrets`; create the secret with the command above before applying monitoring. Grafana is available with a local port-forward:

```bash
minikube kubectl -- -n mediflow port-forward service/grafana 3000:3000
```

Grafana and Prometheus are provided as learning deployments. Both use persistent volume claims in the supplied monitoring manifest. Set a unique Grafana admin password before exposing it beyond localhost.

## Operations and cleanup

```bash
minikube kubectl -- -n mediflow get all,pvc
minikube kubectl -- -n mediflow logs deploy/mediflow
minikube kubectl -- -n mediflow describe pod <pod-name>
minikube kubectl -- -n mediflow rollout restart deployment/mediflow
```

Deleting the namespace removes its workloads and PVC objects. Depending on the storage provisioner/reclaim policy, underlying storage may also be deleted. Back up before cleanup.

The application entrypoint runs `flask --app run.py init-db` before Gunicorn starts. This creates missing tables and applies limited, additive `is_active` column updates to the user, patient, and doctor tables when needed; existing rows are preserved. It is not a general-purpose migration framework. Back up the database before upgrading an existing PostgreSQL PVC.
