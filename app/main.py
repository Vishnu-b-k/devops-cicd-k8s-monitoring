"""Production-ready Flask application with Prometheus instrumentation and logging."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
import logging
import os
import platform
import socket
import sys
import time
from typing import Any

from flask import Flask, Response, g, jsonify, render_template_string, request
from prometheus_client import (
    CONTENT_TYPE_LATEST,
    REGISTRY,
    CollectorRegistry,
    Counter,
    Gauge,
    Histogram,
    Info,
    generate_latest,
)
from werkzeug.exceptions import HTTPException

HOME_TEMPLATE = """<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>{{ app_name }}</title>
  <style>
    :root {
      --bg: #0f172a;
      --card: #1e293b;
      --border: #334155;
      --text: #f8fafc;
      --muted: #94a3b8;
      --accent: #38bdf8;
      --ok: #22c55e;
    }
    * { box-sizing: border-box; margin: 0; padding: 0; }
    body {
      font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
      background: var(--bg);
      color: var(--text);
      min-height: 100vh;
      display: flex;
      align-items: center;
      justify-content: center;
      padding: 24px;
    }
    .card {
      background: var(--card);
      border: 1px solid var(--border);
      border-radius: 14px;
      max-width: 680px;
      width: 100%;
      padding: 32px;
      box-shadow: 0 20px 50px rgba(0, 0, 0, 0.35);
    }
    .header {
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 16px;
      margin-bottom: 24px;
      flex-wrap: wrap;
    }
    h1 { font-size: 1.6rem; font-weight: 700; }
    .badge {
      background: rgba(34, 197, 94, 0.15);
      color: var(--ok);
      border: 1px solid rgba(34, 197, 94, 0.4);
      padding: 6px 14px;
      border-radius: 999px;
      font-size: 0.85rem;
      font-weight: 600;
    }
    .subtitle {
      color: var(--muted);
      margin-bottom: 24px;
      line-height: 1.5;
    }
    .grid {
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(180px, 1fr));
      gap: 14px;
      margin-bottom: 24px;
    }
    .metric-box {
      background: rgba(15, 23, 42, 0.65);
      border: 1px solid var(--border);
      border-radius: 10px;
      padding: 14px;
    }
    .label { font-size: 0.75rem; color: var(--muted); text-transform: uppercase; letter-spacing: 0.05em; }
    .value { font-size: 1.05rem; font-weight: 600; margin-top: 6px; word-break: break-word; }
    .endpoints h2 { font-size: 1rem; margin-bottom: 12px; color: var(--muted); }
    .links { display: flex; flex-wrap: wrap; gap: 10px; }
    .links a {
      color: var(--accent);
      text-decoration: none;
      border: 1px solid var(--border);
      background: rgba(56, 189, 248, 0.08);
      padding: 8px 14px;
      border-radius: 8px;
      font-size: 0.9rem;
      font-family: monospace;
    }
    .links a:hover { background: rgba(56, 189, 248, 0.18); }
  </style>
</head>
<body>
  <main class="card">
    <div class="header">
      <h1>{{ app_name }}</h1>
      <span class="badge">Status: {{ status }}</span>
    </div>
    <p class="subtitle">
      Containerized Python Flask microservice with automated CI/CD, Kubernetes orchestration,
      and Prometheus &amp; Grafana observability.
    </p>
    <div class="grid">
      <div class="metric-box">
        <div class="label">Version</div>
        <div class="value">{{ version }}</div>
      </div>
      <div class="metric-box">
        <div class="label">Environment</div>
        <div class="value">{{ environment }}</div>
      </div>
      <div class="metric-box">
        <div class="label">Host / Pod</div>
        <div class="value">{{ hostname }}</div>
      </div>
      <div class="metric-box">
        <div class="label">Uptime</div>
        <div class="value">{{ uptime_seconds }}s</div>
      </div>
    </div>
    <section class="endpoints">
      <h2>Available Endpoints</h2>
      <div class="links">
        <a href="/health">/health</a>
        <a href="/api/info">/api/info</a>
        <a href="/metrics">/metrics</a>
      </div>
    </section>
  </main>
