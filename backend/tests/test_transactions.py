
from decimal import Decimal

import pytest

from app.models.account import Account
from app.models.transaction import Transaction


def register_and_login(client):
    registered = client.post(
        "/api/auth/register",
        json={
            "name": "Test User",
            "email": "accounts@example.com",
            "password": "TestPassword123",
        },
    )
    assert registered.status_code == 201

    response = client.post(
        "/api/auth/login",
        data={
            "username": "accounts@example.com",
            "password": "TestPassword123",
        },
    )
    assert response.status_code == 200

    token = response.json()["access_token"]

    return {"Authorization": f"Bearer {token}"}

def setup_user_and_account(client):
    registered = client.post(
        "/api/auth/register",
        json={
            "name": "Transaction Tester",
            "email": "transactions@example.com",
            "password": "TestPassword123",
        },
    )
    assert registered.status_code == 201

    login = client.post(
        "/api/auth/login",
        data={
            "username": "transactions@example.com",
            "password": "TestPassword123",
        },
    )
    assert login.status_code == 200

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
    assert account.status_code == 201

    return headers, account.json()["id"]


def get_balance(client, headers, account_id):
    response = client.get(
        f"/api/accounts/{account_id}",
        headers=headers,
    )

    assert response.status_code == 200
    return Decimal(response.json()["balance"])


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
    assert get_balance(client, headers, account_id) == Decimal("8500.00")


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
    assert get_balance(client, headers, account_id) == Decimal("15000.00")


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
    assert get_balance(client, headers, account_id) == Decimal("10000.00")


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
    assert get_balance(client, headers, account_id) == Decimal("7000.00")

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

    assert Decimal(updated_account.json()["balance"]) == Decimal("5000.00")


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

    assert Decimal(updated_account.json()["balance"]) == Decimal("4000.00")
    unchanged_transaction = client.get(
        f"/api/transactions/{transaction['id']}",
        headers=headers,
    )
    assert Decimal(unchanged_transaction.json()["amount"]) == Decimal("1000.00")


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
    assert Decimal(updated.json()["amount"]) == Decimal("1500.00")
    assert get_balance(client, headers, account_id) == Decimal("11500.00")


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
    assert get_balance(client, headers, old_account_id) == Decimal("10000.00")
    assert get_balance(client, headers, new_account["id"]) == Decimal("8000.00")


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
    assert get_balance(client, headers, account_id) == Decimal("10000.00")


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
    assert get_balance(client, headers, account_id) == Decimal("1000.00")

    deleted = client.delete(
        f"/api/transactions/{income['id']}",
        headers=headers,
    )
    assert deleted.status_code == 409
    assert get_balance(client, headers, account_id) == Decimal("1000.00")
    assert client.get(f"/api/transactions/{income['id']}", headers=headers).status_code == 200

def test_update_income_after_spending_when_final_balance_remains_nonnegative(client):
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
    )
    assert income.status_code == 201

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
    assert get_balance(client, headers, account_id) == Decimal("1000.00")

    # Reversing the old income alone would temporarily make the balance
    # negative, but replacing it with a larger income has a valid net effect.
    update_response = client.put(
        f"/api/transactions/{income.json()['id']}",
        headers=headers,
        json={
            "account_id": account_id,
            "transaction_type": "income",
            "amount": "6000.00",
            "category": "Updated salary",
            "transaction_date": "2026-12-20",
        },
    )

    assert update_response.status_code == 200
    assert Decimal(update_response.json()["amount"]) == Decimal("6000.00")
    assert get_balance(client, headers, account_id) == Decimal("2000.00")


def test_cannot_update_income_if_final_balance_would_be_negative(client):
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
    )
    assert income.status_code == 201
    income_id = income.json()["id"]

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
    assert get_balance(client, headers, account_id) == Decimal("1000.00")

    update_response = client.put(
        f"/api/transactions/{income_id}",
        headers=headers,
        json={
            "account_id": account_id,
            "transaction_type": "income",
            "amount": "3000.00",
            "category": "Reduced salary",
            "transaction_date": "2026-12-20",
        },
    )

    assert update_response.status_code == 409
    assert update_response.json()["detail"] == "Insufficient account balance"
    assert get_balance(client, headers, account_id) == Decimal("1000.00")

    unchanged = client.get(
        f"/api/transactions/{income_id}",
        headers=headers,
    )
    assert unchanged.status_code == 200
    assert unchanged.json()["transaction_type"] == "income"
    assert Decimal(unchanged.json()["amount"]) == Decimal("5000.00")
    assert unchanged.json()["category"] == "Salary"
    assert unchanged.json()["account_id"] == account_id


