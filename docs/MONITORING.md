# Monitoring with Prometheus and Grafana

MediFlow exposes `/metrics` in Prometheus text format. It currently reports application up status and aggregate counts for patients, doctors, appointments, and invoices. No patient names, contact details, invoice descriptions, or payment details are exposed.

## Docker Compose

```bash
docker compose --profile monitoring up --build -d
```

Prometheus is at `http://127.0.0.1:9090`; Grafana is at `http://127.0.0.1:3000`. Compose provisions the Prometheus datasource and the MediFlow overview dashboard. Set `GRAFANA_PASSWORD` in `.env` before first startup and keep the service bound to localhost.

## Kubernetes

Apply `k8s/monitoring.yaml`, then port-forward Prometheus:

```bash
kubectl apply -f k8s/monitoring.yaml
kubectl -n mediflow port-forward service/prometheus 9090:9090
```

The sample Kubernetes monitoring deployment is intentionally small and for Minikube learning. Add PVCs, authentication, TLS, alert rules, and resource sizing before any shared environment.

## Example PromQL

```promql
mediflow_app_up
mediflow_patients_total
mediflow_appointments_total
mediflow_invoices_total
```

These are aggregate gauges, not request-rate or latency metrics. Extend instrumentation deliberately if you want HTTP request counters, latency histograms, or alerting.
