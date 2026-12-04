"""Automated unit tests for the Flask DevOps application."""

from __future__ import annotations

import logging

from prometheus_client import CollectorRegistry
import pytest

from app.main import create_app


@pytest.fixture()
def client():
    """Provide a Flask test client with an isolated Prometheus registry."""
    registry = CollectorRegistry()
    flask_app = create_app(
        config={
            "TESTING": True,
            "PROPAGATE_EXCEPTIONS": False,
            "APP_NAME": "DevOps Test App",
            "APP_VERSION": "1.2.3-test",
            "APP_ENV": "test",
        },
        registry=registry,
    )
    return flask_app.test_client()


def test_home_page_returns_app_name_and_status(client):
    """Home page should return HTTP 200 with app name and healthy status."""
    response = client.get("/")
    body = response.get_data(as_text=True)

    assert response.status_code == 200
    assert "DevOps Test App" in body
    assert "Healthy" in body
    assert "1.2.3-test" in body


def test_health_endpoint_returns_healthy_json(client):
    """Health endpoint should return HTTP 200 and structured JSON payload."""
    response = client.get("/health")
    data = response.get_json()

    assert response.status_code == 200
    assert data["status"] == "healthy"
    assert data["app_name"] == "DevOps Test App"
    assert data["version"] == "1.2.3-test"
    assert data["environment"] == "test"
    assert isinstance(data["uptime_seconds"], float)
    assert data["uptime_seconds"] >= 0.0


def test_api_info_endpoint_returns_metadata(client):
    """Info endpoint should return application runtime details as JSON."""
    response = client.get("/api/info")
    data = response.get_json()

    assert response.status_code == 200
    assert data["app_name"] == "DevOps Test App"
    assert data["version"] == "1.2.3-test"
    assert data["environment"] == "test"
    assert data["status"] == "running"
    assert "python_version" in data
    assert "timestamp" in data
    assert "/metrics" in data["endpoints"]


def test_metrics_endpoint_exposes_prometheus_metrics(client):
    """Metrics endpoint should expose Prometheus counters, histogram, and uptime gauge."""
    client.get("/health")
    client.get("/api/info")

    response = client.get("/metrics")
    payload = response.get_data(as_text=True)

    assert response.status_code == 200
    assert "text/plain" in response.content_type
    assert "http_requests_total" in payload
    assert "http_request_duration_seconds_bucket" in payload
    assert "app_uptime_seconds" in payload
    assert "app_info" in payload
    assert 'method="GET",route="/health",status="200"' in payload


def test_404_error_handling_and_status_metrics(client):
    """Unknown routes should return JSON 404 and increment 404 Prometheus metrics."""
    missing = client.get("/non-existent-route")
    err_json = missing.get_json()

    assert missing.status_code == 404
    assert err_json["error"] == "Not Found"
    assert err_json["status_code"] == 404
    assert err_json["path"] == "/non-existent-route"

    metrics_payload = client.get("/metrics").get_data(as_text=True)
    assert 'method="GET",route="unmatched",status="404"' in metrics_payload


def test_405_method_not_allowed_handling(client):
    """Unsupported HTTP methods should return JSON 405."""
    response = client.post("/health")
    data = response.get_json()

    assert response.status_code == 405
    assert data["error"] == "Method Not Allowed"
    assert data["status_code"] == 405


def test_unhandled_exception_returns_500_json():
    """Unhandled exceptions should be caught by the global 500 error handler."""
    registry = CollectorRegistry()
    flask_app = create_app(
        config={"TESTING": False, "PROPAGATE_EXCEPTIONS": False},
        registry=registry,
    )

    @flask_app.get("/boom")
    def trigger_boom():
        raise RuntimeError("Simulated failure")

    test_client = flask_app.test_client()
    response = test_client.get("/boom")
    data = response.get_json()

    assert response.status_code == 500
    assert data["error"] == "Internal Server Error"
    assert data["status_code"] == 500

    metrics_payload = test_client.get("/metrics").get_data(as_text=True)
    assert 'method="GET",route="/boom",status="500"' in metrics_payload


def test_custom_request_logging_emits_structured_record(client, caplog):
    """Requests should emit structured log entries with method, path, and status."""
    logger = logging.getLogger("devops_flask_app")
    logger.propagate = True
    try:
        with caplog.at_level(logging.INFO, logger="devops_flask_app"):
            response = client.get("/api/info")
        assert response.status_code == 200
        assert any("method=GET path=/api/info" in rec.message and "status=200" in rec.message for rec in caplog.records)
    finally:
        logger.propagate = False
