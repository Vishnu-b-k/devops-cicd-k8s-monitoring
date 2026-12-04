# Monitoring with Prometheus and Grafana

## Architecture

Monitoring runs inside the `monitoring` namespace using the Prometheus Community `kube-prometheus-stack` Helm chart. Application monitoring manifests live in `monitoring/` separately from `k8s/` so that Prometheus Operator Custom Resource Definitions (`ServiceMonitor`) are installed before the `ServiceMonitor` resource is created.

## Installation Order

1. Create the `monitoring` namespace:
   ```powershell
   kubectl apply -f monitoring/namespace.yaml
   ```
2. Add and update the `prometheus-community` Helm repository:
   ```powershell
   helm repo add prometheus-community https://prometheus-community.github.io/helm-charts
   helm repo update
   ```
3. Install `kube-prometheus-stack` with lightweight values:
   ```powershell
   helm upgrade --install monitoring prometheus-community/kube-prometheus-stack `
     --namespace monitoring `
     -f monitoring/kube-prometheus-values.yaml `
     --wait --timeout 10m
   ```
4. Apply the `ServiceMonitor` and Grafana Dashboard `ConfigMap`:
   ```powershell
   kubectl apply -f monitoring/servicemonitor.yaml
   kubectl apply -f monitoring/grafana-dashboard-configmap.yaml
   ```

## Why `serviceMonitorSelectorNilUsesHelmValues: false`?

By default, `kube-prometheus-stack` only discovers `ServiceMonitor` objects carrying the chart's release label. Setting `serviceMonitorSelectorNilUsesHelmValues: false` and `serviceMonitorNamespaceSelector: {}` in `monitoring/kube-prometheus-values.yaml` (in addition to labeling `release: monitoring` on `monitoring/servicemonitor.yaml`) guarantees Prometheus discovers the Flask application's `ServiceMonitor` reliably.

## Grafana Dashboard & PromQL Queries

The dashboard (`monitoring/dashboards/flask-app-dashboard.json`) is automatically loaded via `monitoring/grafana-dashboard-configmap.yaml` (`grafana_dashboard: "1"`). It can also be imported manually via **Dashboards -> New -> Import** in the Grafana UI.

| Panel | PromQL Expression |
|---|---|
| **Application Availability** | `avg(up{job="devops-flask-service"}) * 100` |
| **Total HTTP Requests** | `sum(http_requests_total{job="devops-flask-service"})` |
| **Application Uptime** | `max(app_uptime_seconds{job="devops-flask-service"})` |
| **HTTP Request Rate** | `sum(rate(http_requests_total{job="devops-flask-service"}[1m])) by (route)` |
| **HTTP Response Status Codes** | `sum(rate(http_requests_total{job="devops-flask-service"}[1m])) by (status)` |
| **Request Duration (p95 / p50 / Avg)** | `histogram_quantile(0.95, sum(rate(http_request_duration_seconds_bucket{job="devops-flask-service"}[1m])) by (le))` |

## Accessing Prometheus and Grafana

### Retrieve Grafana Admin Credentials
```powershell
$user = kubectl get secret -n monitoring monitoring-grafana -o jsonpath="{.data.admin-user}"
[System.Text.Encoding]::UTF8.GetString([System.Convert]::FromBase64String($user))

$pass = kubectl get secret -n monitoring monitoring-grafana -o jsonpath="{.data.admin-password}"
[System.Text.Encoding]::UTF8.GetString([System.Convert]::FromBase64String($pass))
```
(On Linux / WSL / macOS: `kubectl get secret -n monitoring monitoring-grafana -o jsonpath="{.data.admin-password}" | base64 --decode`)

### Port-Forward UIs
- **Prometheus UI (`http://localhost:9090`):**
  ```powershell
  kubectl port-forward -n monitoring svc/monitoring-kube-prometheus-prometheus 9090:9090
  ```
- **Grafana UI (`http://localhost:3000`):**
  ```powershell
  kubectl port-forward -n monitoring svc/monitoring-grafana 3000:80
  ```
