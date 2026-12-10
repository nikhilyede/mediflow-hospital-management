# Security notes and boundaries

## Implemented in this learning project

- Password hashes use Werkzeug's password hashing helpers; plaintext passwords are not stored.
- Flask-Login protects application pages and the JSON summary route.
- Flask-WTF CSRF protection is enabled for forms.
- Session cookies are HTTP-only and SameSite=Lax. Enable `SESSION_COOKIE_SECURE=true` only when serving over HTTPS. Production mode rejects the built-in development secret.
- Production mode refuses the built-in development secret key.
- Docker runs as a non-root user; Kubernetes drops Linux capabilities, disables privilege escalation, uses a read-only root filesystem, and defines CPU/memory requests and limits.
- PostgreSQL is internal to the Compose/Kubernetes network and uses persistent storage.
- `/metrics` contains aggregate operational counts only; restrict network access to monitoring systems.

## Required operator practices

- Use fictional demo records only. Do not store real patient information in this portfolio project.
- Never commit `.env`, Kubernetes Secret values, passwords, API keys, database dumps, or private keys.
- Kubernetes Secret values are base64-encoded by default, not encrypted merely because they are Secret objects. Enable encryption at rest and use an external secret manager for serious environments.
- Rotate all example/demo credentials before use. Use HTTPS and secure cookies when deployed behind TLS.
- Back up PostgreSQL and test restores. Protect backups as sensitive data.
- Restrict Jenkins credentials and Docker socket access. A privileged Docker agent is effectively host-privileged.
- Keep dependencies and base images updated; review Trivy output and produce an SBOM for release builds.

## Not production-ready

This repository is not HIPAA/DPDP or other healthcare compliance certified. It lacks comprehensive role-based authorization, audit logging, formal data retention controls, encrypted field-level storage, managed secrets, database migrations, backup automation, and independent security testing. Do not deploy it with real patient records or expose it publicly as a real hospital system.
