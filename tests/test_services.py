"""Tests each service alone. Calls to other services are replaced by fakes."""

import json
import logging

import httpx
import pytest
from fastapi.testclient import TestClient

import common
from catalog.main import app as catalog_app
from frontend import main as frontend
from orders import main as orders
from payment.main import app as payment_app


def fake_service(handler):
    """An HTTP client that gets its answers from `handler`, without a network."""
    return httpx.AsyncClient(
        base_url="http://fake", transport=httpx.MockTransport(handler))


def times_out(request):
    raise httpx.ReadTimeout("too slow", request=request)


def is_down(request):
    raise httpx.ConnectError("refused", request=request)


ORDER = {"product_id": 1, "quantity": 2, "unit_price_cents": 4500}


@pytest.mark.parametrize("name, app", [
    ("frontend", frontend.app), ("catalog", catalog_app),
    ("orders", orders.app), ("payment", payment_app)])
def test_health(name, app):
    response = TestClient(app).get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok", "service": name}


def test_catalog_products():
    client = TestClient(catalog_app)
    assert len(client.get("/products").json()) == 5
    assert client.get("/products/1").json()["name"] == "Keyboard"
    assert client.get("/products/99").status_code == 404


def test_payment():
    client = TestClient(payment_app)
    good = client.post("/payments", json={"order_id": "a", "amount_cents": 100})
    assert good.json()["status"] == "accepted"
    bad = client.post("/payments", json={"order_id": "a", "amount_cents": 0})
    assert bad.status_code == 422


def test_order_is_paid(monkeypatch):
    received = []

    def accept(request):
        received.append(json.loads(request.content))
        return httpx.Response(200, json={"status": "accepted"})

    monkeypatch.setattr(orders, "payment", fake_service(accept))
    client = TestClient(orders.app)
    order = client.post("/orders", json=ORDER)
    assert order.status_code == 201
    assert order.json()["status"] == "paid"
    assert received == [{"order_id": order.json()["id"], "amount_cents": 9000}]
    assert client.get(f"/orders/{order.json()['id']}").json() == order.json()
    assert client.get("/orders/unknown").status_code == 404


@pytest.mark.parametrize("payment, expected", [
    (times_out, 504), (is_down, 502), (lambda request: httpx.Response(500), 502)])
def test_order_when_payment_fails(monkeypatch, payment, expected):
    monkeypatch.setattr(orders, "payment", fake_service(payment))
    orders.orders.clear()
    assert TestClient(orders.app).post("/orders", json=ORDER).status_code == expected
    assert [order["status"] for order in orders.orders.values()] == ["payment_failed"]


def test_old_orders_are_removed(monkeypatch):
    monkeypatch.setattr(orders, "payment", fake_service(lambda r: httpx.Response(200, json={})))
    monkeypatch.setattr(orders, "MAX_ORDERS", 2)
    orders.orders.clear()
    client = TestClient(orders.app)
    ids = [client.post("/orders", json=ORDER).json()["id"] for _ in range(3)]
    assert list(orders.orders) == ids[1:]


def test_frontend_page():
    response = TestClient(frontend.app).get("/")
    assert response.status_code == 200
    assert "<title>KubeShop</title>" in response.text


def test_frontend_uses_catalog_price_and_request_id(monkeypatch):
    received = []

    def fake_orders(request):
        received.append((request.headers["X-Request-ID"], json.loads(request.content)))
        return httpx.Response(201, json={"status": "paid"})

    monkeypatch.setattr(frontend, "catalog", fake_service(
        lambda request: httpx.Response(200, json={"id": 1, "price_cents": 4500})))
    monkeypatch.setattr(frontend, "orders", fake_service(fake_orders))
    response = TestClient(frontend.app).post(
        "/api/orders", json={"product_id": 1, "quantity": 2, "unit_price_cents": 1},
        headers={"X-Request-ID": "test-id"})
    assert response.status_code == 201
    assert response.headers["X-Request-ID"] == "test-id"
    assert received == [("test-id", ORDER)]


def test_frontend_errors(monkeypatch):
    client = TestClient(frontend.app)
    purchase = {"product_id": 99, "quantity": 1}
    assert client.post("/api/orders", json={**purchase, "quantity": 0}).status_code == 422

    monkeypatch.setattr(frontend, "catalog", fake_service(
        lambda request: httpx.Response(404, json={"detail": "product not found"})))
    response = client.post("/api/orders", json=purchase)
    assert (response.status_code, response.json()["detail"]) == (404, "product not found")

    monkeypatch.setattr(frontend, "catalog", fake_service(is_down))
    assert client.get("/api/products").status_code == 502


def test_unexpected_error_returns_500_and_is_logged(capsys):
    app = common.create_app("broken")

    @app.get("/crash")
    async def crash():
        raise ValueError("bug")

    assert TestClient(app).get("/crash").status_code == 500
    lines = [json.loads(line) for line in capsys.readouterr().out.splitlines()]
    assert "ValueError: bug" in lines[0]["exception"]
    assert lines[1]["status"] == 500 and lines[1]["level"] == "ERROR"
    assert lines[0]["request_id"] == lines[1]["request_id"] != "-"


def test_log_line_is_json():
    record = logging.makeLogRecord(
        {"msg": 'said "hi"\nbye', "levelname": "INFO", "data": {"status": 200}})
    line = common.JsonFormatter("catalog").format(record)
    assert "\n" not in line
    entry = json.loads(line)
    assert (entry["service"], entry["status"]) == ("catalog", 200)
