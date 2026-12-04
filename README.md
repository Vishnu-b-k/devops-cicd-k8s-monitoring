# End-to-End DevOps Automation: CI/CD Pipeline with Kubernetes and Prometheus-Grafana Monitoring

## 1. Project Introduction

This project implements a complete, lightweight, production-style end-to-end DevOps software delivery and observability lifecycle around a containerized Python Flask microservice. It connects local application development, automated unit testing, containerization with Docker, automated CI/CD validation using GitHub Actions and Kind, Kubernetes orchestration (on Kind in CI and Minikube locally), and real-time metrics monitoring with Prometheus and Grafana installed via Helm.

## 2. Problem Statement

Manual build, test, deployment, and monitoring workflows introduce human error, environment drift between developer machines and servers, slow release cycles, and blind spots during production incidents. Organizations need a repeatable, automated pipeline that validates code quality before deployment, packages applications consistently in containers, rolls out zero-downtime updates in Kubernetes, and continuously observes service health and latency.

## 3. Objectives

- Build an instrumented Python Flask web application exposing health, info, and Prometheus metrics endpoints with structured logging and error handling.
- Package the application in a minimal, non-root Docker container with a configurable listening port.
- Automate testing, container builds, ephemeral Kind cluster deployment, and HTTP verification in GitHub Actions.
- Deploy and manage the application in Kubernetes using isolated namespaces, ConfigMaps, probes, resource limits, and rolling updates.
- Deploy Prometheus and Grafana using the `kube-prometheus-stack` Helm chart, discover the application automatically via a `ServiceMonitor`, and visualize key metrics on a Grafana dashboard.
- Provide repeatable automation scripts (`scripts/devops.ps1` and `Makefile`) and full verification evidence.

## 4. Technology Stack

| Category | Technology |
|---|---|
| **Application & WSGI Server** | Python 3.12, Flask 2.3.3, Gunicorn 21.2.0 |
| **Instrumentation** | `prometheus-client` 0.22.1 |
| **Automated Testing** | `pytest` 8.4.2 |
| **Containerization** | Docker (`python:3.12-slim`) |
| **Source Control & CI/CD** | Git, GitHub, GitHub Actions (`ubuntu-latest`) |
| **Container Orchestration** | Kubernetes (Kind in CI, Minikube locally) |
| **Package Management** | Helm v4 (`prometheus-community/kube-prometheus-stack`) |
| **Monitoring & Visualization** | Prometheus, Prometheus Operator (`ServiceMonitor`), Grafana |
| **Automation** | Windows PowerShell (`scripts/devops.ps1`), GNU `Makefile` |

## 5. System Architecture

```mermaid
flowchart LR
    Dev["Developer"] -->|"git push / PR"| GH["GitHub"]
    GH -->|"Webhook"| GHA["GitHub Actions"]
    GHA -->|"pytest -v"| Tests["Automated Tests"]
    Tests -->|"Pass"| Docker["Docker Build"]
    Docker -->|"kind load docker-image"| K8s["Kind / Kubernetes Deployment"]
    K8s -->|"Pods :5000"| Svc["Application Service (:80 / :30080)"]
    Svc -->|"ServiceMonitor /metrics"| Prom["Prometheus"]
    Prom -->|"PromQL Queries"| Graf["Grafana"]
```

For detailed architectural explanations, see [docs/architecture.md](docs/architecture.md).

## 6. Project Directory Structure

