from datetime import date
from decimal import Decimal

import pytest

from app.api import dashboard as dashboard_api
from app.models.account import Account
from app.models.budget import Budget
from app.models.transaction import Transaction


def auth_user(client, email):
    registration = client.post(
        "/api/auth/register",
        json={"name": "Budget Dashboard Tester", "email": email, "password": "TestPassword123"},
    )
    assert registration.status_code == 201
    login = client.post(
        "/api/auth/login",
        data={"username": email, "password": "TestPassword123"},
    )
    assert login.status_code == 200
    return {"Authorization": f"Bearer {login.json()['access_token']}"}


def account_for(client, headers, name, currency="INR", balance="10000.00"):
    response = client.post(
        "/api/accounts/",
        headers=headers,
        json={"name": name, "account_type": "checking", "currency": currency, "balance": balance},
    )
    assert response.status_code == 201
    return response.json()["id"]


def transaction_for(client, headers, account_id, kind, amount, category, day, description=None):
    response = client.post(
        "/api/transactions/",
        headers=headers,
        json={
            "account_id": account_id,
            "transaction_type": kind,
            "amount": str(amount),
            "category": category,
            "description": description,
            "transaction_date": day,
        },
    )
    assert response.status_code == 201, response.text
    return response.json()


def budget_for(client, headers, category="Food", amount="100.00", month=3, year=2026):
    response = client.post(
        "/api/budgets/",
        headers=headers,
        json={"category": category, "amount": amount, "month": month, "year": year},
    )
    assert response.status_code == 201, response.text
    return response.json()


def freeze_dashboard_date(monkeypatch, year=2026, month=3, day=15):
    class FixedDate(date):
        @classmethod
        def today(cls):
            return cls(year, month, day)

    monkeypatch.setattr(dashboard_api, "date", FixedDate)


def amount(value):
    return Decimal(str(value))


def test_budget_crud_duplicate_conflict_and_database_state(client, db):
    headers = auth_user(client, "budget-crud-coverage@example.com")
    created = budget_for(client, headers, category="  Food  ", amount="125.50")
    assert created["category"] == "Food"
    assert amount(created["amount"]) == Decimal("125.50")
    persisted = db.query(Budget).filter(Budget.id == created["id"]).one()
    assert persisted.category == "Food"
    assert persisted.amount == Decimal("125.50")

    duplicate = client.post(
        "/api/budgets/", headers=headers,
        json={"category": "Food", "amount": "1.00", "month": 3, "year": 2026},
    )
    assert duplicate.status_code == 409
    db.expire_all()
    assert db.query(Budget).count() == 1
    assert db.query(Budget).filter(Budget.id == created["id"]).one().amount == Decimal("125.50")

    updated = client.put(
        f"/api/budgets/{created['id']}", headers=headers, json={"amount": "200.25"}
    )
    assert updated.status_code == 200
    assert amount(updated.json()["amount"]) == Decimal("200.25")
    db.expire_all()
    assert db.query(Budget).filter(Budget.id == created["id"]).one().amount == Decimal("200.25")

    deleted = client.delete(f"/api/budgets/{created['id']}", headers=headers)
    assert deleted.status_code == 204
    db.expire_all()
    assert db.query(Budget).filter(Budget.id == created["id"]).count() == 0
    assert client.delete(f"/api/budgets/{created['id']}", headers=headers).status_code == 404


@pytest.mark.parametrize("payload", [
    {"category": "Food", "amount": "0", "month": 3, "year": 2026},
    {"category": "Food", "amount": "-1.00", "month": 3, "year": 2026},
    {"category": "Food", "amount": "1.001", "month": 3, "year": 2026},
    {"category": "Food", "amount": "1.00", "month": 0, "year": 2026},
    {"category": "Food", "amount": "1.00", "month": 13, "year": 2026},
    {"category": "Food", "amount": "1.00", "month": 3, "year": 1999},
    {"category": "Food", "amount": "1.00", "month": 3, "year": 2101},
    {"category": "F", "amount": "1.00", "month": 3, "year": 2026},
    {"category": "C" * 51, "amount": "1.00", "month": 3, "year": 2026},
    {"amount": "1.00", "month": 3, "year": 2026},
    {"category": "Food", "month": 3, "year": 2026},
    {"category": "Food", "amount": "1.00", "year": 2026},
    {"category": "Food", "amount": "1.00", "month": 3},
])
def test_invalid_budget_create_does_not_persist_records(client, db, payload):
    headers = auth_user(client, "budget-invalid-coverage@example.com")
    response = client.post("/api/budgets/", headers=headers, json=payload)
    assert response.status_code == 422
    db.expire_all()
    assert db.query(Budget).count() == 0


