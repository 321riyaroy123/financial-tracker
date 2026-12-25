
import calendar
from datetime import date, timedelta
from decimal import Decimal

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError

from app.db.session import get_db
from app.models.account import Account
from app.models.recurring_payment import RecurringPayment
from app.models.recurring_payment_record import RecurringPaymentRecord
from app.models.transaction import Transaction
from app.models.user import User
from app.schemas.recurring_payment import (
    RecurringPaymentCreate,
    RecurringPaymentUpdate,
    RecurringPaymentResponse,
    PaymentRecord,
    PaymentResult
)
from app.api.deps import get_current_user

router = APIRouter(
    prefix="/api/recurring-payments",
    tags=["Recurring Payments"]
)


def advance_payment_date(
    current_date: date,
    frequency: str
) -> date:
    if frequency == "weekly":
        return current_date + timedelta(days=7)

    if frequency == "monthly":
        month_index = current_date.month
        year = current_date.year

        if month_index == 12:
            month_index = 1
            year += 1
        else:
            month_index += 1

        day = min(
            current_date.day,
            calendar.monthrange(year, month_index)[1]
        )

        return date(year, month_index, day)

    if frequency == "yearly":
        try:
            return current_date.replace(year=current_date.year + 1)
        except ValueError:
            # Handles February 29 in a non-leap year.
            return current_date.replace(
                year=current_date.year + 1,
                day=28
            )

    raise ValueError("Unsupported frequency")


def get_owned_payment(
    db: Session,
    payment_id: int,
    user_id: int
):
    payment = db.query(RecurringPayment).filter(
        RecurringPayment.id == payment_id,
        RecurringPayment.user_id == user_id
    ).first()

    if not payment:
        raise HTTPException(
            status_code=404,
            detail="Recurring payment not found"
        )

    return payment


def verify_account(
    db: Session,
    account_id: int,
    user_id: int
):
    account = db.query(Account).filter(
        Account.id == account_id,
        Account.user_id == user_id,
        Account.is_archived.is_(False)
    ).first()

    if not account:
        raise HTTPException(
            status_code=404,
            detail="Account not found"
        )

    return account


@router.post(
    "/",
    response_model=RecurringPaymentResponse,
    status_code=201
)
def create_recurring_payment(
    data: RecurringPaymentCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    verify_account(db, data.account_id, current_user.id)

    payment_data = data.model_dump()
    payment_data["name"] = data.name.strip()
    payment_data["category"] = data.category.strip()

    payment = RecurringPayment(
        **payment_data,
        user_id=current_user.id
    )

    db.add(payment)
    db.commit()
    db.refresh(payment)

    return payment


@router.get("/", response_model=list[RecurringPaymentResponse])
def list_recurring_payments(
    status: str | None = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    query = db.query(RecurringPayment).filter(
        RecurringPayment.user_id == current_user.id
    )

    if status:
        if status not in ("active", "paused", "cancelled"):
            raise HTTPException(
                status_code=422,
                detail="Invalid status"
            )

        query = query.filter(RecurringPayment.status == status)

    return query.order_by(
        RecurringPayment.next_payment_date
    ).all()


@router.get(
    "/{payment_id}",
    response_model=RecurringPaymentResponse
)
def get_recurring_payment(
    payment_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    return get_owned_payment(db, payment_id, current_user.id)


@router.put(
    "/{payment_id}",
    response_model=RecurringPaymentResponse
)
def update_recurring_payment(
    payment_id: int,
    data: RecurringPaymentUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    payment = get_owned_payment(db, payment_id, current_user.id)

    verify_account(db, data.account_id, current_user.id)

    for field, value in data.model_dump().items():
        setattr(payment, field, value)

    db.commit()
    db.refresh(payment)

    return payment


@router.delete("/{payment_id}", status_code=204)
def delete_recurring_payment(
    payment_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    payment = get_owned_payment(db, payment_id, current_user.id)

    # Soft-delete: retain the parent row for payment-history foreign keys.
    payment.status = "cancelled"
    db.commit()

@router.post(
    "/{payment_id}/pay",
    response_model=PaymentResult
)
def record_payment(
    payment_id: int,
    data: PaymentRecord,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    payment = db.query(RecurringPayment).filter(
        RecurringPayment.id == payment_id,
        RecurringPayment.user_id == current_user.id
    ).with_for_update().first()

    if not payment:
        raise HTTPException(
            status_code=404,
            detail="Recurring payment not found"
        )

    # 1. Check whether the requested billing cycle is current.
    if data.expected_payment_date != payment.next_payment_date:
        raise HTTPException(
            status_code=409,
            detail="This billing cycle has already been processed or changed"
        )

    # 2. Check whether the payment is active.
    if payment.status != "active":
        raise HTTPException(
            status_code=400,
            detail="Only active recurring payments can be paid"
        )

    # 3. Check whether the payment is due.
    if payment.next_payment_date > data.paid_date:
        raise HTTPException(
            status_code=400,
            detail="This payment is not due yet"
        )

    account = db.query(Account).filter(
        Account.id == payment.account_id,
        Account.user_id == current_user.id,
        Account.is_archived.is_(False)
    ).with_for_update().first()

    if not account:
        raise HTTPException(
            status_code=404,
            detail="Account not found"
        )

    # Prevent recurring payments from overdrawing the linked account.
    # The account row is locked above, so concurrent expense/payment
    # requests using the same locking convention must wait and re-check
    # the committed balance before proceeding.
    if payment.amount > account.balance:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail="Insufficient account balance"
        )

    # Create the expense transaction.
    transaction = Transaction(
        user_id=current_user.id,
        account_id=account.id,
        transaction_type="expense",
        amount=payment.amount,
        category=payment.category,
        description=payment.description or payment.name,
        transaction_date=data.paid_date
    )

    db.add(transaction)

    # Obtain the transaction ID before creating payment history.
    db.flush()

    # Record the completed billing cycle.
    payment_record = RecurringPaymentRecord(
        recurring_payment_id=payment.id,
        billing_date=data.expected_payment_date,
        paid_date=data.paid_date,
        amount=payment.amount,
        transaction_id=transaction.id
    )

    db.add(payment_record)

    # Update account and recurring payment.
    account.balance -= payment.amount

    payment.next_payment_date = advance_payment_date(
        data.expected_payment_date,
        payment.frequency
    )

    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail="This billing cycle has already been recorded"
        )

    db.refresh(payment)
    db.refresh(transaction)

    return {
        "recurring_payment": payment,
        "transaction_id": transaction.id
    }