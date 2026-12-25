
from datetime import date

from app.models.account import Account
from app.models.recurring_payment import RecurringPayment
from app.models.recurring_payment_record import RecurringPaymentRecord
from app.models.transaction import Transaction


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


def test_archiving_account_hides_it_from_normal_retrieval_and_listing(client, db):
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

    listed = client.get("/api/accounts/", headers=headers)
    assert listed.status_code == 200
    assert all(row["id"] != account["id"] for row in listed.json())

    with_archived = client.get(
        "/api/accounts/",
        headers=headers,
        params={"include_archived": True},
    )
    assert any(row["id"] == account["id"] and row["is_archived"] for row in with_archived.json())

    archived = db.query(Account).filter(Account.id == account["id"]).one()
    assert archived.is_archived is True

    repeated = client.delete(f"/api/accounts/{account['id']}", headers=headers)
    assert repeated.status_code == 204


def test_archiving_account_preserves_transactions_and_cancels_commitments(client, db):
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

    recurring_response = client.post(
        "/api/recurring-payments/",
        headers=headers,
        json={
            "account_id": account["id"],
            "name": "Streaming",
            "amount": "100.00",
            "category": "Entertainment",
            "frequency": "monthly",
            "next_payment_date": date.today().isoformat(),
        },
    )
    assert recurring_response.status_code == 201
    payment_id = recurring_response.json()["id"]

    paid = client.post(
        f"/api/recurring-payments/{payment_id}/pay",
        headers=headers,
        json={
            "expected_payment_date": date.today().isoformat(),
            "paid_date": date.today().isoformat(),
        },
    )
    assert paid.status_code == 200
    transaction_id = paid.json()["transaction_id"]

    paused_response = client.post(
        "/api/recurring-payments/",
        headers=headers,
        json={
            "account_id": account["id"],
            "name": "Paused plan",
            "amount": "75.00",
            "category": "Entertainment",
            "frequency": "monthly",
            "next_payment_date": "2027-01-15",
        },
    )
    assert paused_response.status_code == 201
    paused_payment = paused_response.json()
    paused_update = client.put(
        f"/api/recurring-payments/{paused_payment['id']}",
        headers=headers,
        json={
            "account_id": account["id"],
            "name": paused_payment["name"],
            "amount": paused_payment["amount"],
            "category": paused_payment["category"],
            "description": paused_payment["description"],
            "frequency": paused_payment["frequency"],
            "next_payment_date": paused_payment["next_payment_date"],
            "status": "paused",
        },
    )
    assert paused_update.status_code == 200

    response = client.delete(
        f"/api/accounts/{account['id']}",
        headers=headers,
    )
    assert response.status_code == 204

    assert client.get(f"/api/accounts/{account['id']}", headers=headers).status_code == 404
    assert client.get(f"/api/transactions/{transaction_response.json()['id']}", headers=headers).status_code == 200
    assert client.get(f"/api/transactions/{transaction_id}", headers=headers).status_code == 200

    payment = db.query(RecurringPayment).filter(RecurringPayment.id == payment_id).one()
    assert payment.status == "cancelled"
    paused_payment_row = db.query(RecurringPayment).filter(
        RecurringPayment.id == paused_payment["id"]
    ).one()
    assert paused_payment_row.status == "cancelled"
    record = db.query(RecurringPaymentRecord).filter(
        RecurringPaymentRecord.recurring_payment_id == payment_id
    ).one()
    assert record.status == "recorded"
    assert record.transaction_id == transaction_id

    archived = db.query(Account).filter(Account.id == account["id"]).one()
    assert archived.is_archived is True
    assert archived.balance == 24_400


def test_archived_account_rejects_new_transactions_and_recurring_payments(client):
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

    assert response.status_code == 204

    transaction_response = client.post(
        "/api/transactions/",
        headers=headers,
        json={
            "account_id": account["id"],
            "transaction_type": "income",
            "amount": "25.00",
            "category": "Refund",
            "transaction_date": date.today().isoformat(),
        },
    )
    assert transaction_response.status_code == 404

    recurring_response = client.post(
        "/api/recurring-payments/",
        headers=headers,
        json={
            "account_id": account["id"],
            "name": "New subscription",
            "amount": "50.00",
            "category": "Entertainment",
            "frequency": "monthly",
            "next_payment_date": date.today().isoformat(),
        },
    )
    assert recurring_response.status_code == 404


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



def test_archived_account_cannot_reactivate_or_process_existing_recurring_payment(client, db):
    headers = register_and_login(client)
    account = create_test_account(client, headers)

    recurring_response = client.post(
        "/api/recurring-payments/",
        headers=headers,
        json={
            "account_id": account["id"],
            "name": "Monthly subscription",
            "amount": "125.00",
            "category": "Entertainment",
            "frequency": "monthly",
            "next_payment_date": date.today().isoformat(),
        },
    )
    assert recurring_response.status_code == 201
    payment = recurring_response.json()

    archive_response = client.delete(
        f"/api/accounts/{account['id']}",
        headers=headers,
    )
    assert archive_response.status_code == 204

    # Updating a cancelled commitment to point at an archived account must
    # not silently reactivate it.
    update_response = client.put(
        f"/api/recurring-payments/{payment['id']}",
        headers=headers,
        json={
            "account_id": account["id"],
            "name": payment["name"],
            "amount": payment["amount"],
            "category": payment["category"],
            "description": payment.get("description"),
            "frequency": payment["frequency"],
            "next_payment_date": payment["next_payment_date"],
            "status": "active",
        },
    )
    assert update_response.status_code == 404
    assert update_response.json()["detail"] == "Account not found"

    db.expire_all()
    persisted_payment = db.query(RecurringPayment).filter(
        RecurringPayment.id == payment["id"]
    ).one()
    assert persisted_payment.status == "cancelled"

    # A cancelled payment cannot be processed after its account is archived.
    pay_response = client.post(
        f"/api/recurring-payments/{payment['id']}/pay",
        headers=headers,
        json={
            "expected_payment_date": payment["next_payment_date"],
            "paid_date": date.today().isoformat(),
        },
    )
    assert pay_response.status_code == 400
    assert pay_response.json()["detail"] == "Only active recurring payments can be paid"

    db.expire_all()
    assert db.query(Transaction).filter(
        Transaction.account_id == account["id"]
    ).count() == 0
    assert db.query(RecurringPaymentRecord).filter(
        RecurringPaymentRecord.recurring_payment_id == payment["id"]
    ).count() == 0
    archived = db.query(Account).filter(Account.id == account["id"]).one()
    assert archived.is_archived is True
    assert archived.balance == 25000