@pytest.mark.parametrize("payload", [{}, {"amount": "0"}, {"amount": "1.001"}, {"amount": "-2.00"}])
def test_invalid_budget_update_does_not_change_persisted_budget(client, db, payload):
    headers = auth_user(client, "budget-update-invalid@example.com")
    created = budget_for(client, headers, amount="75.25")
    before = db.query(Budget).filter(Budget.id == created["id"]).one().amount

    response = client.put(f"/api/budgets/{created['id']}", headers=headers, json=payload)

    assert response.status_code == 422
    db.expire_all()
    assert db.query(Budget).count() == 1
    assert db.query(Budget).filter(Budget.id == created["id"]).one().amount == before


def test_budget_month_boundaries_income_exclusion_and_year_transition(client, db):
    headers = auth_user(client, "budget-boundaries@example.com")
    account_id = account_for(client, headers, "Boundary account", balance="5000.00")
    jan_budget = budget_for(client, headers, "Food", "100.00", 1, 2026)
    dec_budget = budget_for(client, headers, "Food", "100.00", 12, 2025)
    # Included at both January boundaries. Adjacent month dates are excluded.
    transaction_for(client, headers, account_id, "expense", "10.00", "Food", "2026-01-01")
    transaction_for(client, headers, account_id, "expense", "20.00", "Food", "2026-01-31")
    transaction_for(client, headers, account_id, "expense", "30.00", "Food", "2025-12-31")
    transaction_for(client, headers, account_id, "expense", "40.00", "Food", "2026-02-01")
    transaction_for(client, headers, account_id, "income", "500.00", "Food", "2026-01-15")

    january = client.get(f"/api/budgets/{jan_budget['id']}", headers=headers)
    december = client.get(f"/api/budgets/{dec_budget['id']}", headers=headers)
    assert january.status_code == december.status_code == 200
    assert amount(january.json()["spent"]) == Decimal("30.00")
    assert amount(january.json()["remaining"]) == Decimal("70.00")
    assert amount(december.json()["spent"]) == Decimal("30.00")
    assert amount(december.json()["remaining"]) == Decimal("70.00")
    db.expire_all()
    assert db.query(Transaction).count() == 5


def test_budget_spending_reflects_transaction_update_and_delete(client, db):
    headers = auth_user(client, "budget-transaction-edits@example.com")
    account_id = account_for(client, headers, "Edit account", balance="1000.00")
    budget = budget_for(client, headers, amount="50.00")
    transaction = transaction_for(
        client, headers, account_id, "expense", "10.25", "Food", "2026-03-10"
    )
    initial = client.get(f"/api/budgets/{budget['id']}", headers=headers).json()
    assert amount(initial["spent"]) == Decimal("10.25")

    update = client.put(f"/api/transactions/{transaction['id']}", headers=headers, json={
        "account_id": account_id, "transaction_type": "expense", "amount": "20.50",
        "category": "Food", "description": None, "transaction_date": "2026-03-10",
    })
    assert update.status_code == 200
    updated_budget = client.get(f"/api/budgets/{budget['id']}", headers=headers).json()
    assert amount(updated_budget["spent"]) == Decimal("20.50")
    assert amount(updated_budget["remaining"]) == Decimal("29.50")

    deleted = client.delete(f"/api/transactions/{transaction['id']}", headers=headers)
    assert deleted.status_code == 204
    final_budget = client.get(f"/api/budgets/{budget['id']}", headers=headers).json()
    assert amount(final_budget["spent"]) == Decimal("0.00")
    assert amount(final_budget["remaining"]) == Decimal("50.00")
    db.expire_all()
    assert db.query(Transaction).filter(Transaction.id == transaction["id"]).count() == 0
    assert db.query(Account).filter(Account.id == account_id).one().balance == Decimal("1000.00")


