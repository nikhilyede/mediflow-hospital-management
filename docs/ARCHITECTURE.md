# MediFlow architecture

## Components

- **Web layer:** Flask routes and Jinja templates handle login, patients, doctors, appointments, billing, and payments.
- **Identity/security:** Flask-Login sessions, Werkzeug password hashing, Flask-WTF CSRF protection, and HTTP-only/SameSite cookies.
- **Data layer:** Flask-SQLAlchemy models; SQLite for local development and PostgreSQL for container/Kubernetes deployments.
- **Runtime:** Gunicorn serves the WSGI app in containers. The container runs as an unprivileged `mediflow` user.
- **Delivery:** Jenkins runs tests, builds the image, performs Trivy scans, and deploys with Helm to Minikube.
- **Observability:** Prometheus scrapes `/metrics`; Grafana visualizes app health and aggregate counts.

## Request/data flow

1. A user authenticates through `/login`.
2. Flask-Login protects application pages.
3. Routes validate input and use SQLAlchemy models.
4. Invoice values are stored as integer paise. Payments reduce the computed outstanding balance; no floating-point arithmetic is used for accounting.
5. Docker/Kubernetes inject database and secret configuration through environment variables.
6. Liveness/readiness probes call `/live` and `/ready`; Prometheus scrapes `/metrics`.

## Persistence and environment separation

MediFlow can run in three independent environments, each with its own database:

- **Python local development:** SQLite at `instance/mediflow.db` by default.
- **Docker Compose:** PostgreSQL 16, persisted in the Compose named volume `postgres_data`.
- **Kubernetes / Minikube:** PostgreSQL 16, deployed as a StatefulSet with its own persistent volume claim (PVC). The raw manifest requests 2 GiB; the Helm chart uses its configured `postgres.storage` value.

The two PostgreSQL deployments are separate instances, not shared services or replicas. Data written in local SQLite, Compose PostgreSQL, or Kubernetes PostgreSQL is not automatically copied to either of the other environments. Cloning the repository copies application code only. Jenkins builds and deploys the application image to Kubernetes; it does not migrate or synchronize application records.

Docker Compose uses a named PostgreSQL volume. Kubernetes uses a StatefulSet PVC for PostgreSQL. The Kubernetes monitoring manifest also provisions PVCs for Prometheus and Grafana. Deleting a pod does not delete its PVC. Do not delete volumes/PVCs casually. The application entrypoint runs `flask --app run.py init-db` before Gunicorn starts. This command creates missing tables and applies limited, additive `is_active` column updates to the user, patient, and doctor tables when needed; it preserves existing rows. It is not a general-purpose database migration framework and does not handle arbitrary schema changes. Back up the relevant database before upgrades or intentional data transfers.

## Trust boundaries

The browser is untrusted. Form values must be validated server-side. The metrics endpoint is intended for internal monitoring only. PostgreSQL is not published on a host port or public service. Secrets must be injected at runtime, not committed.
