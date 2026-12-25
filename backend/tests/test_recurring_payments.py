from datetime import date
from decimal import Decimal

from app.api.recurring_payments import advance_payment_date
from app.models.account import Account
from app.models.recurring_payment import RecurringPayment
from app.models.recurring_payment_record import RecurringPaymentRecord
from app.models.transaction import Transaction


def test_monthly_recurrence_preserves_month_end_and_day_anchor():
    assert advance_payment_date(date(2025, 1, 31), "monthly") == date(2025, 2, 28)
    assert advance_payment_date(date(2024, 1, 31), "monthly") == date(2024, 2, 29)
    assert advance_payment_date(date(2025, 2, 28), "monthly") == date(2025, 3, 31)
    assert advance_payment_date(date(2025, 1, 15), "monthly") == date(2025, 2, 15)


def test_monthly_schedule_anchor_prevents_day_30_becoming_month_end():
    february = advance_payment_date(
        date(2025, 1, 30), "monthly", monthly_day=30, monthly_end_of_month=False
    )
    march = advance_payment_date(
        february, "monthly", monthly_day=30, monthly_end_of_month=False
    )
    assert february == date(2025, 2, 28)
    assert march == date(2025, 3, 30)

def setup_recurring_user(client, email="recurring@example.com"):
    client.post(
        "/api/auth/register",
        json={
            "name": "Recurring Tester",
            "email": email,
            "password": "TestPassword123",
        },
    )

    login = client.post(
        "/api/auth/login",
        data={
            "username": email,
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


def create_recurring_payment(client, headers, account_id, name, amount, billing_date):
    response = client.post(
        "/api/recurring-payments/",
        headers=headers,
        json={
            "account_id": account_id,
            "name": name,
            "amount": str(amount),
            "category": "Utilities",
            "frequency": "monthly",
            "next_payment_date": billing_date.isoformat(),
        },
    )
    assert response.status_code == 201
    return response.json()


def record_recurring_payment(client, headers, payment_id, billing_date, paid_date=None):
    paid_date = paid_date or billing_date
    return client.post(
        f"/api/recurring-payments/{payment_id}/pay",
        headers=headers,
        json={
            "expected_payment_date": billing_date.isoformat(),
            "paid_date": paid_date.isoformat(),
        },
    )


def reverse_recurring_payment(client, headers, payment_id, record_id):
    return client.post(
        f"/api/recurring-payments/{payment_id}/history/{record_id}/reverse",
        headers=headers,
    )


def database_account_balance(db, account_id):
    db.expire_all()
    return db.query(Account).filter(Account.id == account_id).one().balance


def test_recorded_payment_is_returned_in_history_with_linked_details(client, db):
    headers, account_id = setup_recurring_user(client)
    billing_date = date.today()
    payment = create_recurring_payment(
        client, headers, account_id, "Internet", Decimal("649.25"), billing_date
    )

    recorded = record_recurring_payment(
        client, headers, payment["id"], billing_date
    )
    assert recorded.status_code == 200
    transaction_id = recorded.json()["transaction_id"]

    history_response = client.get(
        f"/api/recurring-payments/{payment['id']}/history",
        headers=headers,
    )

    assert history_response.status_code == 200
    history = history_response.json()
    assert len(history) == 1
    item = history[0]
    assert item["recurring_payment_id"] == payment["id"]
    assert item["billing_date"] == billing_date.isoformat()
    assert item["paid_date"] == billing_date.isoformat()
    assert Decimal(str(item["amount"])) == Decimal("649.25")
    assert item["transaction_id"] == transaction_id
    assert item["status"] == "recorded"
    assert item["reversed_at"] is None
    assert item["reversal_reason"] is None

    record = db.query(RecurringPaymentRecord).filter(
        RecurringPaymentRecord.id == item["id"]
    ).one()
    transaction = db.query(Transaction).filter(
        Transaction.id == transaction_id
    ).one()
    assert record.amount == Decimal("649.25")
    assert record.billing_date == billing_date
    assert record.paid_date == billing_date
    assert record.status == "recorded"
    assert record.transaction_id == transaction_id
    assert transaction.transaction_type == "expense"
    assert transaction.account_id == account_id
    assert transaction.category == payment["category"]
    assert transaction.transaction_date == billing_date
    assert transaction.amount == Decimal("649.25")
    assert database_account_balance(db, account_id) == Decimal("49350.75")


def test_reversal_restores_balance_and_preserves_history_and_unrelated_records(client, db):
    headers, account_id = setup_recurring_user(client)
    billing_date = date.today()
    unrelated_transaction_response = client.post(
        "/api/transactions/",
        headers=headers,
        json={
            "account_id": account_id,
            "transaction_type": "income",
            "amount": "350.25",
            "category": "Salary",
            "transaction_date": billing_date.isoformat(),
        },
    )
    assert unrelated_transaction_response.status_code == 201
    unrelated_transaction_id = unrelated_transaction_response.json()["id"]

    payment = create_recurring_payment(
        client, headers, account_id, "Internet", Decimal("800.00"), billing_date
    )
    unrelated_payment = create_recurring_payment(
        client,
        headers,
        account_id,
        "Phone plan",
        Decimal("100.00"),
        billing_date,
    )
    recorded = record_recurring_payment(
        client, headers, payment["id"], billing_date
    )
    assert recorded.status_code == 200
    transaction_id = recorded.json()["transaction_id"]
    record_id = db.query(RecurringPaymentRecord.id).filter(
        RecurringPaymentRecord.transaction_id == transaction_id
    ).one()[0]

    response = reverse_recurring_payment(
        client, headers, payment["id"], record_id
    )

    assert response.status_code == 200
    body = response.json()
    assert body["id"] == record_id
    assert body["recurring_payment_id"] == payment["id"]
    assert body["billing_date"] == billing_date.isoformat()
    assert body["paid_date"] == billing_date.isoformat()
    assert Decimal(str(body["amount"])) == Decimal("800.00")
    assert body["transaction_id"] is None
    assert body["status"] == "reversed"
    assert body["reversed_at"] is not None
    assert body["reversal_reason"] == "User reversed recorded payment"

    assert database_account_balance(db, account_id) == Decimal("50350.25")
    assert db.query(Transaction).filter(Transaction.id == transaction_id).count() == 0
    unrelated_transaction = db.query(Transaction).filter(
        Transaction.id == unrelated_transaction_id
    ).one()
    assert unrelated_transaction.transaction_type == "income"
    assert unrelated_transaction.amount == Decimal("350.25")

    record = db.query(RecurringPaymentRecord).filter(
        RecurringPaymentRecord.id == record_id
    ).one()
    assert record.status == "reversed"
    assert record.transaction_id is None
    assert record.reversal_reason == "User reversed recorded payment"
    assert record.reversed_at is not None
    assert db.query(RecurringPaymentRecord).filter(
        RecurringPaymentRecord.recurring_payment_id == payment["id"]
    ).count() == 1

    db.expire_all()
    target_payment = db.query(RecurringPayment).filter(
        RecurringPayment.id == payment["id"]
    ).one()
    untouched_payment = db.query(RecurringPayment).filter(
        RecurringPayment.id == unrelated_payment["id"]
    ).one()
    assert target_payment.next_payment_date == billing_date
    assert untouched_payment.status == "active"
    assert untouched_payment.next_payment_date == billing_date

    history_after_reversal = client.get(
        f"/api/recurring-payments/{payment['id']}/history",
        headers=headers,
    )
    assert history_after_reversal.status_code == 200
    assert len(history_after_reversal.json()) == 1
    assert history_after_reversal.json()[0]["id"] == record_id
    assert history_after_reversal.json()[0]["status"] == "reversed"
    assert history_after_reversal.json()[0]["transaction_id"] is None


def test_repeated_reversal_is_rejected_without_duplicate_credit_or_history(client, db):
    headers, account_id = setup_recurring_user(client)
    billing_date = date.today()
    payment = create_recurring_payment(
        client, headers, account_id, "Internet", Decimal("800.00"), billing_date
    )
    recorded = record_recurring_payment(
        client, headers, payment["id"], billing_date
    )
    transaction_id = recorded.json()["transaction_id"]
    record_id = db.query(RecurringPaymentRecord.id).filter(
        RecurringPaymentRecord.transaction_id == transaction_id
    ).one()[0]

    first_reversal = reverse_recurring_payment(
        client, headers, payment["id"], record_id
    )
    assert first_reversal.status_code == 200
    balance_after_first_reversal = database_account_balance(db, account_id)
    assert balance_after_first_reversal == Decimal("50000.00")

    second_reversal = reverse_recurring_payment(
        client, headers, payment["id"], record_id
    )

    assert second_reversal.status_code == 409
    assert second_reversal.json()["detail"] == "This payment has already been reversed"
    assert database_account_balance(db, account_id) == balance_after_first_reversal
    assert db.query(Transaction).filter(Transaction.id == transaction_id).count() == 0
    assert db.query(RecurringPaymentRecord).filter(
        RecurringPaymentRecord.recurring_payment_id == payment["id"]
    ).count() == 1
    record = db.query(RecurringPaymentRecord).filter(
        RecurringPaymentRecord.id == record_id
    ).one()
    assert record.status == "reversed"
    assert record.transaction_id is None
    assert record.reversal_reason == "User reversed recorded payment"


def test_reversal_of_non_expense_linked_transaction_fails_without_mutation(client, db):
    headers, account_id = setup_recurring_user(client)
    billing_date = date.today()
    payment = create_recurring_payment(
        client, headers, account_id, "Internet", Decimal("800.00"), billing_date
    )
    recorded = record_recurring_payment(
        client, headers, payment["id"], billing_date
    )
    transaction_id = recorded.json()["transaction_id"]
    record_id = db.query(RecurringPaymentRecord.id).filter(
        RecurringPaymentRecord.transaction_id == transaction_id
    ).one()[0]

    # Simulate an inconsistent ledger row to exercise the router's explicit
    # guard. The normal transaction API rejects edits to recorded payments.
    linked_transaction = db.query(Transaction).filter(
        Transaction.id == transaction_id
    ).one()
    linked_transaction.transaction_type = "income"
    db.commit()
    balance_before_reversal = database_account_balance(db, account_id)
    payment_before_reversal = db.query(RecurringPayment).filter(
        RecurringPayment.id == payment["id"]
    ).one()
    next_payment_date_before_reversal = payment_before_reversal.next_payment_date

    response = reverse_recurring_payment(
        client, headers, payment["id"], record_id
    )

    assert response.status_code == 409
    assert response.json()["detail"] == (
        "The linked transaction is not an expense and cannot be reversed automatically"
    )
    assert database_account_balance(db, account_id) == balance_before_reversal
    unchanged_transaction = db.query(Transaction).filter(
        Transaction.id == transaction_id
    ).one()
    assert unchanged_transaction.transaction_type == "income"
    record = db.query(RecurringPaymentRecord).filter(
        RecurringPaymentRecord.id == record_id
    ).one()
    assert record.status == "recorded"
    assert record.transaction_id == transaction_id
    assert record.reversed_at is None
    assert record.reversal_reason is None
    unchanged_payment = db.query(RecurringPayment).filter(
        RecurringPayment.id == payment["id"]
    ).one()
    assert unchanged_payment.next_payment_date == next_payment_date_before_reversal


def test_payment_history_and_reversal_are_scoped_and_invalid_ids_do_not_mutate(client, db):
    owner_headers, owner_account_id = setup_recurring_user(client)
    billing_date = date.today()
    payment = create_recurring_payment(
        client, owner_headers, owner_account_id,
        "Internet", Decimal("800.00"), billing_date,
    )
    recorded = record_recurring_payment(
        client, owner_headers, payment["id"], billing_date
    )
    transaction_id = recorded.json()["transaction_id"]
    record_id = db.query(RecurringPaymentRecord.id).filter(
        RecurringPaymentRecord.transaction_id == transaction_id
    ).one()[0]

    other_headers, other_account_id = setup_recurring_user(
        client, "other-recurring@example.com"
    )
    balance_before = database_account_balance(db, owner_account_id)

    foreign_history = client.get(
        f"/api/recurring-payments/{payment['id']}/history",
        headers=other_headers,
    )
    assert foreign_history.status_code == 404
    assert foreign_history.json()["detail"] == "Recurring payment not found"

    foreign_reversal = reverse_recurring_payment(
        client, other_headers, payment["id"], record_id
    )
    assert foreign_reversal.status_code == 404
    assert foreign_reversal.json()["detail"] == "Recurring payment not found"

    missing_payment_history = client.get(
        "/api/recurring-payments/999999/history",
        headers=owner_headers,
    )
    assert missing_payment_history.status_code == 404
    assert missing_payment_history.json()["detail"] == "Recurring payment not found"

    missing_payment_reversal = reverse_recurring_payment(
        client, owner_headers, 999999, record_id
    )
    assert missing_payment_reversal.status_code == 404
    assert missing_payment_reversal.json()["detail"] == "Recurring payment not found"

    missing_record_reversal = reverse_recurring_payment(
        client, owner_headers, payment["id"], 999999
    )
    assert missing_record_reversal.status_code == 404
    assert missing_record_reversal.json()["detail"] == "Payment history record not found"

    assert database_account_balance(db, owner_account_id) == balance_before
    assert database_account_balance(db, other_account_id) == Decimal("50000.00")
    assert db.query(Transaction).filter(Transaction.id == transaction_id).count() == 1
    record = db.query(RecurringPaymentRecord).filter(
        RecurringPaymentRecord.id == record_id
    ).one()
    assert record.status == "recorded"
    assert record.transaction_id == transaction_id
    assert record.reversed_at is None
    assert record.reversal_reason is None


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


def test_monthly_payment_keeps_january_31_schedule_through_february(client):
    headers, account_id = setup_recurring_user(client)
    payment_response = client.post(
        "/api/recurring-payments/",
        headers=headers,
        json={
            "account_id": account_id,
            "name": "Month end service",
            "amount": "100.00",
            "category": "Utilities",
            "frequency": "monthly",
            "next_payment_date": "2025-01-31",
        },
    )
    assert payment_response.status_code == 201
    payment_id = payment_response.json()["id"]

    january = client.post(
        f"/api/recurring-payments/{payment_id}/pay",
        headers=headers,
        json={"expected_payment_date": "2025-01-31", "paid_date": "2025-01-31"},
    )
    assert january.status_code == 200
    assert january.json()["recurring_payment"]["next_payment_date"] == "2025-02-28"

    february = client.post(
        f"/api/recurring-payments/{payment_id}/pay",
        headers=headers,
        json={"expected_payment_date": "2025-02-28", "paid_date": "2025-02-28"},
    )
    assert february.status_code == 200
    assert february.json()["recurring_payment"]["next_payment_date"] == "2025-03-31"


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


def test_recurring_payment_with_insufficient_balance_changes_no_records(client, db):
    headers, _ = setup_recurring_user(client)
    account = client.post(
        "/api/accounts/",
        headers=headers,
        json={
            "name": "Low balance account",
            "account_type": "savings",
            "balance": "500.00",
            "currency": "INR",
        },
    ).json()
    payment = client.post(
        "/api/recurring-payments/",
        headers=headers,
        json={
            "account_id": account["id"],
            "name": "Large bill",
            "amount": "750.00",
            "category": "Utilities",
            "frequency": "monthly",
            "next_payment_date": date.today().isoformat(),
        },
    ).json()

    response = client.post(
        f"/api/recurring-payments/{payment['id']}/pay",
        headers=headers,
        json={
            "expected_payment_date": date.today().isoformat(),
            "paid_date": date.today().isoformat(),
        },
    )

    assert response.status_code == 409
    assert float(client.get(f"/api/accounts/{account['id']}", headers=headers).json()["balance"]) == 500.00
    assert db.query(Transaction).filter(Transaction.account_id == account["id"]).count() == 0
    assert db.query(RecurringPaymentRecord).filter(
        RecurringPaymentRecord.recurring_payment_id == payment["id"]
    ).count() == 0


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
