# CI/CD Pipeline Explanation

## Workflow Overview

The GitHub Actions pipeline is defined in [ci-cd.yml](file:///c:/Users/vishn/OneDrive/Desktop/Vishnu/christ/5th%20trimester/Devops/CIA3/component-b/.github/workflows/ci-cd.yml). It runs automatically on:
- `push` events targeting the `main` branch
- `pull_request` events targeting the `main` branch
- Manual runs via `workflow_dispatch`

No paid cloud accounts or external container registry secrets are required. It uses GitHub-hosted `ubuntu-latest` runners and minimal read permissions (`contents: read`).

## Pipeline Stages

| Stage | Action / Command | Purpose | Failure Behavior |
|---|---|---|---|
| **1. Checkout** | `actions/checkout@v4` | Fetches repository code | Halts workflow |
| **2. Dependency Installation** | `actions/setup-python@v5` + `pip install -r requirements.txt` | Installs Python 3.12 and dependencies | Halts workflow |
| **3. Automated Testing** | `pytest -v` | Runs all unit tests in `tests/test_app.py` | Fails build before Docker/K8s stages |
| **4. Docker Build** | `docker build -t devops-flask-app:${{ github.sha }} -t devops-flask-app:1.0.0 .` | Builds container image | Halts workflow |
| **5. Kubernetes Cluster Setup** | `helm/kind-action@v1.15.2` + `kind load docker-image` | Spins up ephemeral Kind cluster and loads local image | Halts workflow |
| **6. Deployment** | `kubectl apply -f k8s/` + `kubectl set image` + `kubectl rollout status` | Deploys manifests with new commit image | Fails if rollout times out |
| **7. Verification** | `kubectl wait`, endpoint check, `kubectl port-forward`, `curl` checks | Verifies pods, endpoints, `/`, `/health`, `/api/info`, `/metrics` | Fails pipeline and dumps pod logs/describe |

## CI Ephemeral Kind vs. Local Persistent Minikube

- **GitHub Actions (Kind):** Demonstrates fully automated end-to-end deployment on every commit using an ephemeral Kubernetes-in-Docker cluster created fresh inside the runner.
- **Local Development (Minikube):** Provides a persistent cluster on the developer machine where both the Flask app and the full Prometheus + Grafana Helm stack remain running across deployments.

To deploy locally to Minikube instead of Kind:
```powershell
docker build -t devops-flask-app:1.0.0 .
minikube image load devops-flask-app:1.0.0
kubectl apply -f k8s/
kubectl rollout status deployment/devops-flask-app -n devops-app
```