def test_cannot_move_spent_income_if_source_account_would_be_negative(client):
    headers, source_account_id = setup_user_and_account(client)

    target_response = client.post(
        "/api/accounts/",
        headers=headers,
        json={
            "name": "Second account",
            "account_type": "savings",
            "balance": "5000.00",
            "currency": "INR",
        },
    )
    assert target_response.status_code == 201
    target_account_id = target_response.json()["id"]

    income = client.post(
        "/api/transactions/",
        headers=headers,
        json={
            "account_id": source_account_id,
            "transaction_type": "income",
            "amount": "5000.00",
            "category": "Salary",
            "transaction_date": "2026-12-20",
        },
    )
    assert income.status_code == 201

    expense = client.post(
        "/api/transactions/",
        headers=headers,
        json={
            "account_id": source_account_id,
            "transaction_type": "expense",
            "amount": "14000.00",
            "category": "Purchase",
            "transaction_date": "2026-12-21",
        },
    )
    assert expense.status_code == 201
    assert get_balance(client, headers, source_account_id) == Decimal("1000.00")
    assert get_balance(client, headers, target_account_id) == Decimal("5000.00")

    update_response = client.put(
        f"/api/transactions/{income.json()['id']}",
        headers=headers,
        json={
            "account_id": target_account_id,
            "transaction_type": "income",
            "amount": "5000.00",
            "category": "Salary",
            "transaction_date": "2026-12-20",
        },
    )

    assert update_response.status_code == 409
    assert update_response.json()["detail"] == (
        "Reversing this transaction would make the original account balance negative"
    )
    assert get_balance(client, headers, source_account_id) == Decimal("1000.00")
    assert get_balance(client, headers, target_account_id) == Decimal("5000.00")

    unchanged = client.get(
        f"/api/transactions/{income.json()['id']}",
        headers=headers,
    )
    assert unchanged.status_code == 200
    assert unchanged.json()["account_id"] == source_account_id
    assert Decimal(unchanged.json()["amount"]) == Decimal("5000.00")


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
    assert Decimal(response.json()[0]["amount"]) == Decimal("300.00")
    assert Decimal(response.json()[1]["amount"]) == Decimal("200.00")

    response = client.get(
        "/api/transactions/",
        headers=headers,
        params={"skip": 2, "limit": 2},
    )

    assert len(response.json()) == 1
    assert Decimal(response.json()[0]["amount"]) == Decimal("100.00")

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


def _transaction_test_auth(client, email="tx-coverage@example.com"):
    registration = client.post(
        "/api/auth/register",
        json={"name": "Transaction Coverage", "email": email, "password": "TestPassword123"},
    )
    assert registration.status_code == 201
    login = client.post(
        "/api/auth/login",
        data={"username": email, "password": "TestPassword123"},
    )
    assert login.status_code == 200
    return {"Authorization": f"Bearer {login.json()['access_token']}"}


def _transaction_test_account(client, headers, name, balance="500.00"):
    response = client.post(
        "/api/accounts/",
        headers=headers,
        json={"name": name, "account_type": "checking", "balance": balance, "currency": "INR"},
    )
    assert response.status_code == 201
    return response.json()["id"]


def _transaction_test_create(client, headers, account_id, **updates):
    payload = {
        "account_id": account_id,
        "transaction_type": "expense",
        "amount": "10.00",
        "category": "Food",
        "description": "Groceries",
        "transaction_date": "2026-01-10",
    }
    payload.update(updates)
    response = client.post("/api/transactions/", headers=headers, json=payload)
    assert response.status_code == 201, response.text
    return response.json()


def _transaction_filter_data(client):
    headers = _transaction_test_auth(client)
    first = _transaction_test_account(client, headers, "Everyday Checking")
    second = _transaction_test_account(client, headers, "Travel Wallet")
    records = {
        "salary": _transaction_test_create(
            client, headers, first, transaction_type="income", amount="100.25",
            category="Salary", description="January pay", transaction_date="2026-01-05",
        ),
        "food": _transaction_test_create(
            client, headers, first, category="Food", description="Market groceries",
            transaction_date="2026-01-10",
        ),
        "travel": _transaction_test_create(
            client, headers, second, category="Travel", description="Bus ticket",
            transaction_date="2026-02-01",
        ),
        "freelance": _transaction_test_create(
            client, headers, second, transaction_type="income", amount="50.00",
            category="Freelance", description="Client payment", transaction_date="2026-02-01",
        ),
    }
    return headers, first, second, records


