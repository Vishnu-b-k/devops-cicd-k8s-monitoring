# Execution & Verification Evidence Checklist

## 1. Automated Verification Summary

| Component | Verification Check | Observed Result |
|---|---|---|
| **Flask Application** | `GET /`, `GET /api/info` | HTTP 200 HTML status page and JSON metadata |
| **Health Endpoint** | `GET /health` | HTTP 200 `{"status": "healthy", ...}` |
| **Metrics Endpoint** | `GET /metrics` | Exposes `http_requests_total`, `http_request_duration_seconds`, `app_uptime_seconds`, `app_info` |
| **Unit Tests** | `python -m pytest -v` | 8/8 unit tests passed (`tests/test_app.py`) |
| **Docker Image** | `docker build -t devops-flask-app:1.0.0 .` | Image built (`python:3.12-slim`), non-root `uid=10001(appuser)` verified |
| **Docker Container** | `docker run` on port `5000` and `PORT=8080` | All endpoints verified HTTP 200 + structured logs |
| **Kubernetes Deployment** | `kubectl apply -f k8s/` (Minikube) | 2/2 pods `Running`, rolling updates, scaling (`2 -> 3 -> 2`), and rollback (`1.0.1 -> 1.0.0`) verified |
| **Kubernetes Probe Failure** | Pod with invalid probe path `/nonexistent-probe` | Kubelet flagged `Unhealthy` (HTTP 404), blocked readiness (`0/1`), and restarted container |
| **Kubernetes Service** | `devops-flask-service` (`NodePort 80:30080`) | Endpoints attached (`10.244.0.19:5000, 10.244.0.20:5000`), port-forward verified HTTP 200 |
| **Prometheus Target** | `ServiceMonitor` (`devops-flask-servicemonitor`) | Both pod endpoints discovered as `up` in Prometheus `/api/v1/targets` |
| **Grafana Dashboard** | `DevOps Flask Application Monitoring` | Auto-provisioned via ConfigMap; all 6 PromQL queries verified returning live data via `/api/ds/query` |
| **Automation Script** | `.\scripts\devops.ps1 check / status / grafana-creds` | Executed cleanly on Windows PowerShell |
| **Git & GitHub** | `gh repo create Vishnu-b-k/devops-cicd-k8s-monitoring --private --push` | Pushed `main` to `https://github.com/Vishnu-b-k/devops-cicd-k8s-monitoring` |
| **GitHub Actions CI/CD** | `.github/workflows/ci-cd.yml` (Run `47378204711`) | All 7 stages (`Checkout` through `Verification` in Kind) passed in `1m44s` |

## 2. Screenshot Checklist for Mini-Project Submission

Capture the following screenshots while running the verified environment:

1. **Terminal – Pytest Output:** Run `python -m pytest -v` showing all 8 unit tests passing.
2. **Terminal – Docker Build & Running Container:** Run `docker images devops-flask-app` and `docker exec ... id` showing non-root `appuser`.
3. **Browser – Flask Web App:** Port-forward `svc/devops-flask-service 8080:80` and capture `http://localhost:8080/`, `/health`, and `/metrics`.
4. **Terminal – Kubernetes Resources:** Run `kubectl get all -n devops-app` and `kubectl get pods,svc,servicemonitor -n monitoring`.
5. **Browser – GitHub Actions Pipeline:** Push repository to GitHub (`main` branch) and capture the **Actions** tab showing all 7 green stages (`Checkout` through `Verification`).
6. **Browser – Prometheus Targets & Graph:** Port-forward Prometheus (`9090:9090`) and capture **Status -> Targets** (`serviceMonitor/monitoring/devops-flask-servicemonitor/0` UP) and **Graph** querying `http_requests_total`.
7. **Browser – Grafana Dashboard:** Port-forward Grafana (`3000:80`), open **Dashboards -> DevOps Flask Application Monitoring**, generate sample traffic, and capture all 6 panels populated with live metrics.
