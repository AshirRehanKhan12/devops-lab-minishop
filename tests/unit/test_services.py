from unittest.mock import Mock, patch

import pytest
import requests

from app_common.db import get_connection
from services.gateway.app import create_app as create_gateway_app
from services.catalog.app import create_app as create_catalog_app
from services.inventory.app import create_app as create_inventory_app
from services.orders.app import create_app as create_orders_app


def test_catalog_health_and_database_readiness():
    client = create_catalog_app().test_client()
    assert client.get("/healthz").status_code == 200
    with patch("services.catalog.app.check_database", return_value=False):
        assert client.get("/readyz").status_code == 503


def test_database_password_must_be_supplied(monkeypatch):
    monkeypatch.delenv("DB_PASSWORD", raising=False)
    with pytest.raises(KeyError, match="DB_PASSWORD"):
        get_connection()


def test_inventory_rejects_non_positive_quantity():
    client = create_inventory_app().test_client()
    response = client.post(
        "/reserve", json={"product_id": 1, "quantity": 0}
    )
    assert response.status_code == 400
    assert response.json["error"]


def test_order_validates_payload_before_calling_dependencies():
    client = create_orders_app().test_client()
    with patch("services.orders.app.requests.get") as catalog_get:
        response = client.post(
            "/orders", json={"product_id": 1, "quantity": 21}
        )
    assert response.status_code == 400
    catalog_get.assert_not_called()


def test_order_coordinates_catalog_inventory_and_database():
    client = create_orders_app().test_client()
    product_response = Mock(status_code=200)
    product_response.json.return_value = {
        "id": 1,
        "name": "Desk Lamp",
        "price_cents": 2499,
    }
    reserve_response = Mock(status_code=200)
    saved_order = {
        "id": 7,
        "product_id": 1,
        "product_name": "Desk Lamp",
        "quantity": 2,
        "total_cents": 4998,
    }
    with (
        patch("services.orders.app.requests.get", return_value=product_response) as catalog_get,
        patch("services.orders.app.requests.post", return_value=reserve_response) as inventory_post,
        patch("services.orders.app.execute_returning_one", return_value=saved_order) as save_order,
    ):
        response = client.post(
            "/orders", json={"product_id": 1, "quantity": 2}
        )
    assert response.status_code == 201
    assert response.json["total_cents"] == 4998
    catalog_get.assert_called_once()
    inventory_post.assert_called_once()
    save_order.assert_called_once()


def test_order_reports_insufficient_stock():
    client = create_orders_app().test_client()
    product_response = Mock(status_code=200)
    product_response.json.return_value = {
        "id": 1,
        "name": "Desk Lamp",
        "price_cents": 2499,
    }
    reserve_response = Mock(status_code=409)
    with (
        patch("services.orders.app.requests.get", return_value=product_response),
        patch("services.orders.app.requests.post", return_value=reserve_response),
        patch("services.orders.app.execute_returning_one") as save_order,
    ):
        response = client.post("/orders", json={"product_id": 1, "quantity": 1})
    assert response.status_code == 409
    save_order.assert_not_called()


def test_gateway_is_healthy():
    client = create_gateway_app().test_client()
    assert client.get("/healthz").status_code == 200


def test_gateway_reports_catalog_outage():
    client = create_gateway_app().test_client()
    with patch("services.gateway.app.requests.get", side_effect=requests.ConnectionError):
        assert client.get("/api/products").status_code == 503
