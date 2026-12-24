from flask import Flask, jsonify

from app_common.db import check_database, query_all, query_one
from app_common.metrics import instrument


def create_app():
    app = Flask(__name__)
    instrument(app, "catalog")

    @app.get("/healthz")
    def health():
        return {"status": "ok"}

    @app.get("/readyz")
    def ready():
        if not check_database():
            return {"status": "unavailable"}, 503
        return {"status": "ready"}

    @app.get("/products")
    def products():
        rows = query_all(
            "SELECT id, name, description, price_cents FROM products ORDER BY id"
        )
        return jsonify(rows)

    @app.get("/products/<int:product_id>")
    def product(product_id):
        row = query_one(
            "SELECT id, name, description, price_cents FROM products WHERE id = %s",
            (product_id,),
        )
        if row is None:
            return {"error": "product not found"}, 404
        return jsonify(row)

    return app


app = create_app()


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=8001)
