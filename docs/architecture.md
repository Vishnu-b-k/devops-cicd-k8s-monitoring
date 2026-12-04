# System Architecture

## Overview

This project implements a complete, lightweight end-to-end DevOps delivery and observability pipeline for a containerized Python Flask microservice. Code changes flow automatically from a developer workstation through version control, automated unit testing, containerization, and Kubernetes orchestration, with continuous telemetry scraping and visualization via Prometheus and Grafana.

## End-to-End Architecture Diagram

```mermaid
flowchart LR
    Dev["Developer Workstation"] -->|"git push / PR"| GH["GitHub Repository"]
    GH -->|"Trigger Workflow"| GHA["GitHub Actions CI/CD"]
    GHA -->|"pytest"| Tests["Automated Unit Tests"]
    Tests -->|"Pass"| Docker["Docker Build<br/>(python:3.12-slim + Gunicorn)"]
    Docker -->|"kind load docker-image"| K8s["Kind / Minikube<br/>Kubernetes Cluster"]
    K8s -->|"RollingUpdate (2 Replicas)"| App["Flask App Pods<br/>(:5000)"]
    App -->|"Exposed via :80 / :30080"| Svc["Kubernetes Service<br/>(devops-flask-service)"]
    Svc -->|"Scrapes /metrics (15s)"| Prom["Prometheus<br/>(via ServiceMonitor)"]
    Prom -->|"PromQL Data Source"| Graf["Grafana Dashboard<br/>(6 Visualization Panels)"]
```

## Component Breakdown

1. **Application Layer (`app/main.py`)**
   - Served with Gunicorn (`1` worker, `4` threads) so `prometheus_client` in-memory metrics remain thread-safe and consistent per pod.
   - Exposes `/` (HTML status page), `/health` (JSON health probe), `/api/info` (runtime metadata JSON), and `/metrics` (Prometheus exposition format).
   - Emits structured request logs to `stdout` (`method`, `path`, `endpoint`, `status`, `duration_ms`, `remote_addr`) and catches 404, 405, and 500 errors cleanly.

2. **Container Layer (`Dockerfile`)**
   - Built from `python:3.12-slim` with cached dependency installation (`requirements.txt`).
   - Runs as non-root user `appuser` (`UID 10001`), listens on configurable `PORT` (default `5000`), and defines a Python-based `HEALTHCHECK`.

3. **CI/CD Layer (`.github/workflows/ci-cd.yml`)**
   - Automatically runs on pushes and pull requests to `main`.
   - Executes unit tests (`pytest`), builds the Docker image tagged with `${{ github.sha }}`, spins up an ephemeral Kind cluster, deploys `k8s/` manifests, and verifies HTTP health and metrics endpoints.

4. **Orchestration Layer (`k8s/`)**
   - Isolated inside the `devops-app` namespace.
   - Uses a `ConfigMap` (`devops-flask-config`) for non-sensitive environment configuration, a 2-replica `Deployment` with `RollingUpdate`, security context constraints, resource requests/limits, readiness/liveness probes, and a `NodePort` `Service`.

5. **Observability Layer (`monitoring/`)**
   - Installed in the `monitoring` namespace using the `prometheus-community/kube-prometheus-stack` Helm chart.
   - A `ServiceMonitor` (`devops-flask-servicemonitor`) instructs Prometheus to scrape `/metrics` on `devops-flask-service` every `15s`.
   - A labeled Kubernetes `ConfigMap` (`grafana_dashboard: "1"`) automatically provisions the custom Grafana dashboard into Grafana's sidecar.
