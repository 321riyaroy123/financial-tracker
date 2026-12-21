from datetime import date
from decimal import Decimal

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.models.account import Account
from app.models.transaction import Transaction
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
        Account.user_id == current_user.id
    ).with_for_update().first()

    if not account:
        raise HTTPException(status_code=404, detail="Account not found")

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
    transaction_type: str | None = Query(
        default=None, pattern="^(income|expense)$"
    ),
    category: str | None = None,
    start_date: date | None = None,
    end_date: date | None = None,
    account_id: int | None = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    query = db.query(Transaction).filter(
        Transaction.user_id == current_user.id
    )

    if transaction_type:
        query = query.filter(
            Transaction.transaction_type == transaction_type
        )

    if category:
        query = query.filter(Transaction.category == category)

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

    return query.order_by(
        Transaction.transaction_date.desc(),
        Transaction.id.desc()
    ).all()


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
    ).first()

    if not transaction:
        raise HTTPException(status_code=404, detail="Transaction not found")

    account = db.query(Account).filter(
        Account.id == transaction.account_id,
        Account.user_id == current_user.id
    ).with_for_update().first()

    if not account:
        raise HTTPException(status_code=404, detail="Account not found")

    # Undo the old transaction's balance effect.
    apply_balance_change(
        account,
        transaction.transaction_type,
        transaction.amount,
        reverse=True
    )

    # Apply the updated transaction's balance effect.
    apply_balance_change(
        account,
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
    ).first()

    if not transaction:
        raise HTTPException(status_code=404, detail="Transaction not found")

    account = db.query(Account).filter(
        Account.id == transaction.account_id,
        Account.user_id == current_user.id
    ).with_for_update().first()

    if not account:
        raise HTTPException(status_code=404, detail="Account not found")

    # Undo the transaction before deleting it.
    apply_balance_change(
        account,
        transaction.transaction_type,
        transaction.amount,
        reverse=True
    )

    db.delete(transaction)
    db.commit()