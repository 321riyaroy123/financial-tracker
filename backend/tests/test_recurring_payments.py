from app.models.recurring_payment_record import RecurringPaymentRecord

def setup_recurring_user(client):
    client.post(
        "/api/auth/register",
        json={
            "name": "Recurring Tester",
            "email": "recurring@example.com",
            "password": "TestPassword123",
        },
    )

    login = client.post(
        "/api/auth/login",
        data={
            "username": "recurring@example.com",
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
            "name": "Recurring Account",
            "account_type": "savings",
            "balance": "50000.00",
            "currency": "INR",
        },
    )

    return headers, account.json()["id"]


def test_create_recurring_payment(client):
    headers, account_id = setup_recurring_user(client)

    response = client.post(
        "/api/recurring-payments/",
        headers=headers,
        json={
            "account_id": account_id,
            "name": "Netflix",
            "amount": "649.00",
            "category": "Entertainment",
            "frequency": "monthly",
            "next_payment_date": "2026-12-25",
        },
    )

    assert response.status_code == 201
    assert response.json()["name"] == "Netflix"
    assert float(response.json()["amount"]) == 649.00


def test_pay_recurring_payment_updates_balance(client):
    headers, account_id = setup_recurring_user(client)

    payment = client.post(
        "/api/recurring-payments/",
        headers=headers,
        json={
            "account_id": account_id,
            "name": "Internet",
            "amount": "1000.00",
            "category": "Utilities",
            "frequency": "monthly",
            "next_payment_date": "2026-12-20",
        },
    )

    payment_id = payment.json()["id"]

    response = client.post(
        f"/api/recurring-payments/{payment_id}/pay",
        headers=headers,
        json={
            "expected_payment_date": "2026-12-20",
            "paid_date": "2026-12-21"
        },
    )

    assert response.status_code == 200

    account = client.get(
        f"/api/accounts/{account_id}",
        headers=headers,
    )

    assert float(account.json()["balance"]) == 49000.00


def test_paused_payment_cannot_be_paid(client):
    headers, account_id = setup_recurring_user(client)

    payment = client.post(
        "/api/recurring-payments/",
        headers=headers,
        json={
            "account_id": account_id,
            "name": "Paused Subscription",
            "amount": "500.00",
            "category": "Entertainment",
            "frequency": "monthly",
            "next_payment_date": "2026-12-20",
        },
    )

    payment_data = payment.json()

    update_response = client.put(
        f"/api/recurring-payments/{payment_data['id']}",
        headers=headers,
        json={
            "account_id": account_id,
            "name": payment_data["name"],
            "amount": payment_data["amount"],
            "category": payment_data["category"],
            "description": payment_data.get("description"),
            "frequency": payment_data["frequency"],
            "next_payment_date": payment_data["next_payment_date"],
            "status": "paused",
        },
    )

    assert update_response.status_code == 200

    pay_response = client.post(
        f"/api/recurring-payments/{payment_data['id']}/pay",
        headers=headers,
        json={
            "expected_payment_date": payment_data["next_payment_date"],
            "paid_date": "2026-12-21"
        },
    )

    assert pay_response.status_code in (400, 409)

def test_duplicate_payment_does_not_charge_twice(client, db):
    headers, account_id = setup_recurring_user(client)

    billing_date = "2026-12-20"

    payment = client.post(
        "/api/recurring-payments/",
        headers=headers,
        json={
            "account_id": account_id,
            "name": "Netflix",
            "amount": "1000.00",
            "category": "Entertainment",
            "frequency": "monthly",
            "next_payment_date": billing_date,
        },
    )

    payment_id = payment.json()["id"]

    # First payment should succeed.
    first_response = client.post(
        f"/api/recurring-payments/{payment_id}/pay",
        headers=headers,
        json={
            "expected_payment_date": billing_date,
            "paid_date": "2026-12-21",
        },
    )

    assert first_response.status_code == 200

    # Retry the exact same billing cycle.
    second_response = client.post(
        f"/api/recurring-payments/{payment_id}/pay",
        headers=headers,
        json={
            "expected_payment_date": billing_date,
            "paid_date": "2026-12-21",
        },
    )

    print("Second response:", second_response.json())
    assert second_response.status_code == 409

    # Verify balance was reduced only once.
    account = client.get(
        f"/api/accounts/{account_id}",
        headers=headers,
    )

    assert float(account.json()["balance"]) == 49000.00

    # Verify only one payment-history record exists.
    db.expire_all()

    records = db.query(RecurringPaymentRecord).filter(
        RecurringPaymentRecord.recurring_payment_id == payment_id
    ).all()

    assert len(records) == 1

def test_stale_billing_date_is_rejected(client):
    headers, account_id = setup_recurring_user(client)

    payment = client.post(
        "/api/recurring-payments/",
        headers=headers,
        json={
            "account_id": account_id,
            "name": "Internet",
            "amount": "800.00",
            "category": "Utilities",
            "frequency": "monthly",
            "next_payment_date": "2026-12-20",
        },
    )

    payment_id = payment.json()["id"]

    # Complete the December billing cycle.
    first_response = client.post(
        f"/api/recurring-payments/{payment_id}/pay",
        headers=headers,
        json={
            "expected_payment_date": "2026-12-20",
            "paid_date": "2026-12-21",
        },
    )

    assert first_response.status_code == 200

    # Try paying December again after the date has advanced.
    stale_response = client.post(
        f"/api/recurring-payments/{payment_id}/pay",
        headers=headers,
        json={
            "expected_payment_date": "2026-12-20",
            "paid_date": "2026-12-22",
        },
    )

    print("Stale response:", stale_response.json())
    assert stale_response.status_code == 409

    # Verify January's scheduled payment remains untouched.
    current_payment = client.get(
        f"/api/recurring-payments/{payment_id}",
        headers=headers,
    )

    assert current_payment.json()["next_payment_date"] == "2027-01-20"