</body>
</html>
"""


@dataclass
class MetricsBundle:
    """Container for Prometheus metrics bound to a specific registry."""

    registry: CollectorRegistry
    http_requests_total: Counter
    http_request_duration_seconds: Histogram
    app_uptime_seconds: Gauge
    app_info: Info


_DEFAULT_METRICS: MetricsBundle | None = None


def _build_metrics(registry: CollectorRegistry, app_name: str, version: str, environment: str) -> MetricsBundle:
    """Create Prometheus collectors on the supplied registry."""
    requests_total = Counter(
        "http_requests_total",
        "Total number of HTTP requests processed",
        ["method", "route", "status"],
        registry=registry,
    )
    request_duration = Histogram(
        "http_request_duration_seconds",
        "HTTP request latency in seconds",
        ["method", "route"],
        buckets=(0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1.0, 2.5, 5.0),
        registry=registry,
    )
    uptime_gauge = Gauge(
        "app_uptime_seconds",
        "Application uptime in seconds",
        registry=registry,
    )
    info_metric = Info(
        "app",
        "Application build and runtime metadata",
        registry=registry,
    )
    info_metric.info(
        {
            "app_name": app_name,
            "version": version,
            "environment": environment,
        }
    )
    return MetricsBundle(
        registry=registry,
        http_requests_total=requests_total,
        http_request_duration_seconds=request_duration,
        app_uptime_seconds=uptime_gauge,
        app_info=info_metric,
    )


def _get_default_metrics(app_name: str, version: str, environment: str) -> MetricsBundle:
    """Return a singleton MetricsBundle registered on the default Prometheus REGISTRY."""
    global _DEFAULT_METRICS
    if _DEFAULT_METRICS is None:
        _DEFAULT_METRICS = _build_metrics(REGISTRY, app_name, version, environment)
    else:
        _DEFAULT_METRICS.app_info.info(
            {
                "app_name": app_name,
                "version": version,
                "environment": environment,
            }
        )
    return _DEFAULT_METRICS


def _configure_logging(log_level: str) -> logging.Logger:
    """Configure structured request logging to stdout."""
    logger = logging.getLogger("devops_flask_app")
    numeric_level = getattr(logging, log_level.upper(), logging.INFO)
    logger.setLevel(numeric_level)

    if not logger.handlers:
        handler = logging.StreamHandler(sys.stdout)
        formatter = logging.Formatter(
            "%(asctime)s | %(levelname)s | %(name)s | %(message)s",
            datefmt="%Y-%m-%dT%H:%M:%SZ",
        )
        handler.setFormatter(formatter)
        logger.addHandler(handler)

    logger.propagate = False
    return logger


def create_app(
    config: dict[str, Any] | None = None,
    registry: CollectorRegistry | None = None,
) -> Flask:
    """Application factory creating and configuring the Flask app instance."""
    app = Flask(__name__)

    app_name = os.getenv("APP_NAME", "DevOps Automation Flask App")
    app_version = os.getenv("APP_VERSION", "1.0.0")
    app_env = os.getenv("APP_ENV", "development")
    log_level = os.getenv("LOG_LEVEL", "INFO")

    app.config.update(
        APP_NAME=app_name,
        APP_VERSION=app_version,
        APP_ENV=app_env,
        LOG_LEVEL=log_level,
        START_TIME=time.time(),
    )
    if config:
        app.config.update(config)

    logger = _configure_logging(str(app.config["LOG_LEVEL"]))
    metrics = (
        _build_metrics(
            registry,
            str(app.config["APP_NAME"]),
            str(app.config["APP_VERSION"]),
            str(app.config["APP_ENV"]),
        )
        if registry is not None
        else _get_default_metrics(
            str(app.config["APP_NAME"]),
            str(app.config["APP_VERSION"]),
            str(app.config["APP_ENV"]),
        )
    )
    app.extensions["metrics"] = metrics

    def current_uptime() -> float:
        return round(max(0.0, time.time() - float(app.config["START_TIME"])), 3)

    @app.before_request
    def start_request_timer() -> None:
        g.request_start_time = time.perf_counter()

    @app.after_request
    def record_metrics_and_log(response: Response) -> Response:
        start_time = getattr(g, "request_start_time", None)
        duration_seconds = (
            max(0.0, time.perf_counter() - start_time) if start_time is not None else 0.0
        )
        # Use route pattern to prevent unbounded label cardinality on 404 probes
        # and avoid colliding with Kubernetes ServiceMonitor's target 'endpoint' label.
        route = request.url_rule.rule if request.url_rule else "unmatched"
        status_code = str(response.status_code)

        metrics.http_requests_total.labels(
            method=request.method,
            route=route,
            status=status_code,
        ).inc()
        metrics.http_request_duration_seconds.labels(
            method=request.method,
            route=route,
        ).observe(duration_seconds)

        logger.info(
            "method=%s path=%s route=%s status=%s duration_ms=%.2f remote_addr=%s",
            request.method,
            request.path,
            route,
            status_code,
            duration_seconds * 1000.0,
            request.remote_addr or "unknown",
        )
        return response

    @app.get("/")
    def home() -> str:
        return render_template_string(
            HOME_TEMPLATE,
            app_name=app.config["APP_NAME"],
            status="Healthy",
            version=app.config["APP_VERSION"],
            environment=app.config["APP_ENV"],
            hostname=socket.gethostname(),
            uptime_seconds=current_uptime(),
        )

    @app.get("/health")
    def health() -> tuple[Response, int]:
        uptime = current_uptime()
        metrics.app_uptime_seconds.set(uptime)
        return (
            jsonify(
                {
                    "status": "healthy",
                    "app_name": app.config["APP_NAME"],
                    "version": app.config["APP_VERSION"],
                    "environment": app.config["APP_ENV"],
                    "hostname": socket.gethostname(),
                    "uptime_seconds": uptime,
                }
            ),
            200,
        )

    @app.get("/api/info")
    def api_info() -> tuple[Response, int]:
        uptime = current_uptime()
        return (
            jsonify(
                {
                    "app_name": app.config["APP_NAME"],
                    "version": app.config["APP_VERSION"],
                    "environment": app.config["APP_ENV"],
                    "status": "running",
                    "hostname": socket.gethostname(),
                    "python_version": platform.python_version(),
                    "uptime_seconds": uptime,
                    "timestamp": datetime.now(timezone.utc).isoformat(),
                    "endpoints": ["/", "/health", "/api/info", "/metrics"],
                }
            ),
            200,
        )

    @app.get("/metrics")
    def prometheus_metrics() -> Response:
        metrics.app_uptime_seconds.set(current_uptime())
        payload = generate_latest(metrics.registry)
        return Response(payload, status=200, mimetype=CONTENT_TYPE_LATEST)

    @app.errorhandler(404)
    def handle_not_found(err: HTTPException) -> tuple[Response, int]:
        logger.warning("404 Not Found: path=%s method=%s", request.path, request.method)
        return (
            jsonify(
                {
                    "error": "Not Found",
                    "message": f"The requested path '{request.path}' was not found.",
                    "status_code": 404,
                    "path": request.path,
                }
            ),
            404,
        )

    @app.errorhandler(405)
    def handle_method_not_allowed(err: HTTPException) -> tuple[Response, int]:
        logger.warning("405 Method Not Allowed: path=%s method=%s", request.path, request.method)
        return (
            jsonify(
                {
                    "error": "Method Not Allowed",
                    "message": f"Method '{request.method}' is not allowed for '{request.path}'.",
                    "status_code": 405,
                    "path": request.path,
                }
            ),
            405,
        )

    @app.errorhandler(Exception)
    def handle_unexpected_error(err: Exception) -> tuple[Response, int]:
        if isinstance(err, HTTPException):
            code = err.code or 500
            return (
                jsonify(
                    {
                        "error": err.name,
                        "message": err.description,
                        "status_code": code,
                        "path": request.path,
                    }
                ),
                code,
            )

        logger.exception("Unhandled exception on path=%s: %s", request.path, err)
        return (
            jsonify(
                {
                    "error": "Internal Server Error",
                    "message": "An unexpected internal error occurred.",
                    "status_code": 500,
                    "path": request.path,
                }
            ),
            500,
        )

    return app


app = create_app()

if __name__ == "__main__":
    port = int(os.getenv("PORT", "5000"))
    app.run(host="0.0.0.0", port=port)
