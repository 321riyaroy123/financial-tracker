from datetime import date


def register_and_login(client):
    client.post(
        "/api/auth/register",
        json={
            "name": "Dashboard Currency Tester",
            "email": "dashboard-currency@example.com",
            "password": "TestPassword123",
        },
    )
    login = client.post(
        "/api/auth/login",
        data={
            "username": "dashboard-currency@example.com",
            "password": "TestPassword123",
        },
    )
    assert login.status_code == 200
    return {"Authorization": f"Bearer {login.json()['access_token']}"}


def create_account(client, headers, name, currency, balance):
    response = client.post(
        "/api/accounts/",
        headers=headers,
        json={
            "name": name,
            "account_type": "checking",
            "balance": str(balance),
            "currency": currency,
        },
    )
    assert response.status_code == 201
    return response.json()["id"]


def create_transaction(client, headers, account_id, kind, amount, category):
    response = client.post(
        "/api/transactions/",
        headers=headers,
        json={
            "account_id": account_id,
            "transaction_type": kind,
            "amount": str(amount),
            "category": category,
            "transaction_date": date.today().isoformat(),
        },
    )
    assert response.status_code == 201
    return response


def test_dashboard_keeps_monthly_totals_separate_by_currency(client):
    headers = register_and_login(client)
    inr_account = create_account(client, headers, "INR account", "INR", "1000.00")
    usd_account = create_account(client, headers, "USD account", "USD", "1000.00")

    create_transaction(client, headers, inr_account, "income", "250.00", "Salary")
    create_transaction(client, headers, usd_account, "expense", "75.00", "Food")

    response = client.get("/api/dashboard/overview", headers=headers)

    assert response.status_code == 200
    data = response.json()

    # Legacy scalar fields must not imply that INR and USD were added together.
    assert data["total_balance"] is None
    assert data["monthly_income"] is None
    assert data["monthly_expenses"] is None
    assert data["monthly_net"] is None

    monthly = {
        item["currency"]: item
        for item in data["monthly_totals_by_currency"]
    }
    assert float(monthly["INR"]["income"]) == 250.00
    assert float(monthly["INR"]["expenses"]) == 0.00
    assert float(monthly["INR"]["net"]) == 250.00
    assert float(monthly["USD"]["income"]) == 0.00
    assert float(monthly["USD"]["expenses"]) == 75.00
    assert float(monthly["USD"]["net"]) == -75.00

    spending = data["spending_by_category"]
    assert len(spending) == 1
    assert spending[0]["category"] == "Food"
    assert spending[0]["currency"] == "USD"
    assert float(spending[0]["spent"]) == 75.00

    assert data["budget_progress_unavailable_reason"]
