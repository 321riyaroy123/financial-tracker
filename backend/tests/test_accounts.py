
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


def create_test_account(client, headers):
    response = client.post(
        "/api/accounts/",
        headers=headers,
        json={
            "name": "Test Account",
            "account_type": "savings",
            "balance": "25000.00",
            "currency": "INR",
        },
    )
    assert response.status_code == 201
    return response.json()


def test_delete_account_without_linked_records(client):
    headers = register_and_login(client)
    account = create_test_account(client, headers)

    response = client.delete(
        f"/api/accounts/{account['id']}",
        headers=headers,
    )

    assert response.status_code == 204

    get_response = client.get(
        f"/api/accounts/{account['id']}",
        headers=headers,
    )
    assert get_response.status_code == 404


def test_cannot_delete_account_with_transactions(client):
    headers = register_and_login(client)
    account = create_test_account(client, headers)

    transaction_response = client.post(
        "/api/transactions/",
        headers=headers,
        json={
            "account_id": account["id"],
            "transaction_type": "expense",
            "amount": "500.00",
            "category": "Food",
            "description": "Test expense",
            "transaction_date": "2026-12-21",
        },
    )
    assert transaction_response.status_code == 201

    response = client.delete(
        f"/api/accounts/{account['id']}",
        headers=headers,
    )

    assert response.status_code == 409


def test_cannot_delete_account_with_recurring_payments(client):
    headers = register_and_login(client)
    account = create_test_account(client, headers)

    recurring_response = client.post(
        "/api/recurring-payments/",
        headers=headers,
        json={
            "account_id": account["id"],
            "name": "Netflix",
            "amount": "649.00",
            "category": "Entertainment",
            "frequency": "monthly",
            "next_payment_date": "2027-01-21",
        },
    )
    assert recurring_response.status_code == 201

    response = client.delete(
        f"/api/accounts/{account['id']}",
        headers=headers,
    )

    assert response.status_code == 409


def test_cannot_delete_another_users_account(client):
    first_user_headers = register_and_login(client)
    account = create_test_account(client, first_user_headers)

    client.post(
        "/api/auth/register",
        json={
            "name": "Second User",
            "email": "second@example.com",
            "password": "TestPassword123",
        },
    )

    login_response = client.post(
        "/api/auth/login",
        data={
            "username": "second@example.com",
            "password": "TestPassword123",
        },
    )

    second_user_headers = {
        "Authorization": f"Bearer {login_response.json()['access_token']}"
    }

    response = client.delete(
        f"/api/accounts/{account['id']}",
        headers=second_user_headers,
    )

    assert response.status_code == 404