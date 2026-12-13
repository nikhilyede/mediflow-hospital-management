# MediFlow — Hospital Management & Billing

MediFlow is a learning-focused hospital operations application built with Flask and PostgreSQL. The repository demonstrates an end-to-end local DevOps workflow: automated tests, Docker, Kubernetes/Minikube, Helm, Jenkins, Trivy, Prometheus, and Grafana.

> **Demo project only.** Use fictional records. Do not enter real patient information or use this project to make clinical decisions. It is not a certified medical or billing system.

## Application features

- Login with hashed passwords and CSRF protection.
- Dashboard with patient, doctor, appointment, invoice, payment, and outstanding-balance summaries.
- Patient registration, search, editing, and guarded deletion.
- Doctor directory and doctor registration.
- Appointment scheduling and status updates, including a basic doctor/time conflict check.
- Invoice creation with configurable GST rate and an administrator-managed service price catalogue.
- Reusable service items with categories, prices, and GST rates; billing staff can select catalogue items or enter custom charges.
- Service price edits and deactivation affect new invoices only; issued invoice amounts remain unchanged.
- Full and partial payments through Cash, UPI, Card, Insurance, or Bank Transfer.
- Integer-paise accounting to avoid floating-point currency errors.
- `/live`, `/health`, `/ready`, `/metrics`, and authenticated `/api/summary` endpoints.

## Architecture

```mermaid
flowchart TB
    U[Users / Browser] --> APP[Flask Application]
    APP --> AUTH[Authentication and RBAC]
    APP --> DATA[SQLAlchemy Data Layer]
    DATA --> DB[(PostgreSQL)]

    subgraph CI/CD
        G[GitHub] --> J[Jenkins Pipeline]
        J --> T[Pytest]
        T --> D[Docker Image Build]
        D --> V[Trivy Security Scans]
        V --> H[Helm Deployment]
        H --> K[Minikube Kubernetes]
    end

    K --> APP

    subgraph Monitoring
        APP --> M[/metrics]
        M --> P[Prometheus]
        P --> GF[Grafana Dashboard]
    end
```

See [Architecture](docs/ARCHITECTURE.md), [Security](docs/SECURITY.md), and the deployment guides in `docs/`.

## Repository

```bash
git clone https://github.com/nikhilyede/mediflow-hospital-management.git
cd mediflow-hospital-management
```

## Local development (SQLite)

Python 3.12 or newer is recommended.

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
flask --app run.py init-db
flask --app run.py seed-demo
```

If you already have a local admin account, keep using it. Do **not** run `create-admin` again with the same username. For a brand-new database only:

```bash
flask --app run.py create-admin
```

Start the app:

```bash
python run.py
```

Open http://127.0.0.1:5001. The local development server binds to loopback and uses the existing SQLite database at `instance/mediflow.db` by default.

## Administrator account setup

Create the first administrator only after initializing a **new, empty database**. The command prompts for a username and password (minimum 12 characters), confirms the password, and stores a password hash. It does not print or recover the password later.

- Local SQLite: `flask --app run.py create-admin`
- Docker PostgreSQL: `docker compose exec app flask --app run.py create-admin`
- Kubernetes: `kubectl -n mediflow exec deploy/mediflow -- flask --app run.py create-admin`

For an existing installation, continue using its existing administrator account. Do not create another account unnecessarily, and never commit credentials or `.env` files to GitHub.

## Run tests

```bash
python -m pytest -q
```

Tests use a temporary SQLite database. They do not access or reset your local `instance/mediflow.db`.

## Docker Compose + PostgreSQL

Copy the example environment file and replace the sample values. Generate a strong secret locally; never commit `.env`.

```bash
cp .env.example .env
# Edit .env: set SECRET_KEY and POSTGRES_PASSWORD to strong unique values
docker compose up --build -d
docker compose ps
docker compose logs -f app
```

Open http://127.0.0.1:8001. On a new PostgreSQL database, create the first administrator:

```bash
docker compose exec app flask --app run.py create-admin
docker compose exec app flask --app run.py seed-demo
```

Stop without deleting database data:

```bash
docker compose down
```

**Do not use `docker compose down -v` unless you intentionally want to delete the PostgreSQL volume.**

## Monitoring with Prometheus and Grafana

```bash
docker compose --profile monitoring up --build -d
```

- Prometheus: http://127.0.0.1:9090
- Grafana: http://127.0.0.1:3000 (default local demo username `admin`; set `GRAFANA_PASSWORD` in `.env` before starting)

A Prometheus datasource and MediFlow overview dashboard are provisioned automatically. Metrics are intentionally low-cardinality application counts and health status, not patient-level data.

## Kubernetes with Minikube

Install Docker, kubectl, Minikube, and Helm first. Full commands are in [Kubernetes guide](docs/KUBERNETES.md).

Quick outline:

```bash
minikube start --driver=docker
minikube addons enable storage-provisioner
kubectl apply -f k8s/namespace.yaml
kubectl -n mediflow create secret generic mediflow-secrets \
  --from-literal=secret-key='REPLACE_WITH_A_LONG_RANDOM_SECRET' \
  --from-literal=postgres-password='REPLACE_WITH_A_STRONG_PASSWORD' \
  --from-literal=grafana-password='REPLACE_WITH_A_GRAFANA_PASSWORD'
