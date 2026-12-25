
def create_test_user(client, email):
    response = client.post(
        "/api/auth/register",
        json={
            "name": "Isolation Tester",
            "email": email,
            "password": "TestPassword123",
        },
    )
    assert response.status_code == 201

    login = client.post(
        "/api/auth/login",
        data={
            "username": email,
            "password": "TestPassword123",
        },
    )

    return {
        "Authorization": f"Bearer {login.json()['access_token']}"
    }


def test_users_cannot_access_each_others_data(client):
    # Create two independent users.
    user_a = create_test_user(client, "isolation_a@example.com")
    user_b = create_test_user(client, "isolation_b@example.com")

    # Create an account owned by User B.
    account = client.post(
        "/api/accounts/",
        headers=user_b,
        json={
            "name": "User B Account",
            "account_type": "savings",
            "balance": "20000.00",
            "currency": "INR",
        },
    ).json()

    account_id = account["id"]

    # Create a transaction owned by User B.
    transaction = client.post(
        "/api/transactions/",
        headers=user_b,
        json={
            "account_id": account_id,
            "transaction_type": "expense",
            "amount": "1000.00",
            "category": "Food",
            "description": "Private transaction",
            "transaction_date": "2026-12-21",
        },
    ).json()

    # Create a budget owned by User B.
    budget = client.post(
        "/api/budgets/",
        headers=user_b,
        json={
            "category": "Food",
            "amount": "5000.00",
            "month": 12,
            "year": 2026,
        },
    ).json()

    # Create a recurring payment owned by User B.
    recurring = client.post(
        "/api/recurring-payments/",
        headers=user_b,
        json={
            "account_id": account_id,
            "name": "Private Subscription",
            "amount": "500.00",
            "category": "Entertainment",
            "frequency": "monthly",
            "next_payment_date": "2026-12-25",
        },
    ).json()

    # User A must not be able to read User B's records.
    protected_records = [
        ("accounts", account_id),
        ("transactions", transaction["id"]),
        ("budgets", budget["id"]),
        ("recurring-payments", recurring["id"]),
    ]

    for resource, record_id in protected_records:
        response = client.get(
            f"/api/{resource}/{record_id}",
            headers=user_a,
        )

        assert response.status_code == 404, (
            f"User A accessed User B's {resource} record"
        )

    # User A must not be able to delete User B's records.
    for resource, record_id in protected_records:
        response = client.delete(
            f"/api/{resource}/{record_id}",
            headers=user_a,
        )

        assert response.status_code == 404, (
            f"User A deleted User B's {resource} record"
        )

    # Verify User B's records still exist.
    for resource, record_id in protected_records:
        response = client.get(
            f"/api/{resource}/{record_id}",
            headers=user_b,
        )

        assert response.status_code == 200

def test_users_cannot_modify_each_others_data(client):
    user_a = create_test_user(client, "modify_a@example.com")
    user_b = create_test_user(client, "modify_b@example.com")

    # Create User B's account.
    account = client.post(
        "/api/accounts/",
        headers=user_b,
        json={
            "name": "User B Account",
            "account_type": "savings",
            "balance": "20000.00",
            "currency": "INR",
        },
    ).json()

    account_id = account["id"]

    # Create User B's transaction.
    transaction = client.post(
        "/api/transactions/",
        headers=user_b,
        json={
            "account_id": account_id,
            "transaction_type": "expense",
            "amount": "1000.00",
            "category": "Food",
            "description": "Original transaction",
            "transaction_date": "2026-12-21",
        },
    ).json()

    # Create User B's budget.
    budget = client.post(
        "/api/budgets/",
        headers=user_b,
        json={
            "category": "Food",
            "amount": "5000.00",
            "month": 12,
            "year": 2026,
        },
    ).json()

    # Create User B's recurring payment.
    recurring = client.post(
        "/api/recurring-payments/",
        headers=user_b,
        json={
            "account_id": account_id,
            "name": "Private Subscription",
            "amount": "500.00",
            "category": "Entertainment",
            "frequency": "monthly",
            "next_payment_date": "2026-12-25",
        },
    ).json()

    # Attempt to modify User B's transaction.
    transaction_response = client.put(
        f"/api/transactions/{transaction['id']}",
        headers=user_a,
        json={
            "account_id": account_id,
            "transaction_type": "expense",
            "amount": "9999.00",
            "category": "Shopping",
            "description": "Tampered transaction",
            "transaction_date": "2026-12-21",
        },
    )

    assert transaction_response.status_code == 404

    # Attempt to modify User B's budget.
    budget_response = client.put(
        f"/api/budgets/{budget['id']}",
        headers=user_a,
        json={
            "category": "Food",
            "amount": "99999.00",
            "month": 12,
            "year": 2026,
        },
    )

    assert budget_response.status_code == 404

    # Attempt to modify User B's recurring payment.
    recurring_response = client.put(
        f"/api/recurring-payments/{recurring['id']}",
        headers=user_a,
        json={
            "account_id": account_id,
            "name": "Tampered Subscription",
            "amount": "99999.00",
            "category": "Entertainment",
            "description": None,
            "frequency": "monthly",
            "next_payment_date": "2026-12-25",
            "status": "cancelled",
        },
    )

    assert recurring_response.status_code == 404

    # Verify User B's original records remain unchanged.
    transaction_check = client.get(
        f"/api/transactions/{transaction['id']}",
        headers=user_b,
    )
    assert float(transaction_check.json()["amount"]) == 1000.00

    budget_check = client.get(
        f"/api/budgets/{budget['id']}",
        headers=user_b,
    )
    assert float(budget_check.json()["amount"]) == 5000.00

    recurring_check = client.get(
        f"/api/recurring-payments/{recurring['id']}",
        headers=user_b,
    )
    assert float(recurring_check.json()["amount"]) == 500.00
    assert recurring_check.json()["status"] == "active"
