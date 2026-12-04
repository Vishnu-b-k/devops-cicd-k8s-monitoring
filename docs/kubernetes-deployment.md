# Kubernetes Deployment Guide

## Manifests (`k8s/`)

1. **`k8s/namespace.yaml`**: Creates the `devops-app` namespace to isolate application resources.
2. **`k8s/configmap.yaml`**: Stores non-sensitive runtime configuration (`APP_NAME`, `APP_VERSION`, `APP_ENV`, `LOG_LEVEL`, `PORT`).
3. **`k8s/deployment.yaml`**:
   - Runs `2` replicas of `devops-flask-app:1.0.0` (`imagePullPolicy: IfNotPresent` for local Minikube/Kind image loading).
   - Configures `RollingUpdate` (`maxSurge: 1`, `maxUnavailable: 0`) for zero-downtime updates.
   - Enforces non-root `securityContext` (`runAsUser: 10001`, `allowPrivilegeEscalation: false`, `capabilities.drop: ["ALL"]`).
   - Sets `requests` (`100m` CPU, `128Mi` memory) and `limits` (`300m` CPU, `256Mi` memory).
   - Configures `readinessProbe` and `livenessProbe` targeting `GET /health` on port `5000`.
4. **`k8s/service.yaml`**: Exposes pods on port `80` (targetPort `http` -> `5000`) with `NodePort` `30080` and label `app: devops-flask-app` for `ServiceMonitor` discovery.

## Essential `kubectl` Operations

### Apply Manifests
```powershell
kubectl apply -f k8s/namespace.yaml
kubectl apply -f k8s/configmap.yaml
kubectl apply -f k8s/deployment.yaml
kubectl apply -f k8s/service.yaml
```

### Inspect Deployments, Pods, and Services
```powershell
kubectl get deployments -n devops-app
kubectl get pods -n devops-app -o wide
kubectl get svc,endpoints -n devops-app
kubectl describe deployment devops-flask-app -n devops-app
```

### View Application Logs
```powershell
kubectl logs -n devops-app -l app=devops-flask-app --tail=50 -f
```

### Scale Replicas
```powershell
kubectl scale deployment/devops-flask-app --replicas=3 -n devops-app
kubectl get pods -n devops-app
```

### Perform a Rolling Update
```powershell
# After loading a newly tagged image into Minikube/Kind:
kubectl set image deployment/devops-flask-app devops-flask-app=devops-flask-app:1.0.1 -n devops-app
kubectl rollout status deployment/devops-flask-app -n devops-app
kubectl rollout history deployment/devops-flask-app -n devops-app
```

### Roll Back a Deployment
```powershell
kubectl rollout undo deployment/devops-flask-app -n devops-app
kubectl rollout status deployment/devops-flask-app -n devops-app
```
