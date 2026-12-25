from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta
from decimal import Decimal
import os
from pathlib import Path
from threading import Barrier
from uuid import uuid4

import pytest
from dotenv import dotenv_values
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session

from app.api.deps import get_db
from app.core.security import create_access_token, hash_password
from app.main import app
from app.models.account import Account
from app.models.recurring_payment import RecurringPayment
from app.models.recurring_payment_record import RecurringPaymentRecord
from app.models.transaction import Transaction
from app.models.user import User


backend_dir = Path(__file__).resolve().parents[1]
test_env = dotenv_values(backend_dir / ".env.test")
TEST_DATABASE_URL = (
    os.environ.get("TEST_DATABASE_URL")
    or test_env.get("TEST_DATABASE_URL")
)

if not TEST_DATABASE_URL or make_url(TEST_DATABASE_URL).database != "clover_test":
    raise RuntimeError("Concurrency tests require the dedicated clover_test database")


@pytest.fixture
def concurrency_engine():
    engine = create_engine(
        TEST_DATABASE_URL,
        pool_pre_ping=True,
        pool_size=5,
        max_overflow=0,
    )
    yield engine
    engine.dispose()


@pytest.fixture
def independent_request_sessions(concurrency_engine):
    previous_override = app.dependency_overrides.get(get_db)
    had_previous_override = get_db in app.dependency_overrides

    def get_independent_db():
        db = Session(concurrency_engine)
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = get_independent_db
    try:
        yield
    finally:
        if had_previous_override:
            app.dependency_overrides[get_db] = previous_override
        else:
            app.dependency_overrides.pop(get_db, None)


def create_financial_state(
    engine,
    *,
    balance,
    recurring_payment=None,
    transaction=None,
):
    user_id = None
    with Session(engine) as db:
        user = User(
            name="Concurrency Tester",
            email=f"concurrency-{uuid4().hex}@example.com",
            hashed_password=hash_password("ConcurrencyTestPassword123"),
        )
        db.add(user)
        db.flush()
        user_id = user.id

        account = Account(
            user_id=user.id,
            name="Concurrency account",
            account_type="checking",
            balance=Decimal(balance),
            currency="INR",
        )
        db.add(account)
        db.flush()

        payment = None
        if recurring_payment:
            payment = RecurringPayment(
                user_id=user.id,
                account_id=account.id,
                name="Concurrent bill",
                amount=Decimal(recurring_payment["amount"]),
                category="Utilities",
                frequency=recurring_payment["frequency"],
                next_payment_date=recurring_payment["next_payment_date"],
                monthly_day=None,
                monthly_end_of_month=False,
                status="active",
            )
            db.add(payment)

        original_transaction = None
        if transaction:
            original_transaction = Transaction(
                user_id=user.id,
                account_id=account.id,
                transaction_type=transaction["transaction_type"],
                amount=Decimal(transaction["amount"]),
                category=transaction["category"],
                transaction_date=transaction["transaction_date"],
            )
            db.add(original_transaction)

        db.commit()
        return {
            "user_id": user_id,
            "account_id": account.id,
            "payment_id": payment.id if payment else None,
            "transaction_id": (
                original_transaction.id if original_transaction else None
            ),
            "token": create_access_token(user_id),
        }


def delete_financial_state(engine, user_id):
    with Session(engine) as db:
        db.query(RecurringPaymentRecord).filter(
            RecurringPaymentRecord.recurring_payment_id.in_(
                select(RecurringPayment.id).where(
                    RecurringPayment.user_id == user_id
                )
            )
        ).delete(synchronize_session=False)
        db.query(Transaction).filter(Transaction.user_id == user_id).delete(
            synchronize_session=False
        )
        db.query(RecurringPayment).filter(
            RecurringPayment.user_id == user_id
        ).delete(synchronize_session=False)
        db.query(Account).filter(Account.user_id == user_id).delete(
            synchronize_session=False
        )
        db.query(User).filter(User.id == user_id).delete(synchronize_session=False)
        db.commit()


def run_concurrent_requests(headers, requests):
    barrier = Barrier(len(requests) + 1)

    def send_request(method, path, payload):
        with TestClient(app) as client:
            barrier.wait(timeout=15)
            response = client.request(
                method,
                path,
                headers=headers,
                json=payload,
            )
            body = response.json() if response.content else None
            return response.status_code, body

    with ThreadPoolExecutor(max_workers=len(requests)) as executor:
        futures = [
            executor.submit(send_request, method, path, payload)
            for method, path, payload in requests
        ]
        barrier.wait(timeout=15)
        return [future.result(timeout=30) for future in futures]


