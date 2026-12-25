from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.models.account import Account
from app.models.user import User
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
    include_archived: bool = False,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    query = db.query(Account).filter(Account.user_id == current_user.id)
    if not include_archived:
        query = query.filter(Account.is_archived.is_(False))
    return query.order_by(Account.id).all()


@router.get("/{account_id}", response_model=AccountResponse)
def get_account(
    account_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    account = db.query(Account).filter(
        Account.id == account_id,
        Account.user_id == current_user.id,
        Account.is_archived.is_(False)
    ).first()
    if not account:
        raise HTTPException(status_code=404, detail="Account not found")
    return account


@router.delete("/{account_id}", status_code=204)
def archive_account(
    account_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    # Verify ownership before touching related commitments. The account is
    # checked again under a row lock below to serialize archival with payment
    # creation and recording.
    account_exists = db.query(Account.id).filter(
        Account.id == account_id,
        Account.user_id == current_user.id
    ).first()

    if not account_exists:
        raise HTTPException(status_code=404, detail="Account not found")

    # Cancel existing commitments first, matching payment processing's
    # recurring-payment -> account lock order.
    db.query(RecurringPayment).filter(
        RecurringPayment.account_id == account_id,
        RecurringPayment.user_id == current_user.id,
        RecurringPayment.status.in_(["active", "paused"])
    ).update(
        {RecurringPayment.status: "cancelled"},
        synchronize_session=False
    )

    account = db.query(Account).filter(
        Account.id == account_id,
        Account.user_id == current_user.id
    ).with_for_update().first()

    if not account:
        raise HTTPException(status_code=404, detail="Account not found")

    # A concurrent recurring payment creation may have completed while this
    # request waited for the account lock. Cancel once more after acquiring it.
    db.query(RecurringPayment).filter(
        RecurringPayment.account_id == account.id,
        RecurringPayment.user_id == current_user.id,
        RecurringPayment.status.in_(["active", "paused"])
    ).update(
        {RecurringPayment.status: "cancelled"},
        synchronize_session=False
    )

    account.is_archived = True
    db.commit()
