# Monitoring with Prometheus and Grafana

MediFlow supports Docker Compose monitoring for local development and Prometheus/Grafana monitoring on Kubernetes.

## 1. Docker Compose monitoring

The Compose monitoring profile runs Prometheus and Grafana locally.

- Prometheus: http://127.0.0.1:9090
- Grafana: http://127.0.0.1:3000

Grafana uses the GRAFANA_PASSWORD value configured in the local environment.

## 2. AWS EKS monitoring

Kubernetes monitoring manifests are maintained in k8s/monitoring/. Do not apply the obsolete k8s/monitoring.yaml file.

Before deploying, create the monitoring namespace and Grafana Secret.

```bash
kubectl create namespace monitoring --dry-run=client -o yaml | kubectl apply -f -
read -rsp "Enter Grafana admin password: " GRAFANA_ADMIN_PASSWORD
echo
kubectl create secret generic grafana-admin -n monitoring --from-literal=admin-password="$GRAFANA_ADMIN_PASSWORD"
unset GRAFANA_ADMIN_PASSWORD
kubectl apply -f k8s/monitoring/
```

Check monitoring resources:

```bash
kubectl get pods -n monitoring
kubectl get services -n monitoring
```

Open Prometheus in a local terminal:

```bash
kubectl port-forward -n monitoring svc/prometheus 9090:9090
```

Open Grafana in a second terminal:

```bash
kubectl port-forward -n monitoring svc/grafana 3000:3000
```

Open http://localhost:9090 for Prometheus and http://localhost:3000 for Grafana.

Grafana uses the admin username. Its password is stored in the Kubernetes Secret grafana-admin in the monitoring namespace. Do not commit or print secret values.

## 3. Example Prometheus queries

Useful application metrics include:

- mediflow_app_up
- mediflow_patients_total
- mediflow_doctors_total
- mediflow_appointments_total
- mediflow_invoices_total

Prometheus scrapes application metrics every 15 seconds.

## 4. Storage and limitations

The current Kubernetes Prometheus and Grafana deployments use emptyDir storage. Monitoring history can be lost when their pods are recreated. Their configuration is maintained in Kubernetes manifests and ConfigMaps.

Application metrics contain aggregate operational counts, not patient names or clinical details.

Production monitoring would require persistent storage, appropriate authentication, TLS, network restrictions, alerting, and backup procedures.
