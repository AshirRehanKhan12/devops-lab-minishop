import time

from flask import Flask, Response, request
from prometheus_client import CONTENT_TYPE_LATEST, Counter, Histogram, generate_latest

REQUEST_COUNT = Counter(
    "http_requests_total",
    "Total HTTP requests",
    ("service", "method", "endpoint", "status"),
)
REQUEST_LATENCY = Histogram(
    "http_request_duration_seconds",
    "HTTP request latency in seconds",
    ("service", "method", "endpoint"),
    buckets=(0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1, 2.5, 5),
)


def instrument(app: Flask, service_name: str) -> None:
    @app.before_request
    def start_timer():
        request._metrics_start = time.perf_counter()

    @app.after_request
    def record_request(response):
        if request.endpoint != "metrics":
            endpoint = request.endpoint or "unknown"
            REQUEST_COUNT.labels(
                service_name, request.method, endpoint, str(response.status_code)
            ).inc()
            elapsed = time.perf_counter() - request._metrics_start
            REQUEST_LATENCY.labels(service_name, request.method, endpoint).observe(
                elapsed
            )
        return response

    @app.get("/metrics", endpoint="metrics")
    def metrics():
        return Response(generate_latest(), mimetype=CONTENT_TYPE_LATEST)
