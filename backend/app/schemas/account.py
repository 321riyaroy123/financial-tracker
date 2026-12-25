from decimal import Decimal

from pydantic import BaseModel, Field, ConfigDict


class AccountCreate(BaseModel):
    name: str = Field(min_length=2, max_length=100)
    account_type: str
    balance: Decimal = Field(default=Decimal("0.00"), ge=0)
    currency: str = Field(default="INR", min_length=3, max_length=3)


class AccountResponse(BaseModel):
    id: int
    name: str
    account_type: str
    balance: Decimal
    currency: str
    is_archived: bool

    model_config = ConfigDict(from_attributes=True)
