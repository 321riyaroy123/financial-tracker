from datetime import date


def setup_dashboard_user(client):
    client.post(
        "/api/auth/register",
        json={
            "name": "Dashboard Tester",
            "email": "dashboard@example.com",
            "password": "TestPassword123",
        },
    )
    login = client.post(
        "/api/auth/login",
        data={
            "username": "dashboard@example.com",
            "password": "TestPassword123",
        },
    )
    headers = {"Authorization": f"Bearer {login.json()['access_token']}"}
    return headers


def create_account(client, headers, name, currency, balance):
    response = client.post(
        "/api/accounts/",
        headers=headers,
        json={
            "name": name,
            "account_type": "savings",
            "balance": str(balance),
            "currency": currency,
        },
    )
    assert response.status_code == 201
    return response.json()


def add_due_payment(client, headers, account_id, name, amount):
    response = client.post(
        "/api/recurring-payments/",
        headers=headers,
        json={
            "account_id": account_id,
            "name": name,
            "amount": str(amount),
            "category": "Utilities",
            "frequency": "monthly",
            "next_payment_date": date.today().isoformat(),
        },
    )
    assert response.status_code == 201


def test_dashboard_keeps_balance_and_scheduled_payments_separate_by_currency(client):
    headers = setup_dashboard_user(client)
    inr_account = create_account(client, headers, "INR account", "INR", "1000.00")
    usd_account = create_account(client, headers, "USD account", "USD", "200.00")
    add_due_payment(client, headers, inr_account["id"], "INR bill", "100.00")
    add_due_payment(client, headers, usd_account["id"], "USD bill", "25.00")

    response = client.get("/api/dashboard/overview", headers=headers)

    assert response.status_code == 200
    data = response.json()
    by_currency = {item["currency"]: item for item in data["balance_by_currency"]}
    assert float(by_currency["INR"]["total_balance"]) == 1000.00
    assert float(by_currency["INR"]["upcoming_scheduled_payments"]) == 100.00
    assert float(by_currency["INR"]["balance_after_scheduled_payments"]) == 900.00
    assert float(by_currency["USD"]["total_balance"]) == 200.00
    assert float(by_currency["USD"]["upcoming_scheduled_payments"]) == 25.00
    assert float(by_currency["USD"]["balance_after_scheduled_payments"]) == 175.00
    assert data["total_balance"] is None
    assert data["upcoming_total"] is None
    assert data["balance_after_scheduled_payments"] is None
    assert data["projected_balance_30_days"] is None
    assert {payment["currency"] for payment in data["upcoming_payments"]} == {"INR", "USD"}


def test_dashboard_keeps_legacy_scalars_for_single_currency(client):
    headers = setup_dashboard_user(client)
    account = create_account(client, headers, "INR account", "INR", "800.00")
    add_due_payment(client, headers, account["id"], "INR bill", "125.00")

    response = client.get("/api/dashboard/overview", headers=headers)

    assert response.status_code == 200
    data = response.json()
    assert float(data["total_balance"]) == 800.00
    assert float(data["upcoming_total"]) == 125.00
    assert float(data["balance_after_scheduled_payments"]) == 675.00
    assert data["projected_balance_30_days"] == data["balance_after_scheduled_payments"]
