<#
.SYNOPSIS
    PowerShell DevOps automation helper for Windows environments.
.DESCRIPTION
    Supports prerequisite checks, local testing, Docker builds, Minikube/Kind image loading,
    Kubernetes deployment, Helm Prometheus/Grafana installation, status inspection, and cleanup.
.EXAMPLE
    .\scripts\devops.ps1 check
    .\scripts\devops.ps1 test
    .\scripts\devops.ps1 deploy
    .\scripts\devops.ps1 monitoring-install
#>

[CmdletBinding()]
param(
    [Parameter(Position = 0)]
    [ValidateSet(
        "check",
        "test",
        "run-local",
        "build",
        "run-docker",
        "cluster-up",
        "deploy",
        "monitoring-install",
        "status",
        "grafana-creds",
        "access-app",
        "access-prometheus",
        "access-grafana",
        "cleanup"
    )]
    [string]$Action = "check",

    [string]$ImageTag = "1.0.0",
    [string]$AppNamespace = "devops-app",
    [string]$MonitoringNamespace = "monitoring",
    [string]$HelmRelease = "monitoring"
)

$ErrorActionPreference = "Stop"
$ProjectRoot = Split-Path -Parent $PSScriptRoot
Push-Location $ProjectRoot

function Resolve-ToolPath {
    param([string]$Name, [string[]]$Fallbacks = @())
    $cmd = Get-Command $Name -ErrorAction SilentlyContinue
    if ($cmd) { return $cmd.Source }
    foreach ($candidate in $Fallbacks) {
        if (Test-Path $candidate) { return $candidate }
    }
    return $null
}

$MinikubeExe = Resolve-ToolPath "minikube" @("C:\minikube\minikube.exe")
$KindExe = Resolve-ToolPath "kind" @(
    "$env:LOCALAPPDATA\Microsoft\WinGet\Packages\Kubernetes.kind_Microsoft.Winget.Source_8wekyb3d8bbwe\kind.exe"
)