def test_transaction_filter_contracts_return_exact_records(client):
    headers, first, second, tx = _transaction_filter_data(client)
    cases = [
        ({"transaction_type": "income"}, [tx["freelance"]["id"], tx["salary"]["id"]]),
        ({"transaction_type_values": ["income"]}, [tx["freelance"]["id"], tx["salary"]["id"]]),
        ({"transaction_type_values": ["income"], "transaction_type_mode": "is_not"}, [tx["travel"]["id"], tx["food"]["id"]]),
        ({"category": "Food"}, [tx["food"]["id"]]),
        ({"category_values": ["Food", "Travel"]}, [tx["travel"]["id"], tx["food"]["id"]]),
        ({"category_values": ["Food", "Travel"], "category_mode": "is_not"}, [tx["freelance"]["id"], tx["salary"]["id"]]),
        ({"account_id": first}, [tx["food"]["id"], tx["salary"]["id"]]),
        ({"account_ids": [second]}, [tx["freelance"]["id"], tx["travel"]["id"]]),
        ({"account_ids": [first], "account_mode": "is_not"}, [tx["freelance"]["id"], tx["travel"]["id"]]),
        ({"search": "grocer"}, [tx["food"]["id"]]),
        ({"search": "everyday checking"}, [tx["food"]["id"], tx["salary"]["id"]]),
        ({"start_date": "2026-01-10"}, [tx["freelance"]["id"], tx["travel"]["id"], tx["food"]["id"]]),
        ({"end_date": "2026-01-10"}, [tx["food"]["id"], tx["salary"]["id"]]),
        ({"start_date": "2026-01-10", "end_date": "2026-02-01"}, [tx["freelance"]["id"], tx["travel"]["id"], tx["food"]["id"]]),
        ({"transaction_type": "expense", "start_date": "2026-02-01", "search": "ticket"}, [tx["travel"]["id"]]),
        ({"search": "not-present"}, []),
    ]
    for params, expected_ids in cases:
        response = client.get("/api/transactions/", headers=headers, params=params)
        assert response.status_code == 200, params
        assert [row["id"] for row in response.json()] == expected_ids, params


def test_transaction_pagination_boundaries_and_tie_order(client):
    headers, _, _, tx = _transaction_filter_data(client)
    expected = [tx["freelance"]["id"], tx["travel"]["id"], tx["food"]["id"], tx["salary"]["id"]]
    first = client.get("/api/transactions/", headers=headers, params={"limit": 1})
    middle = client.get("/api/transactions/", headers=headers, params={"skip": 1, "limit": 2})
    past_end = client.get("/api/transactions/", headers=headers, params={"skip": 4, "limit": 10})
    maximum = client.get("/api/transactions/", headers=headers, params={"limit": 100})
    assert first.status_code == middle.status_code == past_end.status_code == maximum.status_code == 200
    assert [row["id"] for row in first.json()] == expected[:1]
    assert [row["id"] for row in middle.json()] == expected[1:3]
    assert past_end.json() == []
    assert [row["id"] for row in maximum.json()] == expected


@pytest.mark.parametrize("params", [
    {"transaction_type": "transfer"}, {"transaction_type_mode": "bad"},
    {"category_mode": "bad"}, {"account_mode": "bad"}, {"search": ""},
    {"search": "s" * 101}, {"account_id": "not-int"}, {"account_ids": "not-int"},
    {"start_date": "2026-02-30"}, {"start_date": "2026-02-02", "end_date": "2026-02-01"},
    {"skip": -1}, {"limit": 0}, {"limit": 101},
])
def test_invalid_transaction_filters_are_rejected(client, params):
    headers = _transaction_test_auth(client)
    response = client.get("/api/transactions/", headers=headers, params=params)
    assert response.status_code == 422


