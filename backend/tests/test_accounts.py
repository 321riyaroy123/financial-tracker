
def register_and_login(client):
    client.post(
        "/api/auth/register",
        json={
            "name": "Test User",
            "email": "accounts@example.com",
            "password": "TestPassword123",
        },
    )

    response = client.post(
        "/api/auth/login",
        data={
            "username": "accounts@example.com",
            "password": "TestPassword123",
        },
    )

    token = response.json()["access_token"]

    return {"Authorization": f"Bearer {token}"}


def test_create_account(client):
    headers = register_and_login(client)

    response = client.post(
        "/api/accounts/",
        headers=headers,
        json={
            "name": "Savings Account",
            "account_type": "savings",
            "balance": "25000.00",
            "currency": "INR",
        },
    )

    assert response.status_code == 201
    assert response.json()["name"] == "Savings Account"
    assert float(response.json()["balance"]) == 25000.00


def test_list_accounts(client):
    headers = register_and_login(client)

    client.post(
        "/api/accounts/",
        headers=headers,
        json={
            "name": "Primary Account",
            "account_type": "savings",
            "balance": "10000.00",
            "currency": "INR",
        },
    )

    response = client.get(
        "/api/accounts/",
        headers=headers,
    )

    assert response.status_code == 200
    assert len(response.json()) == 1


def test_accounts_require_authentication(client):
    response = client.get("/api/accounts/")

    assert response.status_code == 401