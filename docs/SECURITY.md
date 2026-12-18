# Security notes and boundaries

## Implemented in this learning project

- Password hashes use Werkzeug's password hashing helpers; plaintext passwords are not stored.
- Flask-Login protects application pages and the JSON summary route.
- Flask-WTF CSRF protection is enabled for forms.
- Session cookies are HTTP-only and SameSite=Lax. Enable `SESSION_COOKIE_SECURE=true` only when serving over HTTPS. Production mode rejects the built-in development secret; operators must provide a strong secret at runtime.
- Docker runs as a non-root user; Kubernetes drops Linux capabilities, disables privilege escalation, uses a read-only root filesystem, and defines CPU/memory requests and limits.
- Docker Compose PostgreSQL is accessible only through its internal backend network. The optional chart-managed Kubernetes PostgreSQL uses an internal headless ClusterIP service and persistent storage. The AWS deployment disables chart-managed PostgreSQL and uses encrypted, non-public Amazon RDS.
- Jenkins CI/CD runs Trivy filesystem and container-image scans and fails the pipeline when configured HIGH or CRITICAL vulnerabilities are detected, subject to Trivy's scan database and configuration.
- `/metrics` exposes aggregate operational counts only, but the current AWS Ingress routes all application paths to the service. Restrict this endpoint to monitoring systems before treating it as an internal-only endpoint.

## Required operator practices

- Use fictional demo records only. Do not store real patient information in this portfolio project.
- Never commit `.env`, Kubernetes Secret values, passwords, API keys, database dumps, or private keys.
- Kubernetes Secret values are base64-encoded by default, not encrypted merely because they are Secret objects. Enable encryption at rest and use an external secret manager for serious environments.
- Rotate all example/demo credentials before use. Use HTTPS and secure cookies when deployed behind TLS.
- Create the initial MediFlow administrator separately in each environment database. Use a unique password of at least 12 characters and store it in a secure password manager.
- Keep AWS IAM credentials, Kubernetes access, and MediFlow application accounts separate. The EKS public endpoint CIDR allowlist restricts network access to the Kubernetes API; it does not replace AWS IAM permissions or MediFlow login and role checks.
- Restrict the EKS public endpoint CIDR allowlist to the required public IP addresses. Avoid `0.0.0.0/0`; see the AWS EKS deployment guide for how to find and configure the administrator's public IPv4 address.
- Back up PostgreSQL and test restores. Protect backups as sensitive data.
- Restrict Jenkins credentials and Docker socket access. A privileged Docker agent is effectively host-privileged.
- Keep dependencies and base images updated; review Trivy output and produce an SBOM for release builds.

## Not production-ready

This repository is not HIPAA/DPDP or other healthcare compliance certified. It lacks an enterprise-grade authorization and compliance framework, comprehensive audit logging, formal data retention controls, encrypted field-level storage, managed secrets, database migrations, backup automation, and independent security testing. Do not deploy it with real patient records or expose it publicly as a real hospital system.