```text
component-b/
├── .github/
│   └── workflows/
│       └── ci-cd.yml                      # 7-stage GitHub Actions CI/CD pipeline
├── app/
│   ├── __init__.py                        # Package initialization
│   └── main.py                            # Flask app, logging, error handlers, Prometheus metrics
├── tests/
│   ├── __init__.py
│   └── test_app.py                        # Automated pytest unit test suite (8 tests)
├── k8s/
│   ├── namespace.yaml                     # devops-app namespace
│   ├── configmap.yaml                     # Non-sensitive runtime configuration
│   ├── deployment.yaml                    # RollingUpdate deployment, probes, securityContext, limits
│   └── service.yaml                       # NodePort service exposing port 80 -> 5000 (NodePort 30080)
├── monitoring/
│   ├── namespace.yaml                     # monitoring namespace
│   ├── kube-prometheus-values.yaml        # Lightweight Helm values for kube-prometheus-stack
│   ├── servicemonitor.yaml                # Prometheus ServiceMonitor targeting devops-flask-service
│   ├── grafana-dashboard-configmap.yaml   # Auto-provisioned Grafana dashboard ConfigMap
│   └── dashboards/
│       └── flask-app-dashboard.json       # Standalone importable Grafana dashboard JSON
├── scripts/
│   └── devops.ps1                         # Windows PowerShell automation helper
├── docs/
│   ├── architecture.md                    # System architecture details
│   ├── cicd-pipeline.md                   # CI/CD pipeline breakdown
│   ├── kubernetes-deployment.md           # Kubernetes manifests & kubectl command reference
│   ├── monitoring.md                      # Prometheus, Grafana & PromQL guide
│   └── verification-checklist.md          # End-to-end validation & screenshot checklist
├── Dockerfile                             # Lightweight non-root container build
├── .dockerignore
├── .gitignore
├── Makefile                               # Linux / macOS / WSL automation targets
├── requirements.txt                       # Python dependencies
└── README.md
```

## 7. Prerequisites

- **Python 3.12+** (`python`, `pip`, `pytest`)
- **Git** (`git`) and optional **GitHub CLI** (`gh`)
- **Docker Desktop** (running Linux containers; administrative privileges may be required during initial installation on Windows)
- **kubectl** (`kubectl`)
- **Helm** (`helm`) — on Windows, install via Scoop (`scoop install helm`) or WinGet (`winget install Helm.Helm`)
- **Minikube** (`minikube`) and/or **Kind** (`kind`)

> **Windows Environment Note:** PowerShell commands in `scripts/devops.ps1` run natively in Windows PowerShell 5.1+. Targets in `Makefile` require **WSL**, **Git Bash**, or **Linux/macOS** (`make`, `base64`, POSIX shell).

Verify prerequisites on Windows:
```powershell
.\scripts\devops.ps1 check
```

## 8. Installation Instructions

1. **Clone or open the repository:**
   ```powershell
   git clone <YOUR_GITHUB_REPO_URL>
   cd component-b
   ```
2. **Install Python dependencies:**
   ```powershell
   python -m pip install -r requirements.txt
   ```
3. **Ensure Docker Desktop and Minikube are running:**
   ```powershell
   .\scripts\devops.ps1 cluster-up
   ```
   *(If `minikube` is not on your `PATH`, `scripts/devops.ps1` checks `C:\minikube\minikube.exe` automatically.)*

## 9. Application Execution

Run unit tests:
```powershell
python -m pytest -v
```

Run the Flask application locally:
```powershell
python -m app.main
```

Available application endpoints:
- `GET /` — HTML home page showing application name, version, environment, pod/hostname, and uptime
- `GET /health` — JSON health check (`{"status": "healthy", ...}`) returning HTTP `200`
- `GET /api/info` — JSON runtime metadata (`app_name`, `version`, `environment`, `python_version`, `uptime_seconds`, `timestamp`)
- `GET /metrics` — Prometheus metrics (`http_requests_total`, `http_request_duration_seconds`, `app_uptime_seconds`, `app_info`)

## 10. Docker Implementation

The `Dockerfile` uses `python:3.12-slim`, caches dependency installation (`requirements.txt`), drops privileges to non-root user `appuser` (`UID 10001`), honors a configurable `PORT` environment variable (default `5000`), and runs Gunicorn (`1` worker, `4` threads) so `prometheus_client` in-memory metrics remain consistent per container.

Build and run the container:
```powershell
docker build -t devops-flask-app:1.0.0 -t devops-flask-app:latest .
docker run -d --name devops-flask-local -p 5000:5000 devops-flask-app:1.0.0
```

Test with a custom configurable port (e.g., `8080`):
```powershell
docker run -d --name devops-flask-8080 -e PORT=8080 -p 8080:8080 devops-flask-app:1.0.0
Invoke-WebRequest -UseBasicParsing http://localhost:8080/health
```

Verify endpoints and non-root execution:
```powershell
docker exec devops-flask-local id
Invoke-WebRequest -UseBasicParsing http://localhost:5000/
Invoke-WebRequest -UseBasicParsing http://localhost:5000/health
Invoke-WebRequest -UseBasicParsing http://localhost:5000/metrics
docker rm -f devops-flask-local
```

