# MediFlow architecture

## Components

- **Web layer:** Flask routes and Jinja templates handle login, patients, doctors, appointments, billing, and payments.
- **Identity/security:** Flask-Login sessions, Werkzeug password hashing, Flask-WTF CSRF protection, and HTTP-only/SameSite cookies.
- **Data layer:** Flask-SQLAlchemy models; SQLite for local development and PostgreSQL for container and cloud deployments.
- **Runtime:** Gunicorn serves the WSGI app in containers. The container runs as an unprivileged `mediflow` user.
- **Containerization:** Docker packages the application; Docker Compose supports local multi-container deployment.
- **CI/CD:** Jenkins runs tests, builds the image, performs Trivy filesystem and image scans, pushes the image to Amazon ECR, and deploys to Amazon EKS using Helm.
- **Cloud infrastructure:** Terraform provisions the AWS infrastructure, including the EKS cluster, worker nodes, ECR repository, networking, and private Amazon RDS PostgreSQL database.
- **Observability:** Prometheus scrapes `/metrics`; Grafana displays application availability and aggregate application counts.

## Request and data flow

1. A user authenticates through `/login`.
2. Flask-Login protects application pages.
3. Routes validate input and use SQLAlchemy models.
4. Invoice values are stored as integer paise. Payments reduce the computed outstanding balance; no floating-point arithmetic is used for accounting.
5. Docker and Kubernetes provide database and secret configuration through environment variables and Kubernetes Secrets.
6. Liveness and readiness probes call `/live` and `/ready`; Prometheus scrapes `/metrics`.
7. In AWS, application pods connect to the private RDS PostgreSQL database. The application is exposed through the Kubernetes Ingress and AWS Application Load Balancer.

## Deployment environments

MediFlow supports separate local and cloud deployment environments:

- **Python local development:** SQLite at `instance/mediflow.db` by default.
- **Docker Compose:** PostgreSQL 16, persisted in the Compose named volume `postgres_data`.
- **AWS EKS:** The application runs in EKS and uses Amazon RDS for PostgreSQL. The AWS Helm values disable the chart-managed PostgreSQL instance and configure the external RDS connection.

These databases are independent instances. Data written in SQLite, Compose PostgreSQL, or AWS RDS is not automatically copied to another environment. Cloning the repository copies application code only. Jenkins builds and deploys the application image; it does not migrate or synchronize application records.

## Persistence and backups

Docker Compose PostgreSQL uses a named Docker volume. AWS database persistence is managed by Amazon RDS and its backup configuration.

The Kubernetes Prometheus and Grafana deployments use separate 1Gi PersistentVolumeClaims (`prometheus-data` and `grafana-data`) mounted by their respective deployments. These claims provide persistent storage across pod recreation, but they do not replace a backup strategy for monitoring data. This is separate from application database persistence.

The application entrypoint runs `flask --app run.py init-db` before Gunicorn starts. This command creates missing tables and applies limited, additive schema changes when needed: `is_active` columns to the user, patient, and doctor tables, and a `session_version` column to the user table. Existing records are preserved. It is not a general-purpose database migration framework and does not handle arbitrary schema changes. Back up the relevant database before upgrades or intentional data transfers.

## Trust boundaries

The browser is untrusted, and form values must be validated server-side. The `/metrics` endpoint exposes application health and aggregate record counts only; however, the current AWS Ingress routes all application paths to the service, so this endpoint is not restricted to internal monitoring at the Ingress layer. PostgreSQL is not published as a public application service; AWS RDS is deployed in private subnets. Secrets must be injected at runtime and must never be committed to the repository.
