import os

import requests
from flask import Flask, jsonify, request

from app_common.db import check_database, execute_returning_one, query_all
from app_common.metrics import instrument


def create_app():
    app = Flask(__name__)
    instrument(app, "orders")
    catalog_url = os.getenv("CATALOG_URL", "http://localhost:8001")
    inventory_url = os.getenv("INVENTORY_URL", "http://localhost:8002")

    @app.get("/healthz")
    def health():
        return {"status": "ok"}

    @app.get("/readyz")
    def ready():
        if not check_database():
            return {"status": "unavailable"}, 503
        return {"status": "ready"}

    @app.get("/orders")
    def orders():
        rows = query_all(
            """
            SELECT id, product_id, product_name, quantity, total_cents, created_at
            FROM orders ORDER BY id DESC LIMIT 50
            """
        )
        return jsonify(rows)

    @app.post("/orders")
    def create_order():
        payload = request.get_json(silent=True)
        if not isinstance(payload, dict):
            return {"error": "JSON object required"}, 400
        product_id = payload.get("product_id")
        quantity = payload.get("quantity", 1)
        if (
            not isinstance(product_id, int)
            or isinstance(product_id, bool)
            or product_id <= 0
            or not isinstance(quantity, int)
            or isinstance(quantity, bool)
            or quantity <= 0
            or quantity > 20
        ):
            return {"error": "positive product_id and quantity (maximum 20) required"}, 400

        try:
            product_response = requests.get(
                f"{catalog_url}/products/{product_id}", timeout=3
            )
            if product_response.status_code == 404:
                return {"error": "product not found"}, 404
            product_response.raise_for_status()
            product = product_response.json()

            reservation = requests.post(
                f"{inventory_url}/reserve",
                json={"product_id": product_id, "quantity": quantity},
                timeout=3,
            )
            if reservation.status_code == 409:
                return {"error": "insufficient stock"}, 409
            reservation.raise_for_status()
        except requests.RequestException:
            return {"error": "catalog or inventory service unavailable"}, 503

        order = execute_returning_one(
            """
            INSERT INTO orders (product_id, product_name, quantity, total_cents)
            VALUES (%s, %s, %s, %s)
            RETURNING id, product_id, product_name, quantity, total_cents, created_at
            """,
            (
                product_id,
                product["name"],
                quantity,
                product["price_cents"] * quantity,
            ),
        )
        return jsonify(order), 201

    return app


app = create_app()


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=8003)
