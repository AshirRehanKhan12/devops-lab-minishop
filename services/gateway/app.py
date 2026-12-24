import os

import requests
from flask import Flask, jsonify, render_template, request

from app_common.metrics import instrument


def create_app():
    app = Flask(__name__)
    instrument(app, "gateway")
    catalog_url = os.getenv("CATALOG_URL", "http://localhost:8001")
    orders_url = os.getenv("ORDERS_URL", "http://localhost:8003")

    @app.get("/healthz")
    def health():
        return {"status": "ok"}

    @app.get("/")
    def storefront():
        return render_template("index.html")

    @app.get("/api/products")
    def products():
        try:
            response = requests.get(f"{catalog_url}/products", timeout=3)
            response.raise_for_status()
        except requests.RequestException:
            return {"error": "catalog service unavailable"}, 503
        return jsonify(response.json())

    @app.post("/api/orders")
    def create_order():
        try:
            response = requests.post(
                f"{orders_url}/orders",
                json=request.get_json(silent=True),
                timeout=8,
            )
        except requests.RequestException:
            return {"error": "order service unavailable"}, 503
        return jsonify(response.json()), response.status_code

    return app


app = create_app()


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=8000)
