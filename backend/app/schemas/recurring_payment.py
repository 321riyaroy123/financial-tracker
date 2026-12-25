from datetime import date, datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, Field, ConfigDict


class RecurringPaymentCreate(BaseModel):
    account_id: int
    name: str = Field(min_length=2, max_length=100)
    amount: Decimal = Field(
        gt=0, max_digits=14, decimal_places=2
    )
    category: str = Field(min_length=2, max_length=50)
    description: str | None = Field(default=None, max_length=255)
    frequency: Literal["weekly", "monthly", "yearly"]
    next_payment_date: date


class RecurringPaymentUpdate(BaseModel):
    account_id: int
    name: str = Field(min_length=2, max_length=100)
    amount: Decimal = Field(
        gt=0, max_digits=14, decimal_places=2
    )
    category: str = Field(min_length=2, max_length=50)
    description: str | None = Field(default=None, max_length=255)
    frequency: Literal["weekly", "monthly", "yearly"]
    next_payment_date: date
    status: Literal["active", "paused", "cancelled"]


class RecurringPaymentResponse(BaseModel):
    id: int
    account_id: int
    name: str
    amount: Decimal
    category: str
    description: str | None
    frequency: str
    next_payment_date: date
    status: str

    model_config = ConfigDict(from_attributes=True)

class PaymentRecord(BaseModel):
    expected_payment_date: date
    paid_date: date = Field(default_factory=date.today)

class PaymentResult(BaseModel):
    recurring_payment: RecurringPaymentResponse
    transaction_id: int

class PaymentHistoryResponse(BaseModel):
    id: int
    recurring_payment_id: int
    billing_date: date
    paid_date: date
    amount: Decimal
    transaction_id: int | None
    status: Literal["recorded", "reversed"]
    reversed_at: datetime | None
    reversal_reason: str | None
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)
