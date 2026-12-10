# DevOps learning roadmap for MediFlow

Use MediFlow as the workload you operate. Learn each layer by running a task, observing the result, and explaining why it works.

| Stage | What to study | Hands-on proof |
|---|---|---|
| 1. Git | Repository, branches, commits, `.gitignore`, pull/push | Make a small feature branch and merge it |
| 2. Linux + Python | Processes, ports, virtualenv, logs, environment variables | Run Flask, inspect process, inspect listening port |
| 3. Testing | Fixtures, isolated test DB, assertions, regression tests | Run `pytest -q` and explain the payment tests |
| 4. Docker | Image vs container, layers, non-root user, health check | Build image, inspect it, run `docker compose ps` |
| 5. Compose + PostgreSQL | Service DNS, networks, volumes, health dependencies | Stop/restart app and verify DB data persists |
| 6. Kubernetes | Pod, Deployment, Service, StatefulSet, PVC, probes | Delete an app pod and watch Deployment recreate it |
| 7. Helm | Chart, values, templates, release, upgrade/rollback | Change replica count and run `helm upgrade` |
| 8. Jenkins | Pipeline, stages, credentials, agent, artifacts | Trigger a build and inspect each stage |
| 9. Trivy | Filesystem/image scanning, severity, remediation | Introduce a known vulnerable dependency in a test branch and observe the gate |
| 10. Monitoring | Metrics, scrape targets, PromQL, dashboards | Open Prometheus targets and query app counts in Grafana |

## Suggested study routine

For each stage: (1) read the matching guide, (2) run the commands, (3) deliberately break one safe component, (4) inspect logs/events, (5) fix it, and (6) write 3–5 notes in your own words. Do not move to EKS/cloud deployment until the local Minikube pipeline is understood.

## Interview topics to be able to explain

- Why use PostgreSQL in deployment and SQLite for local development?
- Why persist PostgreSQL data with a volume/PVC?
- Difference between Docker image, container, Pod, Deployment, Service, and StatefulSet?
- Why do readiness and liveness probes differ?
- What does Jenkins automate and where are its credentials stored?
- What does Trivy scan, and what does a HIGH/CRITICAL gate mean?
- How does Prometheus discover and scrape `/metrics`?
- Why are Kubernetes Secrets not automatically encrypted at rest?
- Why should an app container run as non-root?
