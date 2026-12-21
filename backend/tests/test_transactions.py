
def setup_user_and_account(client):
    client.post(
        "/api/auth/register",
        json={
            "name": "Transaction Tester",
            "email": "transactions@example.com",
            "password": "TestPassword123",
        },
    )

    login = client.post(
        "/api/auth/login",
        data={
            "username": "transactions@example.com",
            "password": "TestPassword123",
        },
    )

    headers = {
        "Authorization": f"Bearer {login.json()['access_token']}"
    }

    account = client.post(
        "/api/accounts/",
        headers=headers,
        json={
            "name": "Test Savings",
            "account_type": "savings",
            "balance": "10000.00",
            "currency": "INR",
        },
    )

    return headers, account.json()["id"]


def get_balance(client, headers, account_id):
    response = client.get(
        f"/api/accounts/{account_id}",
        headers=headers,
    )

    assert response.status_code == 200
    return float(response.json()["balance"])


def test_expense_reduces_balance(client):
    headers, account_id = setup_user_and_account(client)

    response = client.post(
        "/api/transactions/",
        headers=headers,
        json={
            "account_id": account_id,
            "transaction_type": "expense",
            "amount": "1500.00",
            "category": "Food",
            "description": "Groceries",
            "transaction_date": "2026-12-21",
        },
    )

    assert response.status_code == 201
    assert get_balance(client, headers, account_id) == 8500.00


def test_income_increases_balance(client):
    headers, account_id = setup_user_and_account(client)

    response = client.post(
        "/api/transactions/",
        headers=headers,
        json={
            "account_id": account_id,
            "transaction_type": "income",
            "amount": "5000.00",
            "category": "Salary",
            "description": "Monthly salary",
            "transaction_date": "2026-12-21",
        },
    )

    assert response.status_code == 201
    assert get_balance(client, headers, account_id) == 15000.00


def test_delete_transaction_restores_balance(client):
    headers, account_id = setup_user_and_account(client)

    transaction = client.post(
        "/api/transactions/",
        headers=headers,
        json={
            "account_id": account_id,
            "transaction_type": "expense",
            "amount": "2000.00",
            "category": "Shopping",
            "description": "Purchase",
            "transaction_date": "2026-12-21",
        },
    )

    assert transaction.status_code == 201

    transaction_id = transaction.json()["id"]

    delete_response = client.delete(
        f"/api/transactions/{transaction_id}",
        headers=headers,
    )

    assert delete_response.status_code in (200, 204)
    assert get_balance(client, headers, account_id) == 10000.00


def test_update_transaction_adjusts_balance(client):
    headers, account_id = setup_user_and_account(client)

    transaction = client.post(
        "/api/transactions/",
        headers=headers,
        json={
            "account_id": account_id,
            "transaction_type": "expense",
            "amount": "2000.00",
            "category": "Food",
            "description": "Initial purchase",
            "transaction_date": "2026-12-21",
        },
    )

    assert transaction.status_code == 201

    transaction_id = transaction.json()["id"]

    update_response = client.put(
        f"/api/transactions/{transaction_id}",
        headers=headers,
        json={
            "transaction_type": "expense",
            "amount": "3000.00",
            "category": "Food",
            "description": "Updated purchase",
            "transaction_date": "2026-12-21",
        },
    )

    assert update_response.status_code == 200
    assert get_balance(client, headers, account_id) == 7000.00