@pytest.mark.parametrize("overrides", [
    {"amount": "0"}, {"amount": "-0.01"}, {"amount": "1.001"},
    {"amount": "1000000000000.00"}, {"transaction_type": "transfer"},
    {"transaction_date": "invalid"}, {"transaction_date": "2026-02-30"},
    {"category": "A"}, {"category": "C" * 51}, {"description": "D" * 256},
])
def test_invalid_creation_preserves_transaction_count_and_balance(client, db, overrides):
    headers, account_id = setup_user_and_account(client)
    before_balance = db.query(Account).filter(Account.id == account_id).one().balance
    before_count = db.query(Transaction).count()
    payload = {"account_id": account_id, "transaction_type": "expense", "amount": "10.25",
               "category": "Food", "description": "Valid", "transaction_date": "2026-02-01"}
    payload.update(overrides)
    response = client.post("/api/transactions/", headers=headers, json=payload)
    assert response.status_code == 422
    db.expire_all()
    assert db.query(Transaction).count() == before_count
    assert db.query(Account).filter(Account.id == account_id).one().balance == before_balance


@pytest.mark.parametrize("missing", ["account_id", "transaction_type", "amount", "category", "transaction_date"])
def test_missing_creation_fields_preserve_database_state(client, db, missing):
    headers, account_id = setup_user_and_account(client)
    payload = {"account_id": account_id, "transaction_type": "expense", "amount": "10.25",
               "category": "Food", "transaction_date": "2026-02-01"}
    payload.pop(missing)
    balance_before = db.query(Account).filter(Account.id == account_id).one().balance
    response = client.post("/api/transactions/", headers=headers, json=payload)
    assert response.status_code == 422
    db.expire_all()
    assert db.query(Transaction).count() == 0
    assert db.query(Account).filter(Account.id == account_id).one().balance == balance_before


def test_creation_accepts_field_maximums_and_fractional_amount(client, db):
    headers, account_id = setup_user_and_account(client)
    category, description = "C" * 50, "D" * 255
    response = client.post("/api/transactions/", headers=headers, json={
        "account_id": account_id, "transaction_type": "expense", "amount": "10.25",
        "category": category, "description": description, "transaction_date": "2026-02-01",
    })
    assert response.status_code == 201
    assert response.json()["category"] == category
    assert response.json()["description"] == description
    assert Decimal(response.json()["amount"]) == Decimal("10.25")
    db.expire_all()
    persisted = db.query(Transaction).filter(Transaction.id == response.json()["id"]).one()
    assert persisted.amount == Decimal("10.25")
    assert db.query(Account).filter(Account.id == account_id).one().balance == Decimal("9989.75")


def test_invalid_account_ids_do_not_create_transactions_or_change_balances(client, db):
    headers, account_id = setup_user_and_account(client)
    foreign_headers = _transaction_test_auth(client, "tx-foreign-account@example.com")
    foreign_id = _transaction_test_account(client, foreign_headers, "Foreign account")
    count = db.query(Transaction).count()
    for invalid_id in (99999999, foreign_id):
        response = client.post("/api/transactions/", headers=headers, json={
            "account_id": invalid_id, "transaction_type": "income", "amount": "12.34",
            "category": "Other", "transaction_date": "2026-02-01",
        })
        assert response.status_code == 404
    db.expire_all()
    assert db.query(Transaction).count() == count
    assert db.query(Account).filter(Account.id == account_id).one().balance == Decimal("10000.00")
    assert db.query(Account).filter(Account.id == foreign_id).one().balance == Decimal("500.00")


def test_failed_update_and_invalid_target_account_preserve_database_state(client, db):
    headers = _transaction_test_auth(client, "tx-update-validation@example.com")
    account_id = _transaction_test_account(client, headers, "Update account", "100.00")
    foreign_headers = _transaction_test_auth(client, "tx-update-foreign@example.com")
    foreign_id = _transaction_test_account(client, foreign_headers, "Foreign update account", "75.00")
    transaction = _transaction_test_create(client, headers, account_id, amount="60.00")
    cases = [
        (account_id, "101.00", 409),
        (99999999, "5.00", 404),
        (foreign_id, "5.00", 404),
    ]
    for target_id, amount, status in cases:
        response = client.put(f"/api/transactions/{transaction['id']}", headers=headers, json={
            "account_id": target_id, "transaction_type": "expense", "amount": amount,
            "category": "Food", "description": "Groceries", "transaction_date": "2026-01-10",
        })
        assert response.status_code == status
        db.expire_all()
        persisted = db.query(Transaction).filter(Transaction.id == transaction["id"]).one()
        assert persisted.account_id == account_id
        assert persisted.amount == Decimal("60.00")
        assert db.query(Account).filter(Account.id == account_id).one().balance == Decimal("40.00")
        assert db.query(Account).filter(Account.id == foreign_id).one().balance == Decimal("75.00")


