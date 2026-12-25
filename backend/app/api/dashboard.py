from datetime import date, timedelta
from decimal import Decimal
from collections import defaultdict

from fastapi import APIRouter, Depends
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.api.deps import get_current_user

from app.models.user import User
from app.models.account import Account
from app.models.transaction import Transaction
from app.models.budget import Budget
from app.models.recurring_payment import RecurringPayment

router = APIRouter(
    prefix="/api/dashboard",
    tags=["Dashboard"]
)


@router.get("/overview")
def get_dashboard_overview(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    today = date.today()
    month_start = today.replace(day=1)

    next_month = (
        date(today.year + 1, 1, 1)
        if today.month == 12
        else date(today.year, today.month + 1, 1)
    )

    forecast_end = today + timedelta(days=30)

    # 1. Account balances
    accounts = db.query(Account).filter(
        Account.user_id == current_user.id,
        Account.is_archived.is_(False)
    ).all()

    balances_by_currency = defaultdict(lambda: Decimal("0.00"))
    for account in accounts:
        balances_by_currency[account.currency] += account.balance

    # 2. Monthly income and expenses
    monthly_transactions = db.query(
        Transaction.transaction_type,
        func.coalesce(func.sum(Transaction.amount), 0)
    ).filter(
        Transaction.user_id == current_user.id,
        Transaction.transaction_date >= month_start,
        Transaction.transaction_date < next_month
    ).group_by(
        Transaction.transaction_type
    ).all()

    monthly_income = Decimal("0.00")
    monthly_expenses = Decimal("0.00")

    for transaction_type, amount in monthly_transactions:
        if transaction_type == "income":
            monthly_income = Decimal(str(amount))
        elif transaction_type == "expense":
            monthly_expenses = Decimal(str(amount))

    # 3. Spending by category this month
    category_results = db.query(
        Transaction.category,
        func.sum(Transaction.amount).label("spent")
    ).filter(
        Transaction.user_id == current_user.id,
        Transaction.transaction_type == "expense",
        Transaction.transaction_date >= month_start,
        Transaction.transaction_date < next_month
    ).group_by(
        Transaction.category
    ).order_by(
        func.sum(Transaction.amount).desc()
    ).all()

    spending_by_category = [
        {
            "category": category,
            "spent": Decimal(str(spent))
        }
        for category, spent in category_results
    ]

    # 4. Budget progress for the current month
    budgets = db.query(Budget).filter(
        Budget.user_id == current_user.id,
        Budget.month == today.month,
        Budget.year == today.year
    ).all()

    budget_progress = []

    for budget in budgets:
        spent = db.query(
            func.coalesce(func.sum(Transaction.amount), 0)
        ).filter(
            Transaction.user_id == current_user.id,
            Transaction.category == budget.category,
            Transaction.transaction_type == "expense",
            Transaction.transaction_date >= month_start,
            Transaction.transaction_date < next_month
        ).scalar()

        spent = Decimal(str(spent))
        remaining = budget.amount - spent

        budget_progress.append({
            "id": budget.id,
            "category": budget.category,
            "budget": budget.amount,
            "spent": spent,
            "remaining": remaining,
            "percentage_used": round(
                float(spent / budget.amount * 100), 2
            ),
            "is_over_budget": spent > budget.amount
        })

    # 5. Upcoming recurring payments within 30 days
    upcoming_payment_rows = db.query(
        RecurringPayment,
        Account.currency,
    ).join(
        Account,
        RecurringPayment.account_id == Account.id,
    ).filter(
        RecurringPayment.user_id == current_user.id,
        RecurringPayment.status == "active",
        RecurringPayment.next_payment_date >= today,
        RecurringPayment.next_payment_date <= forecast_end
    ).order_by(
        RecurringPayment.next_payment_date
    ).all()

    upcoming_by_currency = defaultdict(lambda: Decimal("0.00"))
    for payment, currency in upcoming_payment_rows:
        upcoming_by_currency[currency] += payment.amount

    currencies = sorted(set(balances_by_currency) | set(upcoming_by_currency))
    balance_by_currency = [
        {
            "currency": currency,
            "total_balance": balances_by_currency[currency],
            "upcoming_scheduled_payments": upcoming_by_currency[currency],
            "balance_after_scheduled_payments": (
                balances_by_currency[currency] - upcoming_by_currency[currency]
            ),
        }
        for currency in currencies
    ]

    # Preserve legacy scalar fields for single-currency clients. Mixed
    # currencies produce null instead of an invalid cross-currency sum.
    single_currency = len(currencies) <= 1
    currency = currencies[0] if currencies else None
    total_balance = (
        balances_by_currency[currency] if currency is not None else Decimal("0.00")
    ) if single_currency else None
    upcoming_total = (
        upcoming_by_currency[currency] if currency is not None else Decimal("0.00")
    ) if single_currency else None
    balance_after_scheduled_payments = (
        total_balance - upcoming_total if single_currency else None
    )

    # 6. Recent transactions
    recent_transactions = db.query(
        Transaction,
        Account.name.label("account_name"),
        Account.currency.label("account_currency"),
    ).join(
        Account,
        Transaction.account_id == Account.id
    ).filter(
        Transaction.user_id == current_user.id
    ).order_by(
        Transaction.transaction_date.desc(),
        Transaction.id.desc()
    ).limit(10).all()

    recent_activity = [
        {
            "id": transaction.id,
            "account_name": account_name,
            "currency": account_currency,
            "type": transaction.transaction_type,
            "amount": transaction.amount,
            "category": transaction.category,
            "description": transaction.description,
            "date": transaction.transaction_date
        }
        for transaction, account_name, account_currency in recent_transactions
    ]

    return {
        "period": {
            "month": today.month,
            "year": today.year
        },
        "total_balance": total_balance,
        "balance_by_currency": balance_by_currency,
        "monthly_income": monthly_income,
        "monthly_expenses": monthly_expenses,
        "monthly_net": monthly_income - monthly_expenses,
        "account_count": len(accounts),
        "accounts": [
            {
                "id": account.id,
                "name": account.name,
                "type": account.account_type,
                "balance": account.balance,
                "currency": account.currency
            }
            for account in accounts
        ],
        "spending_by_category": spending_by_category,
        "budgets": budget_progress,
        "upcoming_payments": [
            {
                "id": payment.id,
                "currency": payment_currency,
                "name": payment.name,
                "amount": payment.amount,
                "category": payment.category,
                "frequency": payment.frequency,
                "next_payment_date": payment.next_payment_date
            }
            for payment, payment_currency in upcoming_payment_rows
        ],
        "upcoming_total": upcoming_total,
        "balance_after_scheduled_payments": balance_after_scheduled_payments,
        # Deprecated alias retained for single-currency API consumers.
        "projected_balance_30_days": balance_after_scheduled_payments,
        "recent_transactions": recent_activity
    }
