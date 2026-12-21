
def setup_budget_user(client):
    client.post(
        "/api/auth/register",
        json={
            "name": "Budget Tester",
            "email": "budgets@example.com",
            "password": "TestPassword123",
        },
    )

    login = client.post(
        "/api/auth/login",
        data={
            "username": "budgets@example.com",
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
            "name": "Budget Account",
            "account_type": "savings",
            "balance": "50000.00",
            "currency": "INR",
        },
    )

    return headers, account.json()["id"]


def test_create_budget(client):
    headers, _ = setup_budget_user(client)

    response = client.post(
        "/api/budgets/",
        headers=headers,
        json={
            "category": "Food",
            "amount": "10000.00",
            "month": 12,
            "year": 2026,
        },
    )

    assert response.status_code == 201
    assert response.json()["category"] == "Food"
    assert float(response.json()["amount"]) == 10000.00


def test_budget_spending_calculation(client):
    headers, account_id = setup_budget_user(client)

    budget = client.post(
        "/api/budgets/",
        headers=headers,
        json={
            "category": "Food",
            "amount": "10000.00",
            "month": 12,
            "year": 2026,
        },
    )

    assert budget.status_code == 201

    # Add an expense of ₹3,000.
    client.post(
        "/api/transactions/",
        headers=headers,
        json={
            "account_id": account_id,
            "transaction_type": "expense",
            "amount": "3000.00",
            "category": "Food",
            "description": "Groceries",
            "transaction_date": "2026-12-10",
        },
    )

    # Add income. This must not affect the budget.
    client.post(
        "/api/transactions/",
        headers=headers,
        json={
            "account_id": account_id,
            "transaction_type": "income",
            "amount": "5000.00",
            "category": "Food",
            "description": "Refund or income",
            "transaction_date": "2026-12-11",
        },
    )

    response = client.get(
        "/api/budgets/",
        headers=headers,
        params={"month": 12, "year": 2026},
    )

    assert response.status_code == 200

    food_budget = next(
        item for item in response.json()
        if item["category"] == "Food"
    )

    assert float(food_budget["spent"]) == 3000.00
    assert float(food_budget["remaining"]) == 7000.00


def test_budget_overspending(client):
    headers, account_id = setup_budget_user(client)

    client.post(
        "/api/budgets/",
        headers=headers,
        json={
            "category": "Shopping",
            "amount": "5000.00",
            "month": 12,
            "year": 2026,
        },
    )

    client.post(
        "/api/transactions/",
        headers=headers,
        json={
            "account_id": account_id,
            "transaction_type": "expense",
            "amount": "6500.00",
            "category": "Shopping",
            "description": "Electronics",
            "transaction_date": "2026-12-12",
        },
    )

    response = client.get(
        "/api/budgets/",
        headers=headers,
        params={"month": 12, "year": 2026},
    )

    shopping_budget = next(
        item for item in response.json()
        if item["category"] == "Shopping"
    )

    assert float(shopping_budget["spent"]) == 6500.00
    assert float(shopping_budget["remaining"]) == -1500.00