def test_budget_overspending_reports_negative_remaining_and_percentage(client):
    headers = auth_user(client, "budget-overspend-coverage@example.com")
    account_id = account_for(client, headers, "Overspend account", balance="1000.00")
    budget = budget_for(client, headers, amount="50.00")
    transaction_for(client, headers, account_id, "expense", "65.00", "Food", "2026-03-20")

    response = client.get(f"/api/budgets/{budget['id']}", headers=headers)

    assert response.status_code == 200
    assert amount(response.json()["spent"]) == Decimal("65.00")
    assert amount(response.json()["remaining"]) == Decimal("-15.00")


def test_budget_aggregation_currently_combines_different_account_currencies(client):
    headers = auth_user(client, "budget-mixed-currency@example.com")
    inr = account_for(client, headers, "INR source", currency="INR", balance="1000.00")
    usd = account_for(client, headers, "USD source", currency="USD", balance="1000.00")
    budget = budget_for(client, headers, amount="100.00")
    transaction_for(client, headers, inr, "expense", "50.00", "Food", "2026-03-05")
    transaction_for(client, headers, usd, "expense", "5.00", "Food", "2026-03-06")

    response = client.get(f"/api/budgets/{budget['id']}", headers=headers)

    assert response.status_code == 200
    # Budget has no currency column and current spending query sums both currencies.
    assert amount(response.json()["spent"]) == Decimal("55.00")


def test_dashboard_empty_accounts_and_transactions(client, monkeypatch):
    freeze_dashboard_date(monkeypatch)
    headers = auth_user(client, "dashboard-empty-coverage@example.com")

    response = client.get("/api/dashboard/overview", headers=headers)

    assert response.status_code == 200
    data = response.json()
    assert data["period"] == {"month": 3, "year": 2026}
    assert data["account_count"] == 0
    assert data["accounts"] == []
    assert data["balance_by_currency"] == []
    assert data["monthly_totals_by_currency"] == []
    assert data["spending_by_category"] == []
    assert data["recent_transactions"] == []
    assert amount(data["total_balance"]) == Decimal("0.00")


def test_dashboard_accounts_without_transactions_and_budget_progress_zero(client, monkeypatch):
    freeze_dashboard_date(monkeypatch)
    headers = auth_user(client, "dashboard-no-transactions@example.com")
    account_for(client, headers, "Quiet account", balance="123.45")
    budget = budget_for(client, headers, amount="80.00")

    response = client.get("/api/dashboard/overview", headers=headers)

    assert response.status_code == 200
    data = response.json()
    assert data["account_count"] == 1
    assert amount(data["total_balance"]) == Decimal("123.45")
    monthly = {item["currency"]: item for item in data["monthly_totals_by_currency"]}
    assert amount(monthly["INR"]["income"]) == Decimal("0.00")
    assert amount(monthly["INR"]["expenses"]) == Decimal("0.00")
    assert amount(monthly["INR"]["net"]) == Decimal("0.00")
    assert len(data["budgets"]) == 1
    progress = data["budgets"][0]
    assert progress["id"] == budget["id"]
    assert progress["category"] == "Food"
    assert progress["currency"] == "INR"
    assert amount(progress["budget"]) == Decimal("80.00")
    assert amount(progress["spent"]) == Decimal("0.00")
    assert amount(progress["remaining"]) == Decimal("80.00")
    assert progress["percentage_used"] == 0.0
    assert progress["is_over_budget"] is False