def test_simultaneous_expenses_cannot_overdraw_one_account(
    concurrency_engine,
    independent_request_sessions,
):
    state = create_financial_state(concurrency_engine, balance="100.00")
    try:
        headers = {"Authorization": f"Bearer {state['token']}"}
        payload = {
            "account_id": state["account_id"],
            "transaction_type": "expense",
            "amount": "100.00",
            "category": "Concurrent expense",
            "transaction_date": date.today().isoformat(),
        }

        responses = run_concurrent_requests(
            headers,
            [
                ("POST", "/api/transactions/", payload),
                ("POST", "/api/transactions/", payload),
            ],
        )

        assert sorted(status for status, _ in responses) == [201, 409]
        with Session(concurrency_engine) as db:
            account = db.query(Account).filter(
                Account.id == state["account_id"]
            ).one()
            expenses = db.query(Transaction).filter(
                Transaction.user_id == state["user_id"],
                Transaction.account_id == state["account_id"],
                Transaction.category == "Concurrent expense",
            ).all()

            assert account.balance == Decimal("0.00")
            assert len(expenses) == 1
            assert expenses[0].amount == Decimal("100.00")
            assert expenses[0].transaction_type == "expense"
            assert account.balance >= Decimal("0.00")
    finally:
        delete_financial_state(concurrency_engine, state["user_id"])


def test_simultaneous_recurring_payment_recording_charges_once(
    concurrency_engine,
    independent_request_sessions,
):
    billing_date = date.today()
    state = create_financial_state(
        concurrency_engine,
        balance="1000.00",
        recurring_payment={
            "amount": "250.00",
            "frequency": "weekly",
            "next_payment_date": billing_date,
        },
    )
    try:
        headers = {"Authorization": f"Bearer {state['token']}"}
        payload = {
            "expected_payment_date": billing_date.isoformat(),
            "paid_date": billing_date.isoformat(),
        }
        path = f"/api/recurring-payments/{state['payment_id']}/pay"

        responses = run_concurrent_requests(
            headers,
            [("POST", path, payload), ("POST", path, payload)],
        )

        assert sorted(status for status, _ in responses) == [200, 409]
        with Session(concurrency_engine) as db:
            account = db.query(Account).filter(
                Account.id == state["account_id"]
            ).one()
            payment = db.query(RecurringPayment).filter(
                RecurringPayment.id == state["payment_id"]
            ).one()
            records = db.query(RecurringPaymentRecord).filter(
                RecurringPaymentRecord.recurring_payment_id == state["payment_id"]
            ).all()
            transactions = db.query(Transaction).filter(
                Transaction.user_id == state["user_id"],
                Transaction.account_id == state["account_id"],
            ).all()

            assert account.balance == Decimal("750.00")
            assert len(records) == 1
            assert records[0].status == "recorded"
            assert records[0].amount == Decimal("250.00")
            assert records[0].billing_date == billing_date
            assert records[0].transaction_id is not None
            assert len(transactions) == 1
            assert transactions[0].id == records[0].transaction_id
            assert transactions[0].amount == Decimal("250.00")
            assert transactions[0].transaction_type == "expense"
            assert payment.next_payment_date == billing_date + timedelta(days=7)
    finally:
        delete_financial_state(concurrency_engine, state["user_id"])


def test_transaction_update_racing_with_delete_leaves_consistent_balance(
    concurrency_engine,
    independent_request_sessions,
):
    state = create_financial_state(
        concurrency_engine,
        balance="900.00",
        transaction={
            "transaction_type": "expense",
            "amount": "100.00",
            "category": "Original expense",
            "transaction_date": date.today(),
        },
    )
    try:
        headers = {"Authorization": f"Bearer {state['token']}"}
        transaction_path = f"/api/transactions/{state['transaction_id']}"
        update_payload = {
            "account_id": state["account_id"],
            "transaction_type": "expense",
            "amount": "250.00",
            "category": "Updated expense",
            "transaction_date": date.today().isoformat(),
        }

        update_response, delete_response = run_concurrent_requests(
            headers,
            [
                ("PUT", transaction_path, update_payload),
                ("DELETE", transaction_path, None),
            ],
        )

        assert delete_response[0] == 204
        assert update_response[0] in (200, 404)
        with Session(concurrency_engine) as db:
            account = db.query(Account).filter(
                Account.id == state["account_id"]
            ).one()
            remaining = db.query(Transaction).filter(
                Transaction.id == state["transaction_id"]
            ).all()

            assert account.balance == Decimal("1000.00")
            assert remaining == []
    finally:
        delete_financial_state(concurrency_engine, state["user_id"])
