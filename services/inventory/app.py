from flask import Flask, jsonify, request

from app_common.db import check_database, execute_returning_one, query_one
from app_common.metrics import instrument


def create_app():
    app = Flask(__name__)
    instrument(app, "inventory")

    @app.get("/healthz")
    def health():
        return {"status": "ok"}

    @app.get("/readyz")
    def ready():
        if not check_database():
            return {"status": "unavailable"}, 503
        return {"status": "ready"}

    @app.get("/stock/<int:product_id>")
    def stock(product_id):
        row = query_one(
            "SELECT product_id, available FROM inventory WHERE product_id = %s",
            (product_id,),
        )
        if row is None:
            return {"error": "product not found"}, 404
        return jsonify(row)

    @app.post("/reserve")
    def reserve():
        payload = request.get_json(silent=True)
        if not isinstance(payload, dict):
            return {"error": "JSON object required"}, 400
        product_id = payload.get("product_id")
        quantity = payload.get("quantity")
        if (
            not isinstance(product_id, int)
            or isinstance(product_id, bool)
            or product_id <= 0
            or not isinstance(quantity, int)
            or isinstance(quantity, bool)
            or quantity <= 0
        ):
            return {"error": "positive integer product_id and quantity required"}, 400

        row = execute_returning_one(
            """
            UPDATE inventory
            SET available = available - %s
            WHERE product_id = %s AND available >= %s
            RETURNING product_id, available
            """,
            (quantity, product_id, quantity),
        )
        if row is None:
            return {"error": "product not found or insufficient stock"}, 409
        return jsonify(row), 200

    return app


app = create_app()


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=8002)
