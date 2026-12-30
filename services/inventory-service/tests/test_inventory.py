from app.models import Inventory


def test_health_check(client):
    response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {
        "status": "healthy",
        "service": "inventory-service",
    }


def test_create_inventory(client):
    response = client.post(
        "/inventory",
        json={
            "product_id": 1,
            "stock_quantity": 20,
        },
    )

    assert response.status_code == 201

    data = response.json()
    assert data["product_id"] == 1
    assert data["stock_quantity"] == 20
    assert data["reserved_quantity"] == 0


def test_duplicate_inventory_returns_conflict(client):
    client.post(
        "/inventory",
        json={"product_id": 1, "stock_quantity": 20},
    )

    response = client.post(
        "/inventory",
        json={"product_id": 1, "stock_quantity": 30},
    )

    assert response.status_code == 409


def test_get_all_inventory(client):
    client.post(
        "/inventory",
        json={"product_id": 1, "stock_quantity": 20},
    )
    client.post(
        "/inventory",
        json={"product_id": 2, "stock_quantity": 15},
    )

    response = client.get("/inventory")

    assert response.status_code == 200
    assert len(response.json()) == 2


def test_get_inventory_by_product_id(client):
    client.post(
        "/inventory",
        json={"product_id": 1, "stock_quantity": 20},
    )

    response = client.get("/inventory/1")

    assert response.status_code == 200
    assert response.json()["product_id"] == 1
    assert response.json()["stock_quantity"] == 20


def test_get_missing_inventory_returns_404(client):
    response = client.get("/inventory/999")

    assert response.status_code == 404


def test_update_inventory(client):
    client.post(
        "/inventory",
        json={"product_id": 1, "stock_quantity": 20},
    )

    response = client.put(
        "/inventory/1",
        json={"stock_quantity": 30},
    )

    assert response.status_code == 200
    assert response.json()["stock_quantity"] == 30


def test_update_stock_below_reserved_quantity_returns_400(client):
    client.post(
        "/inventory",
        json={"product_id": 1, "stock_quantity": 20},
    )

    # Simulate five units already reserved.
    from app.database import SessionLocal

    db = SessionLocal()
    try:
        inventory = (
            db.query(Inventory)
            .filter(Inventory.product_id == 1)
            .first()
        )
        inventory.reserved_quantity = 5
        db.commit()
    finally:
        db.close()

    response = client.put(
        "/inventory/1",
        json={"stock_quantity": 4},
    )

    assert response.status_code == 400


def test_create_inventory_with_invalid_product_id(client):
    response = client.post(
        "/inventory",
        json={
            "product_id": 0,
            "stock_quantity": 10,
        },
    )

    assert response.status_code == 422


def test_create_inventory_with_negative_stock(client):
    response = client.post(
        "/inventory",
        json={
            "product_id": 1,
            "stock_quantity": -5,
        },
    )

    assert response.status_code == 422


def test_update_inventory_with_negative_stock(client):
    client.post(
        "/inventory",
        json={"product_id": 1, "stock_quantity": 20},
    )

    response = client.put(
        "/inventory/1",
        json={"stock_quantity": -5},
    )

    assert response.status_code == 422
