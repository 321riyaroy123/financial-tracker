from datetime import date
from decimal import Decimal

import pytest
from sqlalchemy.exc import IntegrityError

from app.models.daily_budget import (
    DailyBudget,
    DailyBudgetNotification,
    DailyBudgetSetting,
)
from app.models.user import User


def create_user(db):
    user = User(
        name="Daily Budget Tester",
        email="daily-budget-models@example.com",
        hashed_password="test-hash",
    )
    db.add(user)
    db.flush()
    return user


def assert_rejected_by_constraint(db, record):
    with pytest.raises(IntegrityError):
        with db.begin_nested():
            db.add(record)
            db.flush()


def test_daily_budget_models_create_and_link_to_user(db):
    user = create_user(db)
    budget = DailyBudget(
        user_id=user.id,
        currency="INR",
        budget_date=date(2026, 12, 25),
        amount=Decimal("1250.00"),
    )
    setting = DailyBudgetSetting(
        user_id=user.id,
        currency="INR",
        amount=Decimal("1000.00"),
        effective_from=date(2026, 12, 1),
    )
    notification = DailyBudgetNotification(
        user_id=user.id,
        currency="INR",
        budget_date=date(2026, 12, 25),
        threshold=70,
        utilization=Decimal("72.50"),
        spent_amount=Decimal("725.00"),
        budget_amount=Decimal("1000.00"),
    )
    db.add_all([budget, setting, notification])
    db.flush()

    assert budget.user.id == user.id
    assert setting.user.id == user.id
    assert notification.user.id == user.id
    assert budget in user.daily_budgets
    assert setting in user.daily_budget_settings
    assert notification in user.daily_budget_notifications
    assert budget.amount == Decimal("1250.00")
    assert budget.created_at.tzinfo is not None
    assert budget.updated_at.tzinfo is not None
    assert setting.created_at.tzinfo is not None
    assert notification.created_at.tzinfo is not None


def test_daily_budgets_are_independent_by_currency(db):
    user = create_user(db)
    db.add_all([
        DailyBudget(
            user_id=user.id,
            currency="INR",
            budget_date=date(2026, 12, 25),
            amount=Decimal("1000.00"),
        ),
        DailyBudget(
            user_id=user.id,
            currency="USD",
            budget_date=date(2026, 12, 25),
            amount=Decimal("25.00"),
        ),
    ])
    db.flush()

    assert len(user.daily_budgets) == 2
    assert {budget.currency for budget in user.daily_budgets} == {"INR", "USD"}


def test_daily_budget_models_reject_missing_user_foreign_key(db):
    common = {
        "user_id": 999999,
        "currency": "INR",
    }

    assert_rejected_by_constraint(db, DailyBudget(
        **common,
        budget_date=date(2026, 12, 25),
        amount=Decimal("1000.00"),
    ))
    assert_rejected_by_constraint(db, DailyBudgetSetting(
        **common,
        amount=Decimal("1000.00"),
        effective_from=date(2026, 12, 1),
    ))
    assert_rejected_by_constraint(db, DailyBudgetNotification(
        **common,
        budget_date=date(2026, 12, 25),
        threshold=70,
        utilization=Decimal("70.00"),
        spent_amount=Decimal("700.00"),
        budget_amount=Decimal("1000.00"),
    ))


def test_duplicate_daily_budget_is_rejected(db):
    user = create_user(db)
    db.add(DailyBudget(
        user_id=user.id,
        currency="INR",
        budget_date=date(2026, 12, 25),
        amount=Decimal("1000.00"),
    ))
    db.flush()

    assert_rejected_by_constraint(db, DailyBudget(
        user_id=user.id,
        currency="INR",
        budget_date=date(2026, 12, 25),
        amount=Decimal("1200.00"),
    ))


def test_duplicate_effective_dated_setting_is_rejected(db):
    user = create_user(db)
    db.add(DailyBudgetSetting(
        user_id=user.id,
        currency="INR",
        amount=Decimal("1000.00"),
        effective_from=date(2026, 12, 1),
    ))
    db.flush()

    assert_rejected_by_constraint(db, DailyBudgetSetting(
        user_id=user.id,
        currency="INR",
        amount=Decimal("1200.00"),
        effective_from=date(2026, 12, 1),
    ))


def test_duplicate_notification_threshold_is_rejected(db):
    user = create_user(db)
    db.add(DailyBudgetNotification(
        user_id=user.id,
        currency="INR",
        budget_date=date(2026, 12, 25),
        threshold=70,
        utilization=Decimal("70.00"),
        spent_amount=Decimal("700.00"),
        budget_amount=Decimal("1000.00"),
    ))
    db.flush()

    assert_rejected_by_constraint(db, DailyBudgetNotification(
        user_id=user.id,
        currency="INR",
        budget_date=date(2026, 12, 25),
        threshold=70,
        utilization=Decimal("75.00"),
        spent_amount=Decimal("750.00"),
        budget_amount=Decimal("1000.00"),
    ))


@pytest.mark.parametrize("amount", [Decimal("0.00"), Decimal("-1.00")])
def test_non_positive_budget_amounts_are_rejected(db, amount):
    user = create_user(db)

    assert_rejected_by_constraint(db, DailyBudget(
        user_id=user.id,
        currency="INR",
        budget_date=date(2026, 12, 25),
        amount=amount,
    ))
    assert_rejected_by_constraint(db, DailyBudgetSetting(
        user_id=user.id,
        currency="INR",
        amount=amount,
        effective_from=date(2026, 12, 1),
    ))


@pytest.mark.parametrize("threshold", [0, 50, 101])
def test_invalid_notification_thresholds_are_rejected(db, threshold):
    user = create_user(db)

    assert_rejected_by_constraint(db, DailyBudgetNotification(
        user_id=user.id,
        currency="INR",
        budget_date=date(2026, 12, 25),
        threshold=threshold,
        utilization=Decimal("70.00"),
        spent_amount=Decimal("700.00"),
        budget_amount=Decimal("1000.00"),
    ))


def test_historical_default_settings_are_kept_as_separate_rows(db):
    user = create_user(db)
    db.add_all([
        DailyBudgetSetting(
            user_id=user.id,
            currency="INR",
            amount=Decimal("1000.00"),
            effective_from=date(2026, 12, 1),
        ),
        DailyBudgetSetting(
            user_id=user.id,
            currency="INR",
            amount=Decimal("1250.00"),
            effective_from=date(2027, 1, 1),
        ),
    ])
    db.flush()

    assert [setting.amount for setting in user.daily_budget_settings] == [
        Decimal("1000.00"),
        Decimal("1250.00"),
    ]
