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

    # 1. Active account balances, kept separate by currency.
    accounts = db.query(Account).filter(
        Account.user_id == current_user.id,
        Account.is_archived.is_(False)
    ).all()

    balances_by_currency = defaultdict(lambda: Decimal("0.00"))
    for account in accounts:
        balances_by_currency[account.currency] += account.balance

    # 2. Monthly income and expenses, grouped by the currency of each
    # transaction's account. Never aggregate unlike currencies.
    monthly_rows = db.query(
        Account.currency,
        Transaction.transaction_type,
        func.coalesce(func.sum(Transaction.amount), 0)
    ).join(
        Account,
        Transaction.account_id == Account.id
    ).filter(
        Transaction.user_id == current_user.id,
        Transaction.transaction_date >= month_start,
        Transaction.transaction_date < next_month
    ).group_by(
        Account.currency,
        Transaction.transaction_type
    ).all()

    monthly_by_currency = defaultdict(
        lambda: {"income": Decimal("0.00"), "expenses": Decimal("0.00")}
    )
    for currency, transaction_type, amount in monthly_rows:
        monthly_by_currency[currency][
            "income" if transaction_type == "income" else "expenses"
        ] = Decimal(str(amount))

    # 3. Spending by category and currency.
    category_results = db.query(
        Transaction.category,
        Account.currency,
        func.sum(Transaction.amount).label("spent")
    ).join(
        Account,
        Transaction.account_id == Account.id
    ).filter(
        Transaction.user_id == current_user.id,
        Transaction.transaction_type == "expense",
        Transaction.transaction_date >= month_start,
        Transaction.transaction_date < next_month
    ).group_by(
        Transaction.category,
        Account.currency
    ).order_by(
        func.sum(Transaction.amount).desc()
    ).all()

    spending_by_category = [
        {
            "category": category,
            "currency": currency,
            "label": f"{category} · {currency}",
            "spent": Decimal(str(spent))
        }
        for category, currency, spent in category_results
    ]

    # 4. Upcoming recurring payments within 30 days, grouped by currency.
    upcoming_payment_rows = db.query(
        RecurringPayment,
        Account.currency,
    ).join(
        Account,
        RecurringPayment.account_id == Account.id,
    ).filter(
        RecurringPayment.user_id == current_user.id,
        RecurringPayment.status == "active",
        Account.is_archived.is_(False),
        RecurringPayment.next_payment_date >= today,
        RecurringPayment.next_payment_date <= forecast_end
    ).order_by(
        RecurringPayment.next_payment_date
    ).all()

    upcoming_by_currency = defaultdict(lambda: Decimal("0.00"))
    for payment, currency in upcoming_payment_rows:
        upcoming_by_currency[currency] += payment.amount

    currencies = sorted(
        set(balances_by_currency)
        | set(monthly_by_currency)
        | set(upcoming_by_currency)
    )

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

    monthly_totals_by_currency = [
        {
            "currency": currency,
            "income": monthly_by_currency[currency]["income"],
            "expenses": monthly_by_currency[currency]["expenses"],
            "net": (
                monthly_by_currency[currency]["income"]
                - monthly_by_currency[currency]["expenses"]
            ),
        }
        for currency in currencies
    ]

    # Keep legacy scalar fields for single-currency clients. Mixed-currency
    # users receive null rather than a misleading cross-currency sum.
    single_currency = len(currencies) <= 1
    currency = currencies[0] if currencies else None

    total_balance = (
        balances_by_currency[currency] if currency is not None else Decimal("0.00")
    ) if single_currency else None
    upcoming_total = (
        upcoming_by_currency[currency] if currency is not None else Decimal("0.00")
    ) if single_currency else None
    monthly_income = (
        monthly_by_currency[currency]["income"]
        if currency is not None else Decimal("0.00")
    ) if single_currency else None
    monthly_expenses = (
        monthly_by_currency[currency]["expenses"]
        if currency is not None else Decimal("0.00")
    ) if single_currency else None
    monthly_net = (
        monthly_income - monthly_expenses
        if single_currency else None
    )
    balance_after_scheduled_payments = (
        total_balance - upcoming_total if single_currency else None
    )

    # Budgets currently have no currency column. They can only be compared
    # safely when the user's dashboard has a single currency.
    budget_progress = []
    budget_progress_unavailable_reason = None

    if single_currency and currency is not None:
        budgets = db.query(Budget).filter(
            Budget.user_id == current_user.id,
            Budget.month == today.month,
            Budget.year == today.year
        ).all()

        for budget in budgets:
            spent = db.query(
                func.coalesce(func.sum(Transaction.amount), 0)
            ).join(
                Account,
                Transaction.account_id == Account.id
            ).filter(
                Transaction.user_id == current_user.id,
                Account.currency == currency,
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
                "currency": currency,
                "budget": budget.amount,
                "spent": spent,
                "remaining": remaining,
                "percentage_used": round(
                    float(spent / budget.amount * 100), 2
                ),
                "is_over_budget": spent > budget.amount
            })
    elif not single_currency:
        budget_progress_unavailable_reason = (
            "Budget progress is unavailable because budgets do not yet have "
            "a currency setting and this account contains multiple currencies."
        )

    # 5. Recent transactions retain their account currency for display.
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
        "currency": currency if single_currency else None,
        "total_balance": total_balance,
        "balance_by_currency": balance_by_currency,
        "monthly_totals_by_currency": monthly_totals_by_currency,
        "monthly_income": monthly_income,
        "monthly_expenses": monthly_expenses,
        "monthly_net": monthly_net,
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
        "budget_progress_unavailable_reason": budget_progress_unavailable_reason,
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
