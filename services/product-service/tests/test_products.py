
def test_health_check(client):
    response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {
        "service": "product-service",
        "status": "healthy"
    }


def test_create_product(client):
    product_data = {
        "name": "Test Laptop",
        "description": "Laptop created during automated testing",
        "price": 65000,
        "stock": 15
    }

    response = client.post("/products", json=product_data)

    assert response.status_code == 200

    data = response.json()
    assert data["name"] == "Test Laptop"
    assert data["price"] == 65000
    assert data["stock"] == 15
    assert "id" in data


def test_get_all_products(client):
    client.post("/products", json={
        "name": "Test Laptop",
        "description": "Test product",
        "price": 65000,
        "stock": 15
    })

    response = client.get("/products")

    assert response.status_code == 200
    assert len(response.json()) == 1
    assert response.json()[0]["name"] == "Test Laptop"


def test_get_product_by_id(client):
    create_response = client.post("/products", json={
        "name": "Test Mouse",
        "description": "Wireless mouse",
        "price": 1200,
        "stock": 20
    })

    product_id = create_response.json()["id"]

    response = client.get(f"/products/{product_id}")

    assert response.status_code == 200
    assert response.json()["name"] == "Test Mouse"


def test_update_product(client):
    create_response = client.post("/products", json={
        "name": "Old Laptop",
        "description": "Old description",
        "price": 50000,
        "stock": 10
    })

    product_id = create_response.json()["id"]

    updated_data = {
        "name": "Updated Laptop",
        "description": "Updated description",
        "price": 60000,
        "stock": 12
    }

    response = client.put(
        f"/products/{product_id}",
        json=updated_data
    )

    assert response.status_code == 200
    assert response.json()["name"] == "Updated Laptop"
    assert response.json()["price"] == 60000


def test_delete_product(client):
    create_response = client.post("/products", json={
        "name": "Delete Laptop",
        "description": "Product for deletion test",
        "price": 40000,
        "stock": 5
    })

    product_id = create_response.json()["id"]

    response = client.delete(f"/products/{product_id}")

    assert response.status_code == 200
    assert response.json()["message"] == "Product deleted successfully"

    get_response = client.get(f"/products/{product_id}")

    assert get_response.status_code == 404


def test_get_nonexistent_product(client):
    response = client.get("/products/99999")

    assert response.status_code == 404
    assert response.json()["detail"] == "Product not found"


def test_create_product_with_invalid_price(client):
    response = client.post("/products", json={
        "name": "Invalid Laptop",
        "description": "Invalid price",
        "price": -100,
        "stock": 5
    })

    assert response.status_code == 422
