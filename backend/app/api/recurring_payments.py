
import calendar
from datetime import date, timedelta
from decimal import Decimal

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError
from sqlalchemy.sql import func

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
    PaymentResult,
    PaymentHistoryResponse,
)
from app.api.deps import get_current_user

router = APIRouter(
    prefix="/api/recurring-payments",
    tags=["Recurring Payments"]
)


def advance_payment_date(
    current_date: date,
    frequency: str,
    monthly_day: int | None = None,
    monthly_end_of_month: bool | None = None,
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

        last_day = calendar.monthrange(year, month_index)[1]
        follows_month_end = (
            current_date.day == calendar.monthrange(
                current_date.year,
                current_date.month,
            )[1]
            if monthly_end_of_month is None
            else monthly_end_of_month
        )
        day = (
            last_day
            if follows_month_end
            else min(monthly_day or current_date.day, last_day)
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


def monthly_schedule_anchor(
    frequency: str,
    scheduled_date: date,
) -> tuple[int | None, bool]:
    if frequency != "monthly":
        return None, False

    last_day = calendar.monthrange(scheduled_date.year, scheduled_date.month)[1]
    return scheduled_date.day, scheduled_date.day == last_day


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
    ).with_for_update().first()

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
    payment_data["monthly_day"], payment_data["monthly_end_of_month"] = (
        monthly_schedule_anchor(data.frequency, data.next_payment_date)
    )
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
    payment = db.query(RecurringPayment).filter(
        RecurringPayment.id == payment_id,
        RecurringPayment.user_id == current_user.id
    ).with_for_update().first()

    if not payment:
        raise HTTPException(status_code=404, detail="Recurring payment not found")

    verify_account(db, data.account_id, current_user.id)

    payment_data = data.model_dump()
    payment_data["monthly_day"], payment_data["monthly_end_of_month"] = (
        monthly_schedule_anchor(data.frequency, data.next_payment_date)
    )
    for field, value in payment_data.items():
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



@router.get(
    "/{payment_id}/history",
    response_model=list[PaymentHistoryResponse]
)
def list_payment_history(
    payment_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    get_owned_payment(db, payment_id, current_user.id)
    return db.query(RecurringPaymentRecord).filter(
        RecurringPaymentRecord.recurring_payment_id == payment_id
    ).order_by(
        RecurringPaymentRecord.billing_date.desc(),
        RecurringPaymentRecord.id.desc()
    ).all()


@router.post(
    "/{payment_id}/history/{record_id}/reverse",
    response_model=PaymentHistoryResponse
)
def reverse_recorded_payment(
    payment_id: int,
    record_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    # Lock order is recurring payment -> history record -> account. This
    # serializes reversal against recording another cycle for this payment.
    payment = db.query(RecurringPayment).filter(
        RecurringPayment.id == payment_id,
        RecurringPayment.user_id == current_user.id
    ).with_for_update().first()

    if not payment:
        raise HTTPException(status_code=404, detail="Recurring payment not found")

    record = db.query(RecurringPaymentRecord).filter(
        RecurringPaymentRecord.id == record_id,
        RecurringPaymentRecord.recurring_payment_id == payment_id
    ).with_for_update().first()

    if not record:
        raise HTTPException(status_code=404, detail="Payment history record not found")

    if record.status != "recorded" or record.transaction_id is None:
        raise HTTPException(
            status_code=409,
            detail="This payment has already been reversed"
        )

    transaction = db.query(Transaction).filter(
        Transaction.id == record.transaction_id,
        Transaction.user_id == current_user.id
    ).with_for_update().first()

    if not transaction:
        raise HTTPException(
            status_code=409,
            detail="The linked transaction is missing; this payment cannot be reversed automatically"
        )

    # Reconciliation/immutability is not implemented in Clover yet. When it
    # is introduced, enforce its lock here before changing the account ledger.
    account = db.query(Account).filter(
        Account.id == transaction.account_id,
        Account.user_id == current_user.id
    ).with_for_update().first()

    if not account:
        raise HTTPException(status_code=404, detail="Linked account not found")

    # Restore the exact balance effect of the generated expense.
    if transaction.transaction_type != "expense":
        raise HTTPException(
            status_code=409,
            detail="The linked transaction is not an expense and cannot be reversed automatically"
        )

    account.balance += record.amount

    # Preserve the payment-history row, but remove its active ledger
    # transaction. The record keeps amount and dates as the audit snapshot.
    record.transaction_id = None
    record.status = "reversed"
    record.reversed_at = func.now()
    record.reversal_reason = "User reversed recorded payment"
    db.delete(transaction)

    # Rewind the schedule only when this is the latest recorded cycle and
    # the schedule still points exactly to the date produced by this cycle.
    later_recorded_cycle = db.query(RecurringPaymentRecord.id).filter(
        RecurringPaymentRecord.recurring_payment_id == payment.id,
        RecurringPaymentRecord.status == "recorded",
        RecurringPaymentRecord.billing_date > record.billing_date,
    ).first()

    expected_next_date = advance_payment_date(
        record.billing_date,
        payment.frequency,
        payment.monthly_day,
        payment.monthly_end_of_month,
    )
    if (
        later_recorded_cycle is None
        and payment.next_payment_date == expected_next_date
    ):
        payment.next_payment_date = record.billing_date

    db.commit()
    db.refresh(record)
    return record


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
        payment.frequency,
        payment.monthly_day,
        payment.monthly_end_of_month,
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