## 11. CI/CD Pipeline Explanation

The GitHub Actions workflow at [.github/workflows/ci-cd.yml](.github/workflows/ci-cd.yml) runs automatically on `push` and `pull_request` events targeting `main`, executing 7 stages:

1. **Checkout:** Pulls latest repository code (`actions/checkout@v4`).
2. **Dependency Installation:** Installs Python 3.12 and `requirements.txt`.
3. **Automated Testing:** Runs `pytest -v`; any failing test immediately stops the pipeline.
4. **Docker Build:** Builds `devops-flask-app:${{ github.sha }}` and `devops-flask-app:1.0.0`.
5. **Kubernetes Cluster Setup:** Spins up an ephemeral Kind cluster (`helm/kind-action@v1.15.2`) and loads the freshly built Docker image.
6. **Deployment:** Applies `k8s/` manifests, updates the deployment image to `${{ github.sha }}`, and waits for `kubectl rollout status`.
7. **Verification:** Waits for pods to become Ready, verifies Service endpoints, port-forwards `svc/devops-flask-service`, and validates HTTP 200 responses from `/`, `/health`, `/api/info`, and `/metrics`.

Kind demonstrates fully automated ephemeral CI deployment on GitHub-hosted runners, while Minikube serves as the persistent local cluster with full Prometheus and Grafana monitoring. See [docs/cicd-pipeline.md](docs/cicd-pipeline.md).

## 12. Kubernetes Deployment

Deploy the application to Minikube using the automation helper:
```powershell
.\scripts\devops.ps1 deploy
```

Or run the manifests manually:
```powershell
minikube image load devops-flask-app:1.0.0
kubectl apply -f k8s/namespace.yaml
kubectl apply -f k8s/configmap.yaml
kubectl apply -f k8s/deployment.yaml
kubectl apply -f k8s/service.yaml
kubectl rollout status deployment/devops-flask-app -n devops-app
```

Common operational commands:
```powershell
# Check pods, deployments, services
kubectl get pods -n devops-app -o wide
kubectl get deployments -n devops-app
kubectl get svc,endpoints -n devops-app

# View logs
kubectl logs -n devops-app -l app=devops-flask-app --tail=50

# Scale replicas
kubectl scale deployment/devops-flask-app --replicas=3 -n devops-app

# Rolling update & rollback
kubectl set image deployment/devops-flask-app devops-flask-app=devops-flask-app:1.0.1 -n devops-app
kubectl rollout status deployment/devops-flask-app -n devops-app
kubectl rollout undo deployment/devops-flask-app -n devops-app

# Access the application locally
kubectl port-forward -n devops-app svc/devops-flask-service 8080:80
```

See [docs/kubernetes-deployment.md](docs/kubernetes-deployment.md) for full details.

## 13. Prometheus and Grafana Configuration

Monitoring manifests are kept separate in `monitoring/` so the `kube-prometheus-stack` Helm installation creates Prometheus Operator CRDs (`ServiceMonitor`) before `monitoring/servicemonitor.yaml` is applied.

Install the monitoring stack:
```powershell
.\scripts\devops.ps1 monitoring-install
```

Manual steps:
```powershell
kubectl apply -f monitoring/namespace.yaml
helm repo add prometheus-community https://prometheus-community.github.io/helm-charts
helm repo update
helm upgrade --install monitoring prometheus-community/kube-prometheus-stack `
  --namespace monitoring `
  -f monitoring/kube-prometheus-values.yaml `
  --wait --timeout 10m
kubectl apply -f monitoring/servicemonitor.yaml
kubectl apply -f monitoring/grafana-dashboard-configmap.yaml
```

Look up Grafana credentials:
```powershell
.\scripts\devops.ps1 grafana-creds
```
Or directly via `kubectl`:
```powershell
$passB64 = kubectl get secret -n monitoring monitoring-grafana -o jsonpath="{.data.admin-password}"
[System.Text.Encoding]::UTF8.GetString([System.Convert]::FromBase64String($passB64))
```

Access UIs via port-forward:
```powershell
# Prometheus UI -> http://localhost:9090
kubectl port-forward -n monitoring svc/monitoring-kube-prometheus-prometheus 9090:9090

