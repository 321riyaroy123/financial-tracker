from datetime import date
from decimal import Decimal

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError

from app.db.session import get_db
from app.models.budget import Budget
from app.models.transaction import Transaction
from app.models.user import User
from app.schemas.budget import (
    BudgetCreate,
    BudgetUpdate,
    BudgetResponse
)
from app.api.deps import get_current_user

router = APIRouter(
    prefix="/api/budgets",
    tags=["Budgets"]
)


def get_budget_spending(
    db: Session,
    user_id: int,
    category: str,
    month: int,
    year: int
) -> Decimal:
    start_date = date(year, month, 1)

    if month == 12:
        end_date = date(year + 1, 1, 1)
    else:
        end_date = date(year, month + 1, 1)

    spent = db.query(
        func.coalesce(func.sum(Transaction.amount), 0)
    ).filter(
        Transaction.user_id == user_id,
        Transaction.category == category,
        Transaction.transaction_type == "expense",
        Transaction.transaction_date >= start_date,
        Transaction.transaction_date < end_date
    ).scalar()

    return Decimal(str(spent))


def build_budget_response(db: Session, budget: Budget):
    spent = get_budget_spending(
        db,
        budget.user_id,
        budget.category,
        budget.month,
        budget.year
    )

    return BudgetResponse(
        id=budget.id,
        category=budget.category,
        amount=budget.amount,
        spent=spent,
        remaining=budget.amount - spent,
        month=budget.month,
        year=budget.year
    )


@router.post("/", response_model=BudgetResponse, status_code=201)
def create_budget(
    data: BudgetCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    category = data.category.strip()

    existing = db.query(Budget).filter(
        Budget.user_id == current_user.id,
        Budget.category == category,
        Budget.month == data.month,
        Budget.year == data.year
    ).first()

    if existing:
        raise HTTPException(
            status_code=409,
            detail="A budget for this category and month already exists"
        )

    budget = Budget(
        user_id=current_user.id,
        category=category,
        amount=data.amount,
        month=data.month,
        year=data.year
    )

    db.add(budget)

    try:
        db.commit()
        db.refresh(budget)
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail="A budget for this category and month already exists"
        )

    return build_budget_response(db, budget)


@router.get("/", response_model=list[BudgetResponse])
def list_budgets(
    month: int | None = None,
    year: int | None = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    query = db.query(Budget).filter(
        Budget.user_id == current_user.id
    )

    if month is not None:
        if not 1 <= month <= 12:
            raise HTTPException(status_code=422, detail="Invalid month")
        query = query.filter(Budget.month == month)

    if year is not None:
        query = query.filter(Budget.year == year)

    budgets = query.order_by(
        Budget.year.desc(),
        Budget.month.desc(),
        Budget.category
    ).all()

    return [
        build_budget_response(db, budget)
        for budget in budgets
    ]


@router.get("/{budget_id}", response_model=BudgetResponse)
def get_budget(
    budget_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    budget = db.query(Budget).filter(
        Budget.id == budget_id,
        Budget.user_id == current_user.id
    ).first()

    if not budget:
        raise HTTPException(status_code=404, detail="Budget not found")

    return build_budget_response(db, budget)


@router.put("/{budget_id}", response_model=BudgetResponse)
def update_budget(
    budget_id: int,
    data: BudgetUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    budget = db.query(Budget).filter(
        Budget.id == budget_id,
        Budget.user_id == current_user.id
    ).first()

    if not budget:
        raise HTTPException(status_code=404, detail="Budget not found")

    budget.amount = data.amount

    db.commit()
    db.refresh(budget)

    return build_budget_response(db, budget)


@router.delete("/{budget_id}", status_code=204)
def delete_budget(
    budget_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    budget = db.query(Budget).filter(
        Budget.id == budget_id,
        Budget.user_id == current_user.id
    ).first()

    if not budget:
        raise HTTPException(status_code=404, detail="Budget not found")

    db.delete(budget)
    db.commit()