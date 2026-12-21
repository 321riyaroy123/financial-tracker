from decimal import Decimal

from pydantic import BaseModel, Field, ConfigDict


class BudgetCreate(BaseModel):
    category: str = Field(min_length=2, max_length=50)
    amount: Decimal = Field(
        gt=0,
        max_digits=14,
        decimal_places=2
    )
    month: int = Field(ge=1, le=12)
    year: int = Field(ge=2000, le=2100)


class BudgetUpdate(BaseModel):
    amount: Decimal = Field(
        gt=0,
        max_digits=14,
        decimal_places=2
    )


class BudgetResponse(BaseModel):
    id: int
    category: str
    amount: Decimal
    spent: Decimal
    remaining: Decimal
    month: int
    year: int

    model_config = ConfigDict(from_attributes=True)