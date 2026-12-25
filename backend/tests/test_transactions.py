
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
            "account_id": account_id,
            "transaction_type": "expense",
            "amount": "3000.00",
            "category": "Food",
            "description": "Updated purchase",
            "transaction_date": "2026-12-21",
        },
    )

    assert update_response.status_code == 200
    assert get_balance(client, headers, account_id) == 7000.00

def test_expense_cannot_exceed_account_balance(client):
    headers = register_and_login(client)

    account = client.post(
        "/api/accounts/",
        headers=headers,
        json={
            "name": "Savings",
            "account_type": "savings",
            "balance": "5000.00",
            "currency": "INR",
        },
    ).json()

    response = client.post(
        "/api/transactions/",
        headers=headers,
        json={
            "account_id": account["id"],
            "transaction_type": "expense",
            "amount": "6000.00",
            "category": "Shopping",
            "transaction_date": "2026-12-21",
        },
    )

    assert response.status_code == 409

    updated_account = client.get(
        f"/api/accounts/{account['id']}",
        headers=headers,
    )

    assert float(updated_account.json()["balance"]) == 5000.00


def test_update_cannot_create_negative_balance(client):
    headers = register_and_login(client)

    account = client.post(
        "/api/accounts/",
        headers=headers,
        json={
            "name": "Savings",
            "account_type": "savings",
            "balance": "5000.00",
            "currency": "INR",
        },
    ).json()

    transaction = client.post(
        "/api/transactions/",
        headers=headers,
        json={
            "account_id": account["id"],
            "transaction_type": "expense",
            "amount": "1000.00",
            "category": "Food",
            "transaction_date": "2026-12-21",
        },
    ).json()

    response = client.put(
        f"/api/transactions/{transaction['id']}",
        headers=headers,
        json={
            "account_id": account["id"],
            "transaction_type": "expense",
            "amount": "6000.00",
            "category": "Shopping",
            "transaction_date": "2026-12-21",
        },
    )

    assert response.status_code == 409

    updated_account = client.get(
        f"/api/accounts/{account['id']}",
        headers=headers,
    )

    assert float(updated_account.json()["balance"]) == 4000.00
    unchanged_transaction = client.get(
        f"/api/transactions/{transaction['id']}",
        headers=headers,
    )
    assert float(unchanged_transaction.json()["amount"]) == 1000.00


def test_update_changes_transaction_type_and_amount(client):
    headers, account_id = setup_user_and_account(client)
    created = client.post(
        "/api/transactions/",
        headers=headers,
        json={
            "account_id": account_id,
            "transaction_type": "expense",
            "amount": "2000.00",
            "category": "Purchase",
            "transaction_date": "2026-12-21",
        },
    )
    assert created.status_code == 201

    updated = client.put(
        f"/api/transactions/{created.json()['id']}",
        headers=headers,
        json={
            "account_id": account_id,
            "transaction_type": "income",
            "amount": "1500.00",
            "category": "Refund",
            "transaction_date": "2026-12-22",
        },
    )

    assert updated.status_code == 200
    assert updated.json()["transaction_type"] == "income"
    assert float(updated.json()["amount"]) == 1500.00
    assert get_balance(client, headers, account_id) == 11500.00


def test_update_moves_transaction_between_accounts_atomically(client):
    headers, old_account_id = setup_user_and_account(client)
    new_account = client.post(
        "/api/accounts/",
        headers=headers,
        json={
            "name": "Second account",
            "account_type": "savings",
            "balance": "5000.00",
            "currency": "INR",
        },
    ).json()

    created = client.post(
        "/api/transactions/",
        headers=headers,
        json={
            "account_id": old_account_id,
            "transaction_type": "expense",
            "amount": "2000.00",
            "category": "Purchase",
            "transaction_date": "2026-12-21",
        },
    )
    assert created.status_code == 201

    updated = client.put(
        f"/api/transactions/{created.json()['id']}",
        headers=headers,
        json={
            "account_id": new_account["id"],
            "transaction_type": "income",
            "amount": "3000.00",
            "category": "Reimbursement",
            "transaction_date": "2026-12-22",
        },
    )

    assert updated.status_code == 200
    assert updated.json()["account_id"] == new_account["id"]
    assert get_balance(client, headers, old_account_id) == 10000.00
    assert get_balance(client, headers, new_account["id"]) == 8000.00