# Grafana UI -> http://localhost:3000
kubectl port-forward -n monitoring svc/monitoring-grafana 3000:80
```

The Grafana dashboard **DevOps Flask Application Monitoring** (`monitoring/dashboards/flask-app-dashboard.json`) is auto-provisioned and visualizes:
1. Application availability (`avg(up{job="devops-flask-service"}) * 100`)
2. Total HTTP requests (`sum(http_requests_total{job="devops-flask-service"})`)
3. HTTP request rate by route (`sum(rate(http_requests_total{job="devops-flask-service"}[1m])) by (route)`)
4. HTTP response status codes (`sum(rate(http_requests_total{job="devops-flask-service"}[1m])) by (status)`)
5. Request duration (`histogram_quantile(0.95, ...)` / p50 / average)
6. Application uptime (`max(app_uptime_seconds{job="devops-flask-service"})`)

See [docs/monitoring.md](docs/monitoring.md).

## 14. Testing and Validation

| Component | Expected Result | Verified Status |
|---|---|---|
| Flask application | Responds on `/`, `/api/info` | Verified HTTP 200 |
| Health endpoint | Returns HTTP 200 JSON | Verified HTTP 200 (`healthy`) |
| Metrics endpoint | Exposes Prometheus metrics | Verified counters, histogram, uptime gauge |
| Unit tests | All pytest cases pass | 8/8 tests passed |
| Docker | Builds and runs as non-root | Verified `uid=10001(appuser)`, ports `5000` & `8080` |
| GitHub Actions | Workflow executes all 7 stages in Kind | Verified (`1m44s`, Run `#47378204711`) |
| Kubernetes | 2/2 pods, rolling update, scale, rollback | Verified in Minikube |
| Kubernetes Service | Accessible via ClusterIP/NodePort/port-forward | Verified endpoints & HTTP 200 |
| Prometheus | Discovers `devops-flask-service` targets | Verified 2/2 pod targets `up` |
| Grafana | Displays all 6 dashboard metrics | Verified via ConfigMap provisioning & live `/api/ds/query` |
| CI/CD | Code changes trigger automated pipeline | Verified on `push` to `main` (`Vishnu-b-k/devops-cicd-k8s-monitoring`) |

Failure modes tested:
- **Unhealthy Pod Probes:** Tested a pod probing `/nonexistent-probe`; kubelet recorded HTTP 404 probe failures, marked pod `0/1` unready, killed and restarted the container.
- **Failing Unit Test Gate:** Verified `pytest` exits non-zero (`exit code 1`) on assertion failure, blocking Stage 3 of the CI pipeline before Docker build or Kubernetes deployment.

See [docs/verification-checklist.md](docs/verification-checklist.md).

## 15. Troubleshooting

- **Grafana Pod `OOMKilled` (Exit Code 137):** Grafana 13.x initializes built-in plugins and a Bleve search index on startup, exceeding `256Mi`. `monitoring/kube-prometheus-values.yaml` allocates `768Mi` memory limit (`1000m` CPU) to prevent startup OOM kills.
- **Prometheus `ServiceMonitor` `endpoint` Label Collision:** Kubernetes `ServiceMonitor` sets a target label `endpoint="http"` (matching the Service port name), overwriting an application metric label named `endpoint`. The Flask app uses the `route` label instead (`http_requests_total{route="/health"}`), preserving per-route metrics cleanly.
- **`ErrImagePull` in Minikube / Kind:** Ensure `imagePullPolicy: IfNotPresent` is set in `k8s/deployment.yaml` and run `minikube image load devops-flask-app:1.0.0` (or `kind load docker-image ...`) before applying manifests.
- **`minikube` or `kind` Not on PATH in PowerShell:** `scripts/devops.ps1` automatically checks standard install locations (`C:\minikube\minikube.exe`, WinGet package folder for `kind`).

## 16. Results and Conclusion

This project demonstrates a working, reproducible end-to-end DevOps workflow from source code and automated testing through containerization, Kubernetes deployment, and Prometheus/Grafana observability. Using `ServiceMonitor`-based target discovery, non-root container hardening, automated CI verification in Kind, and pre-provisioned Grafana dashboards, application health, throughput, HTTP error codes, and latency can be continuously monitored across updates.