try {
    switch ($Action) {
        "check" {
            Write-Host "=== Checking Prerequisites ===" -ForegroundColor Cyan
            foreach ($tool in @("python", "git", "docker", "kubectl", "helm")) {
                $path = Resolve-ToolPath $tool
                if ($path) {
                    Write-Host "[OK]   $tool -> $path" -ForegroundColor Green
                } else {
                    Write-Host "[MISS] $tool not found on PATH" -ForegroundColor Red
                }
            }
            if ($MinikubeExe) { Write-Host "[OK]   minikube -> $MinikubeExe" -ForegroundColor Green }
            else { Write-Host "[WARN] minikube not found" -ForegroundColor Yellow }
            if ($KindExe) { Write-Host "[OK]   kind -> $KindExe" -ForegroundColor Green }
            else { Write-Host "[WARN] kind not found" -ForegroundColor Yellow }

            Write-Host "`n=== Checking Docker Daemon ===" -ForegroundColor Cyan
            docker info --format "Docker Server {{.ServerVersion}} ({{.OperatingSystem}})"

            Write-Host "`n=== Checking Kubernetes Context ===" -ForegroundColor Cyan
            kubectl config current-context
            kubectl get nodes
        }

        "test" {
            Write-Host "=== Running Pytest Suite ===" -ForegroundColor Cyan
            python -m pytest -v
            if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
        }

        "run-local" {
            Write-Host "=== Starting Flask App Locally on Port 5000 ===" -ForegroundColor Cyan
            python -m app.main
        }

        "build" {
            Write-Host "=== Building Docker Image devops-flask-app:$ImageTag ===" -ForegroundColor Cyan
            docker build -t "devops-flask-app:$ImageTag" -t "devops-flask-app:latest" .
            if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
        }

        "run-docker" {
            & $PSCommandPath -Action build -ImageTag $ImageTag
            docker rm -f devops-flask-local 2>$null | Out-Null
            docker run -d --name devops-flask-local -p 5000:5000 "devops-flask-app:$ImageTag"
            Start-Sleep -Seconds 2
            Write-Host "Container running! Health check:" -ForegroundColor Green
            (Invoke-WebRequest -UseBasicParsing "http://127.0.0.1:5000/health").Content
            Write-Host "Open http://localhost:5000 in your browser. Stop with: docker rm -f devops-flask-local"
        }

        "cluster-up" {
            if ($MinikubeExe) {
                Write-Host "=== Starting Minikube Cluster (Docker driver) ===" -ForegroundColor Cyan
                & $MinikubeExe status 2>$null
                if ($LASTEXITCODE -ne 0) {
                    & $MinikubeExe start --driver=docker
                } else {
                    Write-Host "Minikube is already running." -ForegroundColor Green
                }
            } elseif ($KindExe) {
                Write-Host "=== Creating Kind Cluster ===" -ForegroundColor Cyan
                & $KindExe create cluster --name devops-cluster
            } else {
                throw "Neither minikube nor kind was found."
            }
        }

        "deploy" {
            & $PSCommandPath -Action build -ImageTag $ImageTag
            $ctx = (kubectl config current-context).Trim()
            if ($ctx -eq "minikube" -and $MinikubeExe) {
                Write-Host "=== Loading Image into Minikube ===" -ForegroundColor Cyan
                & $MinikubeExe image load "devops-flask-app:$ImageTag"
            } elseif ($ctx -like "kind-*" -and $KindExe) {
                $clusterName = $ctx -replace "^kind-", ""
                Write-Host "=== Loading Image into Kind ($clusterName) ===" -ForegroundColor Cyan
                & $KindExe load docker-image "devops-flask-app:$ImageTag" --name $clusterName
            }

            Write-Host "=== Applying Kubernetes Manifests ===" -ForegroundColor Cyan
            kubectl apply -f k8s/namespace.yaml
            kubectl apply -f k8s/configmap.yaml
            kubectl apply -f k8s/deployment.yaml
            kubectl apply -f k8s/service.yaml
            kubectl rollout status deployment/devops-flask-app -n $AppNamespace --timeout=180s
            kubectl get all -n $AppNamespace
        }

        "monitoring-install" {
            Write-Host "=== Installing Prometheus & Grafana Stack via Helm ===" -ForegroundColor Cyan
            kubectl apply -f monitoring/namespace.yaml
            helm repo add prometheus-community https://prometheus-community.github.io/helm-charts
            helm repo update
            helm upgrade --install $HelmRelease prometheus-community/kube-prometheus-stack `
                --namespace $MonitoringNamespace `
                -f monitoring/kube-prometheus-values.yaml `
                --wait --timeout 10m
            kubectl apply -f monitoring/servicemonitor.yaml
            kubectl apply -f monitoring/grafana-dashboard-configmap.yaml
            kubectl get pods,svc,servicemonitor -n $MonitoringNamespace
        }

        "status" {
            Write-Host "=== Application Resources ($AppNamespace) ===" -ForegroundColor Cyan
            kubectl get pods,svc,deployments,endpoints -n $AppNamespace -o wide
            Write-Host "`n=== Monitoring Resources ($MonitoringNamespace) ===" -ForegroundColor Cyan
            kubectl get pods,svc,servicemonitors -n $MonitoringNamespace
        }

        "grafana-creds" {
            $userB64 = kubectl get secret -n $MonitoringNamespace "$HelmRelease-grafana" -o jsonpath="{.data.admin-user}"
            $passB64 = kubectl get secret -n $MonitoringNamespace "$HelmRelease-grafana" -o jsonpath="{.data.admin-password}"
            $user = [System.Text.Encoding]::UTF8.GetString([System.Convert]::FromBase64String($userB64))
            $pass = [System.Text.Encoding]::UTF8.GetString([System.Convert]::FromBase64String($passB64))
            Write-Host "Grafana Username: $user" -ForegroundColor Green
            Write-Host "Grafana Password: $pass" -ForegroundColor Green
        }

        "access-app" {
            Write-Host "Forwarding http://localhost:8080 -> svc/devops-flask-service:80 (Ctrl+C to stop)" -ForegroundColor Cyan
            kubectl port-forward -n $AppNamespace svc/devops-flask-service 8080:80
        }

        "access-prometheus" {
            Write-Host "Forwarding http://localhost:9090 -> svc/$HelmRelease-kube-prometheus-prometheus:9090 (Ctrl+C to stop)" -ForegroundColor Cyan
            kubectl port-forward -n $MonitoringNamespace "svc/$HelmRelease-kube-prometheus-prometheus" 9090:9090
        }

        "access-grafana" {
            & $PSCommandPath -Action grafana-creds -MonitoringNamespace $MonitoringNamespace -HelmRelease $HelmRelease
            Write-Host "Forwarding http://localhost:3000 -> svc/$HelmRelease-grafana:80 (Ctrl+C to stop)" -ForegroundColor Cyan
            kubectl port-forward -n $MonitoringNamespace "svc/$HelmRelease-grafana" 3000:80
        }

        "cleanup" {
            Write-Host "=== Cleaning Up Project Resources ===" -ForegroundColor Yellow
            docker rm -f devops-flask-local 2>$null | Out-Null
            kubectl delete -f monitoring/servicemonitor.yaml --ignore-not-found
            kubectl delete -f monitoring/grafana-dashboard-configmap.yaml --ignore-not-found
            helm uninstall $HelmRelease -n $MonitoringNamespace 2>$null
            kubectl delete -f k8s/ --ignore-not-found
            kubectl delete -f monitoring/namespace.yaml --ignore-not-found
            Write-Host "Cleanup complete." -ForegroundColor Green
        }
    }
}
finally {
    Pop-Location
}
