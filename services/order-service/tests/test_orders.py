
import pytest

from app.main import get_customer_id


def authenticate(client, customer_id=42):
    app = __import__("app.main", fromlist=["app"]).app

    app.dependency_overrides[get_customer_id] = (
        lambda: customer_id
    )

    return client


def test_health_check(client):
    response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {
        "status": "healthy",
        "service": "order-service"
    }


def test_create_order(client, monkeypatch):
    authenticate(client)

    async def fake_get_product_price(product_id):
        assert product_id == 2
        return 65000.0

    async def fake_publish_order_created(order):
        return None

    monkeypatch.setattr(
        "app.main.get_product_price",
        fake_get_product_price
    )

    monkeypatch.setattr(
        "app.main.publish_order_created",
        fake_publish_order_created
    )

    response = client.post(
        "/orders",
        json={
            "product_id": 2,
            "quantity": 2
        }
    )

    assert response.status_code == 201

    data = response.json()

    assert data["user_id"] == 42
    assert data["product_id"] == 2
    assert data["quantity"] == 2
    assert data["total_price"] == 130000.0
    assert data["status"] == "pending"


def test_create_order_calculates_total_price(client, monkeypatch):
    authenticate(client)

    async def fake_get_product_price(product_id):
        return 100.0

    async def fake_publish_order_created(order):
        return None

    monkeypatch.setattr(
        "app.main.get_product_price",
        fake_get_product_price
    )

    monkeypatch.setattr(
        "app.main.publish_order_created",
        fake_publish_order_created
    )

    response = client.post(
        "/orders",
        json={
            "product_id": 5,
            "quantity": 3
        }
    )

    assert response.status_code == 201
    assert response.json()["total_price"] == 300.0


@pytest.mark.parametrize(
    "order_data",
    [
        {"product_id": 0, "quantity": 2},
        {"product_id": 2, "quantity": 0},
        {"product_id": -1, "quantity": 2},
        {"product_id": 2, "quantity": -1},
    ]
)
def test_create_order_with_invalid_data(client, order_data):
    authenticate(client)

    response = client.post(
        "/orders",
        json=order_data
    )

    assert response.status_code == 422


def test_get_customer_orders(client, monkeypatch):
    authenticate(client)

    async def fake_get_product_price(product_id):
        return 100.0

    async def fake_publish_order_created(order):
        return None

    monkeypatch.setattr(
        "app.main.get_product_price",
        fake_get_product_price
    )

    monkeypatch.setattr(
        "app.main.publish_order_created",
        fake_publish_order_created
    )

    client.post(
        "/orders",
        json={"product_id": 2, "quantity": 2}
    )

    response = client.get("/orders")

    assert response.status_code == 200
    assert len(response.json()) == 1
    assert response.json()[0]["user_id"] == 42


def test_get_specific_order(client, monkeypatch):
    authenticate(client)

    async def fake_get_product_price(product_id):
        return 100.0

    async def fake_publish_order_created(order):
        return None

    monkeypatch.setattr(
        "app.main.get_product_price",
        fake_get_product_price
    )

    monkeypatch.setattr(
        "app.main.publish_order_created",
        fake_publish_order_created
    )

    create_response = client.post(
        "/orders",
        json={"product_id": 2, "quantity": 1}
    )

    order_id = create_response.json()["id"]

    response = client.get(f"/orders/{order_id}")

    assert response.status_code == 200
    assert response.json()["id"] == order_id


def test_customer_cannot_access_another_customers_order(
    client,
    monkeypatch
):
    authenticate(client, customer_id=42)

    async def fake_get_product_price(product_id):
        return 100.0

    async def fake_publish_order_created(order):
        return None

    monkeypatch.setattr(
        "app.main.get_product_price",
        fake_get_product_price
    )

    monkeypatch.setattr(
        "app.main.publish_order_created",
        fake_publish_order_created
    )

    create_response = client.post(
        "/orders",
        json={"product_id": 2, "quantity": 1}
    )

    order_id = create_response.json()["id"]

    authenticate(client, customer_id=99)

    response = client.get(f"/orders/{order_id}")

    assert response.status_code == 404


def test_get_orders_without_authentication(client):
    response = client.get("/orders")

    assert response.status_code == 401
    assert response.json()["detail"] == (
        "Authentication token is required"
    )
