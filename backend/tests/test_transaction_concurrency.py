from concurrent.futures import ThreadPoolExecutor
from datetime import date
from decimal import Decimal
from threading import Barrier
from uuid import uuid4

from sqlalchemy.orm import Session
import app.api.transactions as transactions_api

from app.models.account import Account
from app.models.transaction import Transaction
from app.models.user import User


def _create_user_and_account(client_factory, balance="1000.00"):
    email = f"concurrency-{uuid4().hex}@example.com"

    with client_factory() as client:
        registered = client.post(
            "/api/auth/register",
            json={
                "name": "Concurrency Tester",
                "email": email,
                "password": "TestPassword123",
            },
        )
        assert registered.status_code == 201

        login = client.post(
            "/api/auth/login",
            data={"username": email, "password": "TestPassword123"},
        )
        assert login.status_code == 200
        headers = {"Authorization": f"Bearer {login.json()['access_token']}"}

        account_response = client.post(
            "/api/accounts/",
            headers=headers,
            json={
                "name": "Concurrency Account",
                "account_type": "savings",
                "balance": balance,
                "currency": "INR",
            },
        )
        assert account_response.status_code == 201

    return email, headers, account_response.json()["id"]


def _get_balance(client_factory, headers, account_id):
    with client_factory() as client:
        response = client.get(f"/api/accounts/{account_id}", headers=headers)
    assert response.status_code == 200
    return Decimal(response.json()["balance"])


def _cleanup_user(test_database_engine, email):
    # These tests commit through independent sessions, so explicitly remove
    # their data from the dedicated clover_test database after each test.
    with Session(test_database_engine) as cleanup:
        user = cleanup.query(User).filter(User.email == email).one_or_none()
        if user is None:
            return
        cleanup.query(Transaction).filter(
            Transaction.user_id == user.id
        ).delete(synchronize_session=False)
        cleanup.query(Account).filter(
            Account.user_id == user.id
        ).delete(synchronize_session=False)
        cleanup.query(User).filter(User.id == user.id).delete(
            synchronize_session=False
        )
        cleanup.commit()


def test_concurrent_expenses_cannot_spend_same_balance(
    concurrent_client_factory, test_database_engine
):
    email, headers, account_id = _create_user_and_account(
        concurrent_client_factory,
        balance="100.00",
    )
    barrier = Barrier(2)

    def spend():
        with concurrent_client_factory() as client:
            barrier.wait(timeout=10)
            return client.post(
                "/api/transactions/",
                headers=headers,
                json={
                    "account_id": account_id,
                    "transaction_type": "expense",
                    "amount": "80.00",
                    "category": "Concurrent purchase",
                    "transaction_date": date.today().isoformat(),
                },
            )

    try:
        with ThreadPoolExecutor(max_workers=2) as executor:
            responses = list(executor.map(lambda _: spend(), range(2)))

        assert sorted(response.status_code for response in responses) == [201, 409]
        assert _get_balance(
            concurrent_client_factory, headers, account_id
        ) == Decimal("20.00")

        with concurrent_client_factory() as client:
            transactions = client.get("/api/transactions/", headers=headers)
        assert transactions.status_code == 200
        assert len(transactions.json()) == 1
    finally:
        _cleanup_user(test_database_engine, email)


def test_concurrent_updates_to_same_transaction_preserve_balance(
    concurrent_client_factory, test_database_engine
):
    email, headers, account_id = _create_user_and_account(
        concurrent_client_factory,
        balance="1000.00",
    )
    try:
        with concurrent_client_factory() as client:
            created = client.post(
                "/api/transactions/",
                headers=headers,
                json={
                    "account_id": account_id,
                    "transaction_type": "expense",
                    "amount": "50.00",
                    "category": "Initial purchase",
                    "transaction_date": date.today().isoformat(),
                },
            )
        assert created.status_code == 201
        transaction_id = created.json()["id"]
        barrier = Barrier(2)

        def update(amount):
            with concurrent_client_factory() as client:
                barrier.wait(timeout=10)
                return client.put(
                    f"/api/transactions/{transaction_id}",
                    headers=headers,
                    json={
                        "account_id": account_id,
                        "transaction_type": "expense",
                        "amount": amount,
                        "category": "Updated purchase",
                        "transaction_date": date.today().isoformat(),
                    },
                )

        with ThreadPoolExecutor(max_workers=2) as executor:
            responses = list(executor.map(update, ["100.00", "200.00"]))

        assert all(response.status_code == 200 for response in responses)

        with concurrent_client_factory() as client:
            persisted = client.get(
                f"/api/transactions/{transaction_id}",
                headers=headers,
            )
        assert persisted.status_code == 200
        final_amount = Decimal(persisted.json()["amount"])
        assert final_amount in {Decimal("100.00"), Decimal("200.00")}
        assert _get_balance(
            concurrent_client_factory, headers, account_id
        ) == Decimal("1000.00") - final_amount
    finally:
        _cleanup_user(test_database_engine, email)