def test_deleting_transaction_twice_does_not_adjust_balance_twice(client):
    headers, account_id = setup_user_and_account(client)
    created = client.post(
        "/api/transactions/",
        headers=headers,
        json={
            "account_id": account_id,
            "transaction_type": "expense",
            "amount": "1200.00",
            "category": "Purchase",
            "transaction_date": "2026-12-21",
        },
    )
    transaction_id = created.json()["id"]

    first_delete = client.delete(f"/api/transactions/{transaction_id}", headers=headers)
    second_delete = client.delete(f"/api/transactions/{transaction_id}", headers=headers)

    assert first_delete.status_code == 204
    assert second_delete.status_code == 404
    assert get_balance(client, headers, account_id) == 10000.00


def test_cannot_delete_income_after_its_balance_was_spent(client):
    headers, account_id = setup_user_and_account(client)
    income = client.post(
        "/api/transactions/",
        headers=headers,
        json={
            "account_id": account_id,
            "transaction_type": "income",
            "amount": "5000.00",
            "category": "Salary",
            "transaction_date": "2026-12-20",
        },
    ).json()
    expense = client.post(
        "/api/transactions/",
        headers=headers,
        json={
            "account_id": account_id,
            "transaction_type": "expense",
            "amount": "14000.00",
            "category": "Purchase",
            "transaction_date": "2026-12-21",
        },
    )
    assert expense.status_code == 201
    assert get_balance(client, headers, account_id) == 1000.00

    deleted = client.delete(
        f"/api/transactions/{income['id']}",
        headers=headers,
    )
    assert deleted.status_code == 409
    assert get_balance(client, headers, account_id) == 1000.00
    assert client.get(f"/api/transactions/{income['id']}", headers=headers).status_code == 200

def test_invalid_transaction_date_range(client):
    headers = register_and_login(client)

    response = client.get(
        "/api/transactions/",
        headers=headers,
        params={
            "start_date": "2026-12-25",
            "end_date": "2026-12-20",
        },
    )

    assert response.status_code == 422

def test_transaction_pagination(client):
    headers = register_and_login(client)

    account = client.post(
        "/api/accounts/",
        headers=headers,
        json={
            "name": "Savings",
            "account_type": "savings",
            "balance": "10000.00",
            "currency": "INR",
        },
    ).json()

    for amount in ["100", "200", "300"]:
        response = client.post(
            "/api/transactions/",
            headers=headers,
            json={
                "account_id": account["id"],
                "transaction_type": "income",
                "amount": amount,
                "category": "Salary",
                "transaction_date": "2026-12-21",
            },
        )
        assert response.status_code == 201

    response = client.get(
        "/api/transactions/",
        headers=headers,
        params={"skip": 0, "limit": 2},
    )

    assert response.status_code == 200
    assert len(response.json()) == 2

    # Newest transactions appear first.
    assert float(response.json()[0]["amount"]) == 300.00
    assert float(response.json()[1]["amount"]) == 200.00

    response = client.get(
        "/api/transactions/",
        headers=headers,
        params={"skip": 2, "limit": 2},
    )

    assert len(response.json()) == 1
    assert float(response.json()[0]["amount"]) == 100.00

def test_transaction_search(client):
    headers = register_and_login(client)

    account = client.post(
        "/api/accounts/",
        headers=headers,
        json={
            "name": "Savings Account",
            "account_type": "savings",
            "balance": "10000.00",
            "currency": "INR",
        },
    ).json()

    for category, description in [
        ("Food", "Restaurant dinner"),
        ("Transport", "Bus ticket"),
        ("Shopping", "New headphones"),
    ]:
        client.post(
            "/api/transactions/",
            headers=headers,
            json={
                "account_id": account["id"],
                "transaction_type": "expense",
                "amount": "100.00",
                "category": category,
                "description": description,
                "transaction_date": "2026-12-21",
            },
        )

    response = client.get(
        "/api/transactions/",
        headers=headers,
        params={"search": "restaurant"},
    )

    assert response.status_code == 200
    assert len(response.json()) == 1
    assert response.json()[0]["category"] == "Food"

    response = client.get(
        "/api/transactions/",
        headers=headers,
        params={"search": "savings account"},
    )

    assert len(response.json()) == 3
