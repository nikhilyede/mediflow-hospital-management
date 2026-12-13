# Changelog

## Billing catalogue upgrade

- Added an administrator-managed service catalogue with categories, rupee prices, and GST rates.
- Added create, edit, activate, and deactivate workflows with server-side role enforcement and validation.
- Added catalogue selection to invoice creation while retaining custom invoice entry.
- Catalogue prices are read and applied server-side; issued invoices retain their original amount when catalogue prices change.
- Added regression tests for catalogue validation, role permissions, invoice price snapshots, and lifecycle actions.


## 1.0.0 — DevOps foundation

- Added dashboard appointment query and finance summaries.
- Added doctor registration and patient search.
- Added invoice creation, GST calculation, partial payments, payment history, and outstanding balance validation.
- Added health/readiness/metrics endpoints.
- Added automated tests for authentication, dashboard, billing, payment validation, and metrics.
- Added non-root Docker image and PostgreSQL Docker Compose setup.
- Added Minikube Kubernetes manifests and Helm chart.
- Added Jenkins CI/CD pipeline with Trivy filesystem and image scanning.
- Added Prometheus/Grafana configuration and DevOps documentation/learning roadmap.

## Initial implementation

- Flask authentication, patient records, doctor listing, and appointment scheduling.
- SQLAlchemy models for patients, doctors, appointments, invoices, and payments.

## v2.0.1 — Application UX and doctor management

- Added authenticated, CSRF-protected doctor removal.
- Prevented removal of doctors referenced by appointment history.
- Refreshed dashboard and doctor directory with responsive styling.
- Added regression tests for doctor-removal behavior.
- Documented administrator setup for local, Docker, and Kubernetes environments.
- Standardized test invocation to `python -m pytest -q`.
