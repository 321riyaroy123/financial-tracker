
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError

from app.db.session import get_db
from app.models.account import Account
from app.models.user import User
from app.models.transaction import Transaction
from app.models.recurring_payment import RecurringPayment
from app.schemas.account import AccountCreate, AccountResponse
from app.api.deps import get_current_user

router = APIRouter(
    prefix="/api/accounts",
    tags=["Accounts"]
)


@router.post("/", response_model=AccountResponse, status_code=201)
def create_account(
    account_data: AccountCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    account = Account(
        **account_data.model_dump(),
        user_id=current_user.id
    )

    db.add(account)
    db.commit()
    db.refresh(account)

    return account


@router.get("/", response_model=list[AccountResponse])
def list_accounts(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    return db.query(Account).filter(
        Account.user_id == current_user.id
    ).all()


@router.get("/{account_id}", response_model=AccountResponse)
def get_account(
    account_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    account = db.query(Account).filter(
        Account.id == account_id,
        Account.user_id == current_user.id
    ).first()

    if not account:
        raise HTTPException(status_code=404, detail="Account not found")

    return account


@router.delete("/{account_id}", status_code=204)
def delete_account(
    account_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    account = db.query(Account).filter(
        Account.id == account_id,
        Account.user_id == current_user.id
    ).first()

    if not account:
        raise HTTPException(status_code=404, detail="Account not found")

    has_transactions = db.query(Transaction.id).filter(
        Transaction.account_id == account_id
    ).first()

    has_recurring_payments = db.query(RecurringPayment.id).filter(
        RecurringPayment.account_id == account_id
    ).first()

    if has_transactions or has_recurring_payments:
        raise HTTPException(
            status_code=409,
            detail="Cannot delete an account with linked transactions or recurring payments."
        )

    try:
        db.delete(account)
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail="Cannot delete this account because it has linked records."
        )