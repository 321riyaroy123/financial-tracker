from datetime import date
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, Field, ConfigDict


class TransactionCreate(BaseModel):
    account_id: int
    transaction_type: Literal["income", "expense"]
    amount: Decimal = Field(gt=0, max_digits=14, decimal_places=2)
    category: str = Field(min_length=2, max_length=50)
    description: str | None = Field(default=None, max_length=255)
    transaction_date: date

class TransactionUpdate(BaseModel):
    account_id: int
    transaction_type: Literal["income", "expense"]
    amount: Decimal = Field(gt=0, max_digits=14, decimal_places=2)
    category: str = Field(min_length=2, max_length=50)
    description: str | None = Field(default=None, max_length=255)
    transaction_date: date

class TransactionResponse(BaseModel):
    id: int
    account_id: int
    transaction_type: str
    amount: Decimal
    category: str
    description: str | None
    transaction_date: date
    account_name: str
    account_is_archived: bool

    model_config = ConfigDict(from_attributes=True)
