# Monitoring with Prometheus and Grafana

MediFlow supports optional monitoring with Prometheus and Grafana.

Prometheus collects application metrics from `/metrics`. Grafana displays them in the MediFlow overview dashboard.

## 1. Docker Compose monitoring

Create `.env` from `.env.example`, then configure unique values for `SECRET_KEY`, `POSTGRES_PASSWORD`, and `GRAFANA_PASSWORD`.

Start monitoring with: `docker compose --profile monitoring up --build -d`

Open the following addresses:
- MediFlow: http://127.0.0.1:8001
- Prometheus: http://127.0.0.1:9090
- Grafana: http://127.0.0.1:3000

Grafana username is `admin`. Use the password configured in `.env` as `GRAFANA_PASSWORD`.
Set a strong, unique password before starting monitoring; the Compose
configuration has a local-only fallback password if the variable is unset.
Prometheus and Grafana data are stored in the `prometheus_data` and
`grafana_data` named volumes.

## 2. Kubernetes monitoring

First deploy MediFlow using the instructions in [Kubernetes deployment](KUBERNETES.md).

Create the dashboard ConfigMap with:

`minikube kubectl -- create configmap mediflow-dashboard --from-file=mediflow-overview.json=monitoring/grafana/dashboards/mediflow-overview.json -n mediflow --dry-run=client -o yaml | minikube kubectl -- apply -f -`

Apply monitoring resources with: `minikube kubectl -- apply -f k8s/monitoring.yaml`

Check resources with: `minikube kubectl -- get pods,pvc -n mediflow`

The existing `mediflow-secrets` Kubernetes Secret must contain the
`grafana-password` key. The Grafana username is `admin`. Grafana reads
its password from this Secret; do not print or commit the value.
Prometheus and Grafana data are stored in their respective 1 GiB PVCs.

Forward Prometheus port 9090 and Grafana port 3000 using separate terminals:

- Prometheus: `minikube kubectl -- port-forward -n mediflow service/prometheus 9090:9090`
- Grafana: `minikube kubectl -- port-forward -n mediflow service/grafana 3000:3000`

Open http://127.0.0.1:9090 and http://127.0.0.1:3000. Use the password stored in the Kubernetes Secret. Never print or commit secret values.

## 3. Example Prometheus queries

Try `mediflow_app_up`, `mediflow_patients_total`, `mediflow_doctors_total`, `mediflow_appointments_total`, and `mediflow_invoices_total` in Prometheus.

Prometheus scrapes the application `/metrics` endpoint every 15 seconds
in both configurations.

These metrics are aggregate counts. They do not expose patient names or
payment details, and they are not request-rate or latency metrics.

## 4. Limitations

This monitoring setup is intended for a local Minikube learning environment. Production use requires appropriate authentication, TLS, network restrictions, alerting, resource sizing, and backup procedures.

Back up important monitoring data before removing its Kubernetes namespace or persistent storage.