def test_failed_update_rolls_back_balance_and_transaction(
    concurrent_client_factory, test_database_engine, monkeypatch
):
    email, headers, account_id = _create_user_and_account(
        concurrent_client_factory,
        balance="1000.00",
    )
    try:
        with concurrent_client_factory() as client:
            created = client.post(
                "/api/transactions/",
                headers=headers,
                json={
                    "account_id": account_id,
                    "transaction_type": "expense",
                    "amount": "100.00",
                    "category": "Original purchase",
                    "transaction_date": date.today().isoformat(),
                },
            )
        assert created.status_code == 201
        transaction_id = created.json()["id"]

        original_apply = transactions_api.apply_balance_change
        calls = 0

        def fail_after_second_balance_change(*args, **kwargs):
            nonlocal calls
            calls += 1
            original_apply(*args, **kwargs)
            if calls == 2:
                raise RuntimeError("simulated failure after balance mutation")

        monkeypatch.setattr(
            transactions_api,
            "apply_balance_change",
            fail_after_second_balance_change,
        )

        # A server exception is expected. The request's SQLAlchemy Session
        # must roll back its uncommitted balance and transaction mutations.
        with concurrent_client_factory(raise_server_exceptions=False) as client:
            failed = client.put(
                f"/api/transactions/{transaction_id}",
                headers=headers,
                json={
                    "account_id": account_id,
                    "transaction_type": "expense",
                    "amount": "200.00",
                    "category": "Updated purchase",
                    "transaction_date": date.today().isoformat(),
                },
            )

        assert failed.status_code == 500
        assert _get_balance(
            concurrent_client_factory, headers, account_id
        ) == Decimal("900.00")

        with concurrent_client_factory() as client:
            persisted = client.get(
                f"/api/transactions/{transaction_id}",
                headers=headers,
            )
        assert persisted.status_code == 200
        assert Decimal(persisted.json()["amount"]) == Decimal("100.00")
        assert persisted.json()["category"] == "Original purchase"
    finally:
        _cleanup_user(test_database_engine, email)


def test_concurrent_opposite_account_moves_do_not_deadlock_or_corrupt_balances(
    concurrent_client_factory, test_database_engine
):
    email, headers, account_a_id = _create_user_and_account(
        concurrent_client_factory,
        balance="1000.00",
    )

    try:
        with concurrent_client_factory() as client:
            account_b_response = client.post(
                "/api/accounts/",
                headers=headers,
                json={
                    "name": "Second concurrency account",
                    "account_type": "savings",
                    "balance": "1000.00",
                    "currency": "INR",
                },
            )
            assert account_b_response.status_code == 201
            account_b_id = account_b_response.json()["id"]

            transaction_a = client.post(
                "/api/transactions/",
                headers=headers,
                json={
                    "account_id": account_a_id,
                    "transaction_type": "expense",
                    "amount": "100.00",
                    "category": "Move A",
                    "transaction_date": date.today().isoformat(),
                },
            )
            transaction_b = client.post(
                "/api/transactions/",
                headers=headers,
                json={
                    "account_id": account_b_id,
                    "transaction_type": "expense",
                    "amount": "200.00",
                    "category": "Move B",
                    "transaction_date": date.today().isoformat(),
                },
            )

        assert transaction_a.status_code == 201
        assert transaction_b.status_code == 201
        barrier = Barrier(2)

        def move(transaction_id, target_account_id, amount):
            with concurrent_client_factory() as client:
                barrier.wait(timeout=10)
                return client.put(
                    f"/api/transactions/{transaction_id}",
                    headers=headers,
                    json={
                        "account_id": target_account_id,
                        "transaction_type": "expense",
                        "amount": amount,
                        "category": "Moved expense",
                        "transaction_date": date.today().isoformat(),
                    },
                )

        with ThreadPoolExecutor(max_workers=2) as executor:
            future_a = executor.submit(
                move, transaction_a.json()["id"], account_b_id, "100.00"
            )
            future_b = executor.submit(
                move, transaction_b.json()["id"], account_a_id, "200.00"
            )
            response_a = future_a.result(timeout=20)
            response_b = future_b.result(timeout=20)

        assert response_a.status_code == 200
        assert response_b.status_code == 200
        assert _get_balance(
            concurrent_client_factory, headers, account_a_id
        ) == Decimal("800.00")
        assert _get_balance(
            concurrent_client_factory, headers, account_b_id
        ) == Decimal("900.00")
    finally:
        _cleanup_user(test_database_engine, email)
