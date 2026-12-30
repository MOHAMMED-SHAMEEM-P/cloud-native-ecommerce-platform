
def test_health_check(client):
    response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {
        "status": "healthy",
        "service": "user-service"
    }


def test_user_registration(client):
    response = client.post("/auth/register", json={
        "username": "testuser",
        "email": "testuser@example.com",
        "password": "TestPassword123"
    })

    assert response.status_code == 201
    assert response.json()["username"] == "testuser"
    assert response.json()["email"] == "testuser@example.com"
    assert "hashed_password" not in response.json()


def test_duplicate_user_registration(client):
    user_data = {
        "username": "testuser",
        "email": "testuser@example.com",
        "password": "TestPassword123"
    }

    client.post("/auth/register", json=user_data)
    response = client.post("/auth/register", json=user_data)

    assert response.status_code == 409
    assert response.json()["detail"] == "Email or username already registered"


def test_successful_login(client):
    client.post("/auth/register", json={
        "username": "loginuser",
        "email": "login@example.com",
        "password": "TestPassword123"
    })

    response = client.post("/auth/login", json={
        "email": "login@example.com",
        "password": "TestPassword123"
    })

    assert response.status_code == 200
    assert "access_token" in response.json()
    assert response.json()["token_type"] == "bearer"


def test_login_with_wrong_password(client):
    client.post("/auth/register", json={
        "username": "loginuser",
        "email": "login@example.com",
        "password": "TestPassword123"
    })

    response = client.post("/auth/login", json={
        "email": "login@example.com",
        "password": "WrongPassword123"
    })

    assert response.status_code == 401
    assert response.json()["detail"] == "Invalid email or password"


def test_get_authenticated_user_profile(client):
    client.post("/auth/register", json={
        "username": "profileuser",
        "email": "profile@example.com",
        "password": "TestPassword123"
    })

    login_response = client.post("/auth/login", json={
        "email": "profile@example.com",
        "password": "TestPassword123"
    })

    token = login_response.json()["access_token"]

    response = client.get(
        "/users/me",
        headers={"Authorization": f"Bearer {token}"}
    )

    assert response.status_code == 200
    assert response.json()["username"] == "profileuser"
    assert response.json()["email"] == "profile@example.com"


def test_profile_without_token(client):
    response = client.get("/users/me")

    assert response.status_code == 401


def test_profile_with_invalid_token(client):
    response = client.get(
        "/users/me",
        headers={"Authorization": "Bearer invalid-token"}
    )

    assert response.status_code == 401
