# Local Kubernetes Deployment with Minikube


> **Scope:** This guide covers local Kubernetes learning and testing with Minikube. The cloud deployment uses Amazon EKS and Amazon RDS. See [AWS EKS Deployment](AWS_EKS_DEPLOYMENT.md) for the AWS setup.

Kubernetes uses its own PostgreSQL StatefulSet and persistent volume claim.
Its database is independent of Docker Compose PostgreSQL and local SQLite;
records are not automatically synchronized.

Choose either the raw-manifest deployment or the Helm deployment below.
They are alternative ways to deploy MediFlow; do not apply both methods to
the same installation.

## Prerequisites

Docker, Minikube, and Helm installed locally. Use `minikube kubectl --` for Kubernetes commands. Start a single-node learning cluster:

```bash
minikube start --driver=docker
minikube addons enable storage-provisioner
minikube kubectl -- get nodes
```

## Deploy using raw manifests (alternative to Helm)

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

Open `http://127.0.0.1:8000`.

Create the first administrator for a fresh installation in another terminal.
Seed demo data only if you intentionally want sample records. Do not rerun
demo seeding against an environment containing records you want to preserve.

```bash
minikube kubectl -- -n mediflow exec deploy/mediflow -- flask --app run.py create-admin
minikube kubectl -- -n mediflow exec deploy/mediflow -- flask --app run.py seed-demo
```

## Helm deployment (alternative to raw manifests)

Create the namespace and secret as above, build/load an image, then:

```bash
helm lint ./helm/mediflow
helm upgrade --install mediflow ./helm/mediflow -n mediflow \
  --set image.repository=mediflow --set image.tag=dev --wait --timeout 5m
minikube kubectl -- -n mediflow rollout status deployment/mediflow
minikube kubectl -- -n mediflow port-forward service/mediflow 8000:8000
```

```bash
# Create the monitoring namespace.
minikube kubectl -- create namespace monitoring

# Create the Grafana admin Secret.
minikube kubectl -- -n monitoring create secret generic grafana-admin \
  --from-literal=admin-password="$(python3 -c 'import secrets; print(secrets.token_urlsafe(24))')"

# Deploy Prometheus and Grafana.
minikube kubectl -- apply -f k8s/monitoring/
minikube kubectl -- -n monitoring get pods,svc
minikube kubectl -- -n monitoring port-forward service/prometheus 9090:9090
```

Open Prometheus at http://127.0.0.1:9090. Run the following in a separate terminal for Grafana:

```bash
minikube kubectl -- -n monitoring port-forward service/grafana 3000:3000
```

Open Grafana at http://127.0.0.1:3000. Its admin password is stored in the `grafana-admin` Secret under the `admin-password` key. The monitoring deployments use `emptyDir` storage, so monitoring history can be lost when pods are recreated.

## Operations and cleanup

```bash
minikube kubectl -- -n mediflow get all,pvc
minikube kubectl -- -n mediflow logs deploy/mediflow
minikube kubectl -- -n mediflow describe pod <pod-name>
minikube kubectl -- -n mediflow rollout restart deployment/mediflow
```

Deleting the namespace removes its workloads and PVC objects. Depending on the storage provisioner/reclaim policy, underlying storage may also be deleted. Back up before cleanup.

The application entrypoint runs `flask --app run.py init-db` before Gunicorn starts. This creates missing tables and applies limited, additive `is_active` column updates to the user, patient, and doctor tables when needed; existing rows are preserved. It is not a general-purpose migration framework. Back up the database before upgrading an existing PostgreSQL PVC.