docker build -t mediflow:dev .
minikube image load mediflow:dev
kubectl apply -f k8s/postgres.yaml
kubectl -n mediflow rollout status statefulset/postgres --timeout=180s
kubectl apply -f k8s/app.yaml
kubectl -n mediflow rollout status deployment/mediflow --timeout=180s
kubectl -n mediflow port-forward service/mediflow 8000:8000
```

Open **http://127.0.0.1:8000** while port-forwarding. Use a separate terminal to run `kubectl -n mediflow exec deploy/mediflow -- flask --app run.py create-admin` for a fresh cluster.

## Helm

The chart is in `helm/mediflow`. It expects the existing Kubernetes Secret `mediflow-secrets` with `secret-key` and `postgres-password` keys. The monitoring stack additionally requires `grafana-password`. Jenkins verifies all three keys.

```bash
helm lint ./helm/mediflow
helm upgrade --install mediflow ./helm/mediflow -n mediflow --create-namespace \
  --set image.repository=mediflow --set image.tag=dev --wait
```

## Jenkins + Trivy

The `Jenkinsfile` builds a versioned image, runs pytest inside it, scans the filesystem and image with Trivy, then deploys to the configured Minikube profile using Helm and verifies readiness.

The Jenkins agent needs Git, Docker access, Trivy, Minikube, kubectl, Helm, curl, Python 3, and a configured Minikube context. Configure `KUBECONFIG` and `MINIKUBE_HOME` as machine-specific Jenkins environment variables. The target cluster must already contain the `mediflow-secrets` Kubernetes Secret:

- `secret-key`
- `postgres-password`
- `grafana-password`

The pipeline verifies the existing Kubernetes Secret; it does not create or replace secret values. Each machine must provision its own cluster and secrets. A Jenkins agent with Docker socket access is highly privileged; use a dedicated local lab machine, not a shared or public multi-tenant agent. See [Jenkins guide](docs/JENKINS.md) and [Local setup](docs/LOCAL_SETUP.md).

## Health and observability endpoints

| Endpoint | Purpose | Access |
|---|---|---|
| `/live` | Process liveness (no database dependency) | Public inside app network |
| `/health` | Backward-compatible database health check | Public inside app network |
| `/ready` | Database readiness check | Public inside app network |
| `/metrics` | Prometheus application counts | Restrict to trusted internal network |
| `/api/summary` | JSON business summary | Login required |

## Project documentation

- [Architecture](docs/ARCHITECTURE.md)
- [Local setup](docs/LOCAL_SETUP.md)
- [Docker](docs/DOCKER.md)
- [Kubernetes](docs/KUBERNETES.md)
- [Jenkins and Trivy](docs/JENKINS.md)
- [Monitoring](docs/MONITORING.md)
- [Access control](docs/ACCESS_CONTROL.md)
- [Backup and restore](docs/BACKUP_RESTORE.md)
- [Security](docs/SECURITY.md)
- [Learning roadmap](docs/LEARNING_ROADMAP.md)
- [Changelog](CHANGELOG.md)

## Current limitations

This is a portfolio/lab application, not a production healthcare platform. It implements server-side role-based authorization for administrators, receptionists, doctors and billing staff, but does not provide a comprehensive audit trail, formal database migration framework, automated backup system, email/SMS integration or privacy/compliance certification. Manual PostgreSQL backup and restore-test procedures are documented in `docs/BACKUP_RESTORE.md`; role permissions are documented in `docs/ACCESS_CONTROL.md`. SQLite-to-PostgreSQL deployment starts a separate database; local SQLite records are not automatically copied into PostgreSQL. Plan and test a migration/seed strategy before moving existing records.
