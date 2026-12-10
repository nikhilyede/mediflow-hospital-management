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

## Persistence

Docker Compose uses a named PostgreSQL volume. Kubernetes uses a StatefulSet with a PVC. Deleting a pod does not delete the PVC. Do not delete volumes/PVCs casually. `flask init-db` calls `create_all()` to create missing tables; it is not a schema migration tool and does not alter existing columns.

## Trust boundaries

The browser is untrusted. Form values must be validated server-side. The metrics endpoint is intended for internal monitoring only. PostgreSQL is not published on a host port or public service. Secrets must be injected at runtime, not committed.
