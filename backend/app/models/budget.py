from sqlalchemy import (
    Column, Integer, String, Numeric,
    ForeignKey, UniqueConstraint, CheckConstraint
)

from app.db.session import Base


class Budget(Base):
    __tablename__ = "budgets"

    __table_args__ = (
        UniqueConstraint(
            "user_id", "category", "month", "year",
            name="unique_user_category_budget_period"
        ),
        CheckConstraint("amount > 0", name="check_budget_amount"),
        CheckConstraint(
            "month BETWEEN 1 AND 12",
            name="check_budget_month"
        ),
    )

    id = Column(Integer, primary_key=True, index=True)

    user_id = Column(
        Integer,
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True
    )

    category = Column(String(50), nullable=False)
    amount = Column(Numeric(14, 2), nullable=False)

    month = Column(Integer, nullable=False)
    year = Column(Integer, nullable=False)