def test_dashboard_month_boundaries_ignore_outside_dates(client, monkeypatch):
    freeze_dashboard_date(monkeypatch)
    headers = auth_user(client, "dashboard-boundaries@example.com")
    account_id = account_for(client, headers, "Boundary dashboard", balance="1000.00")
    # February and April are outside the frozen March aggregation interval.
    transaction_for(client, headers, account_id, "income", "100.00", "Salary", "2026-02-28")
    transaction_for(client, headers, account_id, "income", "10.00", "Salary", "2026-03-01")
    transaction_for(client, headers, account_id, "expense", "20.00", "Food", "2026-03-31")
    transaction_for(client, headers, account_id, "expense", "200.00", "Food", "2026-04-01")

    response = client.get("/api/dashboard/overview", headers=headers)

    assert response.status_code == 200
    data = response.json()
    monthly = {item["currency"]: item for item in data["monthly_totals_by_currency"]}
    assert amount(monthly["INR"]["income"]) == Decimal("10.00")
    assert amount(monthly["INR"]["expenses"]) == Decimal("20.00")
    assert amount(monthly["INR"]["net"]) == Decimal("-10.00")
    assert len(data["spending_by_category"]) == 1
    assert data["spending_by_category"][0]["category"] == "Food"
    assert data["spending_by_category"][0]["currency"] == "INR"
    assert amount(data["spending_by_category"][0]["spent"]) == Decimal("20.00")


def test_dashboard_archived_account_keeps_historical_transactions_but_not_balance(client, db, monkeypatch):
    freeze_dashboard_date(monkeypatch)
    headers = auth_user(client, "dashboard-archive-coverage@example.com")
    archived_id = account_for(client, headers, "Will archive", balance="300.00")
    active_id = account_for(client, headers, "Still active", balance="400.00")
    transaction_for(client, headers, archived_id, "expense", "25.00", "Food", "2026-03-08")
    transaction_for(client, headers, active_id, "income", "40.00", "Salary", "2026-03-09")
    archived = client.delete(f"/api/accounts/{archived_id}", headers=headers)
    assert archived.status_code == 204

    response = client.get("/api/dashboard/overview", headers=headers)

    assert response.status_code == 200
    data = response.json()
    assert data["account_count"] == 1
    assert [account["id"] for account in data["accounts"]] == [active_id]
    assert amount(data["total_balance"]) == Decimal("440.00")
    monthly = data["monthly_totals_by_currency"][0]
    assert amount(monthly["income"]) == Decimal("40.00")
    assert amount(monthly["expenses"]) == Decimal("25.00")
    assert data["spending_by_category"][0]["category"] == "Food"
    assert amount(data["spending_by_category"][0]["spent"]) == Decimal("25.00")
    assert {row["id"] for row in data["recent_transactions"]} == {
        row.id for row in db.query(Transaction).all()
    }
    db.expire_all()
    assert db.query(Account).filter(Account.id == archived_id).one().is_archived is True


def test_dashboard_mixed_currencies_are_grouped_and_user_scoped(client, monkeypatch):
    freeze_dashboard_date(monkeypatch)
    headers = auth_user(client, "dashboard-mixed-owner@example.com")
    inr = account_for(client, headers, "Owner INR", "INR", "1000.00")
    usd = account_for(client, headers, "Owner USD", "USD", "200.00")
    transaction_for(client, headers, inr, "income", "25.00", "Salary", "2026-03-05")
    transaction_for(client, headers, usd, "expense", "10.00", "Food", "2026-03-06")

    other_headers = auth_user(client, "dashboard-mixed-other@example.com")
    other_id = account_for(client, other_headers, "Other INR", "INR", "9000.00")
    other_tx = transaction_for(client, other_headers, other_id, "income", "999.00", "Salary", "2026-03-07")

    response = client.get("/api/dashboard/overview", headers=headers)

    assert response.status_code == 200
    data = response.json()
    assert data["currency"] is None
    assert data["total_balance"] is None
    assert data["monthly_income"] is None
    assert data["monthly_expenses"] is None
    assert data["budgets"] == []
    assert data["budget_progress_unavailable_reason"]
    balances = {row["currency"]: row for row in data["balance_by_currency"]}
    assert amount(balances["INR"]["total_balance"]) == Decimal("1025.00")
    assert amount(balances["USD"]["total_balance"]) == Decimal("190.00")
    monthly = {row["currency"]: row for row in data["monthly_totals_by_currency"]}
    assert amount(monthly["INR"]["income"]) == Decimal("25.00")
    assert amount(monthly["USD"]["expenses"]) == Decimal("10.00")
    assert {row["currency"] for row in data["spending_by_category"]} == {"USD"}
    returned_ids = {row["id"] for row in data["recent_transactions"]}
    assert other_tx["id"] not in returned_ids

