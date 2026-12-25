from datetime import date
from decimal import Decimal

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from sqlalchemy import or_

from app.db.session import get_db
from app.models.account import Account
from app.models.transaction import Transaction
from app.models.recurring_payment_record import RecurringPaymentRecord
from app.models.user import User
from app.schemas.transaction import (
    TransactionCreate,
    TransactionUpdate,
    TransactionResponse
)
from app.api.deps import get_current_user

router = APIRouter(
    prefix="/api/transactions",
    tags=["Transactions"]
)


def apply_balance_change(
    account: Account,
    transaction_type: str,
    amount: Decimal,
    reverse: bool = False
):
    """
    Apply a transaction's effect to an account balance.
    reverse=True undoes the original transaction's effect.
    """
    if transaction_type == "income":
        account.balance += -amount if reverse else amount
    else:
        account.balance += amount if reverse else -amount


@router.post("/", response_model=TransactionResponse, status_code=201)
def create_transaction(
    data: TransactionCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    account = db.query(Account).filter(
        Account.id == data.account_id,
        Account.user_id == current_user.id,
        Account.is_archived.is_(False)
    ).with_for_update().first()

    if not account:
        raise HTTPException(status_code=404, detail="Account not found")

    if (
        data.transaction_type == "expense"
        and data.amount > account.balance
    ):
        raise HTTPException(
            status_code=409,
            detail="Insufficient account balance"
        )

    transaction = Transaction(
        **data.model_dump(),
        user_id=current_user.id
    )

    apply_balance_change(
        account,
        data.transaction_type,
        data.amount
    )

    db.add(transaction)
    db.commit()
    db.refresh(transaction)

    return transaction


@router.get("/", response_model=list[TransactionResponse])
def list_transactions(
    transaction_type: str | None = Query(default=None, pattern="^(income|expense)$"),
    transaction_type_values: list[str] | None = Query(default=None),
    transaction_type_mode: str = Query(default="is", pattern="^(is|is_not)$"),
    category: str | None = None,
    category_values: list[str] | None = Query(default=None),
    category_mode: str = Query(default="is", pattern="^(is|is_not)$"),
    start_date: date | None = None,
    end_date: date | None = None,
    account_id: int | None = None,
    account_ids: list[int] | None = Query(default=None),
    account_mode: str = Query(default="is", pattern="^(is|is_not)$"),
    search: str | None = Query(default=None, min_length=1, max_length=100),
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=50, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    if start_date and end_date and start_date > end_date:
        raise HTTPException(
            status_code=422,
            detail="Start date cannot be after end date"
        )
    
    query = db.query(Transaction).filter(
        Transaction.user_id == current_user.id
    )

    if transaction_type:
        query = query.filter(Transaction.transaction_type == transaction_type)

    if transaction_type_values:
        condition = Transaction.transaction_type.in_(transaction_type_values)
        query = query.filter(~condition if transaction_type_mode == "is_not" else condition)

    if category:
        query = query.filter(Transaction.category == category)

    if category_values:
        condition = Transaction.category.in_(category_values)
        query = query.filter(~condition if category_mode == "is_not" else condition)

    if start_date:
        query = query.filter(
            Transaction.transaction_date >= start_date
        )

    if end_date:
        query = query.filter(
            Transaction.transaction_date <= end_date
        )

    if account_id:
        query = query.filter(Transaction.account_id == account_id)

    if account_ids:
        condition = Transaction.account_id.in_(account_ids)
        query = query.filter(~condition if account_mode == "is_not" else condition)

    if search:
        search_term = f"%{search.strip()}%"

        query = query.filter(
            or_(
                Transaction.category.ilike(search_term),
                Transaction.description.ilike(search_term),
                Account.name.ilike(search_term),
            )
        ).join(
            Account,
            Transaction.account_id == Account.id
        )

    return query.order_by(
        Transaction.transaction_date.desc(),
        Transaction.id.desc()
    ).offset(skip).limit(limit).all()

@router.get("/categories", response_model=list[str])
def list_transaction_categories(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    categories = (
        db.query(Transaction.category)
        .filter(Transaction.user_id == current_user.id)
        .distinct()
        .order_by(Transaction.category)
        .all()
    )

    return [category[0] for category in categories]

@router.get("/{transaction_id}", response_model=TransactionResponse)
def get_transaction(
    transaction_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    transaction = db.query(Transaction).filter(
        Transaction.id == transaction_id,
        Transaction.user_id == current_user.id
    ).first()

    if not transaction:
        raise HTTPException(status_code=404, detail="Transaction not found")

    return transaction


@router.put("/{transaction_id}", response_model=TransactionResponse)
def update_transaction(
    transaction_id: int,
    data: TransactionUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    transaction = db.query(Transaction).filter(
        Transaction.id == transaction_id,
        Transaction.user_id == current_user.id
    ).with_for_update().first()

    if not transaction:
        raise HTTPException(status_code=404, detail="Transaction not found")

    linked_payment_record = db.query(RecurringPaymentRecord.id).filter(
        RecurringPaymentRecord.transaction_id == transaction.id,
        RecurringPaymentRecord.status == "recorded"
    ).first()
    if linked_payment_record:
        raise HTTPException(
            status_code=409,
            detail="This transaction belongs to a recorded recurring payment. Reverse the payment from Recurring Payments first."
        )

    # Lock both accounts in a stable order so opposite account moves do not
    # acquire the same rows in reverse order.
    affected_accounts = db.query(Account).filter(
        Account.id.in_({transaction.account_id, data.account_id}),
        Account.user_id == current_user.id,
    ).order_by(Account.id).with_for_update().all()
    accounts_by_id = {account.id: account for account in affected_accounts}
    old_account = accounts_by_id.get(transaction.account_id)
    new_account = accounts_by_id.get(data.account_id)

    if old_account is None:
        raise HTTPException(status_code=404, detail="Account not found")

    if new_account is None or new_account.is_archived:
        raise HTTPException(
            status_code=404,
            detail="Active account not found"
        )

    # Calculate balances after reversing the original transaction and
    # applying the replacement. Validate final balances rather than rejecting
    # a temporarily negative intermediate balance when both effects apply to
    # the same account.
    old_balance_after_reversal = old_account.balance
    if transaction.transaction_type == "income":
        old_balance_after_reversal -= transaction.amount
    else:
        old_balance_after_reversal += transaction.amount

    moving_between_accounts = new_account.id != old_account.id

    # When moving a transaction, the original account must absorb the
    # reversal independently; the destination account cannot offset it.
    if moving_between_accounts and old_balance_after_reversal < 0:
        raise HTTPException(
            status_code=409,
            detail="Reversing this transaction would make the original account balance negative"
        )

    target_balance = (
        old_balance_after_reversal
        if not moving_between_accounts
        else new_account.balance
    )

    final_target_balance = (
        target_balance + data.amount
        if data.transaction_type == "income"
        else target_balance - data.amount
    )

    if final_target_balance < 0:
        raise HTTPException(
            status_code=409,
            detail="Insufficient account balance"
        )

    # Reverse the old effect, then apply the updated transaction to its
    # selected active account. This also handles account changes safely.
    apply_balance_change(
        old_account,
        transaction.transaction_type,
        transaction.amount,
        reverse=True
    )
    apply_balance_change(
        new_account,
        data.transaction_type,
        data.amount
    )

    for field, value in data.model_dump().items():
        setattr(transaction, field, value)

    db.commit()
    db.refresh(transaction)
    return transaction


@router.delete("/{transaction_id}", status_code=204)
def delete_transaction(
    transaction_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    transaction = db.query(Transaction).filter(
        Transaction.id == transaction_id,
        Transaction.user_id == current_user.id
    ).with_for_update().first()

    if not transaction:
        raise HTTPException(status_code=404, detail="Transaction not found")

    linked_payment_record = db.query(RecurringPaymentRecord.id).filter(
        RecurringPaymentRecord.transaction_id == transaction.id,
        RecurringPaymentRecord.status == "recorded"
    ).first()
    if linked_payment_record:
        raise HTTPException(
            status_code=409,
            detail="This transaction belongs to a recorded recurring payment. Reverse the payment from Recurring Payments first."
        )

    account = db.query(Account).filter(
        Account.id == transaction.account_id,
        Account.user_id == current_user.id
    ).with_for_update().first()

    if not account:
        raise HTTPException(status_code=404, detail="Account not found")

    if (
        transaction.transaction_type == "income"
        and transaction.amount > account.balance
    ):
        raise HTTPException(
            status_code=409,
            detail="This income has already been used by later spending and cannot be deleted",
        )

    # Undo the transaction before deleting it.
    apply_balance_change(
        account,
        transaction.transaction_type,
        transaction.amount,
        reverse=True
    )

    db.delete(transaction)
    db.commit()