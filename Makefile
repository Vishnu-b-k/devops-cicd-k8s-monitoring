.PHONY: check install test run build docker-run cluster-up deploy monitoring-install monitoring-config status urls grafana-password logs clean

APP_NAME := devops-flask-app
IMAGE_TAG := 1.0.0
NAMESPACE := devops-app
MONITORING_NS := monitoring
HELM_RELEASE := monitoring

check:
	@echo "Checking required DevOps CLI tools..."
	@command -v python3 >/dev/null 2>&1 || command -v python >/dev/null 2>&1 || (echo "Missing python" && exit 1)
	@command -v git >/dev/null 2>&1 || (echo "Missing git" && exit 1)
	@command -v docker >/dev/null 2>&1 || (echo "Missing docker" && exit 1)
	@command -v kubectl >/dev/null 2>&1 || (echo "Missing kubectl" && exit 1)
	@command -v helm >/dev/null 2>&1 || (echo "Missing helm" && exit 1)
	@echo "Core CLI tools verified."

install:
	python -m pip install -r requirements.txt

test:
	pytest -v

run:
	python -m app.main

build:
	docker build -t $(APP_NAME):$(IMAGE_TAG) -t $(APP_NAME):latest .

docker-run: build
	docker rm -f $(APP_NAME) 2>/dev/null || true
	docker run -d --name $(APP_NAME) -p 5000:5000 $(APP_NAME):$(IMAGE_TAG)
	@echo "Application running at http://localhost:5000"

cluster-up:
	@if command -v minikube >/dev/null 2>&1; then \
		minikube status >/dev/null 2>&1 || minikube start --driver=docker; \
	elif command -v kind >/dev/null 2>&1; then \
		kind get clusters | grep -q devops-cluster || kind create cluster --name devops-cluster; \
	else \
		echo "Install minikube or kind to start a local Kubernetes cluster."; exit 1; \
	fi

load-image: build
	@if kubectl config current-context | grep -q minikube; then \
		minikube image load $(APP_NAME):$(IMAGE_TAG); \
	elif command -v kind >/dev/null 2>&1; then \
		kind load docker-image $(APP_NAME):$(IMAGE_TAG) --name devops-cluster; \
	fi

deploy: load-image
	kubectl apply -f k8s/namespace.yaml
	kubectl apply -f k8s/configmap.yaml
	kubectl apply -f k8s/deployment.yaml
	kubectl apply -f k8s/service.yaml
	kubectl rollout status deployment/$(APP_NAME) -n $(NAMESPACE) --timeout=120s

monitoring-install:
	kubectl apply -f monitoring/namespace.yaml
	helm repo add prometheus-community https://prometheus-community.github.io/helm-charts
	helm repo update
	helm upgrade --install $(HELM_RELEASE) prometheus-community/kube-prometheus-stack \
		--namespace $(MONITORING_NS) \
		-f monitoring/kube-prometheus-values.yaml \
		--wait --timeout 10m
	kubectl apply -f monitoring/servicemonitor.yaml
	kubectl apply -f monitoring/grafana-dashboard-configmap.yaml

status:
	kubectl get all -n $(NAMESPACE)
	kubectl get pods,svc,servicemonitor -n $(MONITORING_NS)

logs:
	kubectl logs -n $(NAMESPACE) -l app=$(APP_NAME) --tail=100

grafana-password:
	@kubectl get secret -n $(MONITORING_NS) $(HELM_RELEASE)-grafana -o jsonpath="{.data.admin-password}" | base64 --decode && echo ""

port-forward-app:
	kubectl port-forward -n $(NAMESPACE) svc/devops-flask-service 8080:80

port-forward-prometheus:
	kubectl port-forward -n $(MONITORING_NS) svc/$(HELM_RELEASE)-kube-prometheus-prometheus 9090:9090

port-forward-grafana:
	kubectl port-forward -n $(MONITORING_NS) svc/$(HELM_RELEASE)-grafana 3000:80

clean:
	docker rm -f $(APP_NAME) 2>/dev/null || true
	kubectl delete -f monitoring/servicemonitor.yaml --ignore-not-found
	kubectl delete -f monitoring/grafana-dashboard-configmap.yaml --ignore-not-found
	helm uninstall $(HELM_RELEASE) -n $(MONITORING_NS) || true
	kubectl delete -f k8s/ --ignore-not-found
	kubectl delete -f monitoring/namespace.yaml --ignore-not-found