@pytest.mark.parametrize("updates", [
    {"amount": "0"}, {"amount": "1.001"}, {"transaction_type": "transfer"},
    {"transaction_date": "not-a-date"}, {"category": "A"}, {"description": "D" * 256},
])
def test_invalid_update_payload_preserves_row_and_balance(client, db, updates):
    headers = _transaction_test_auth(client)
    account_id = _transaction_test_account(client, headers, "Validation account", "100.00")
    transaction = _transaction_test_create(client, headers, account_id, amount="10.25")
    original_balance = db.query(Account).filter(Account.id == account_id).one().balance
    payload = {
        "account_id": account_id, "transaction_type": "income", "amount": "5.00",
        "category": "Changed", "description": "Changed", "transaction_date": "2026-01-11",
    }
    payload.update(updates)

    response = client.put(
        f"/api/transactions/{transaction['id']}", headers=headers, json=payload
    )

    assert response.status_code == 422
    db.expire_all()
    persisted = db.query(Transaction).filter(Transaction.id == transaction["id"]).one()
    assert persisted.transaction_type == "expense"
    assert persisted.amount == Decimal("10.25")
    assert persisted.category == "Food"
    assert persisted.transaction_date.isoformat() == "2026-01-10"
    assert db.query(Account).filter(Account.id == account_id).one().balance == original_balance


def test_foreign_and_nonexistent_transaction_deletes_do_not_mutate_state(client, db):
    owner_headers = _transaction_test_auth(client, "tx-delete-owner@example.com")
    other_headers = _transaction_test_auth(client, "tx-delete-other@example.com")
    account_id = _transaction_test_account(client, owner_headers, "Delete owner", "100.00")
    transaction = _transaction_test_create(client, owner_headers, account_id, amount="12.34")

    foreign = client.delete(
        f"/api/transactions/{transaction['id']}", headers=other_headers
    )
    missing = client.delete("/api/transactions/99999999", headers=owner_headers)
    assert foreign.status_code == 404
    assert missing.status_code == 404
    db.expire_all()
    assert db.query(Transaction).filter(Transaction.id == transaction["id"]).count() == 1
    assert db.query(Account).filter(Account.id == account_id).one().balance == Decimal("87.66")


def test_successful_fractional_update_type_move_and_delete_restore_exact_balances(client, db):
    headers = _transaction_test_auth(client, "tx-update-success@example.com")
    first = _transaction_test_account(client, headers, "First account", "100.00")
    second = _transaction_test_account(client, headers, "Second account", "30.00")
    transaction = _transaction_test_create(client, headers, first, amount="10.25")
    changed = client.put(f"/api/transactions/{transaction['id']}", headers=headers, json={
        "account_id": first, "transaction_type": "income", "amount": "5.20",
        "category": "Refund", "description": "Updated", "transaction_date": "2026-01-11",
    })
    assert changed.status_code == 200
    assert db.query(Account).filter(Account.id == first).one().balance == Decimal("105.20")
    moved = client.put(f"/api/transactions/{transaction['id']}", headers=headers, json={
        "account_id": second, "transaction_type": "expense", "amount": "2.25",
        "category": "Travel", "description": "Moved", "transaction_date": "2026-01-12",
    })
    assert moved.status_code == 200
    assert moved.json()["account_id"] == second
    db.expire_all()
    persisted = db.query(Transaction).filter(Transaction.id == transaction["id"]).one()
    assert persisted.account_id == second and persisted.amount == Decimal("2.25")
    assert db.query(Account).filter(Account.id == first).one().balance == Decimal("100.00")
    assert db.query(Account).filter(Account.id == second).one().balance == Decimal("27.75")
    deleted = client.delete(f"/api/transactions/{transaction['id']}", headers=headers)
    assert deleted.status_code == 204
    db.expire_all()
    assert db.query(Transaction).filter(Transaction.id == transaction["id"]).count() == 0
    assert db.query(Account).filter(Account.id == second).one().balance == Decimal("30.00")
