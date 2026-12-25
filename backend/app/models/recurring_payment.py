
from sqlalchemy import (
    Column,
    Integer,
    String,
    Numeric,
    Date,
    DateTime,
    Boolean,
    ForeignKey,
    CheckConstraint
)
from sqlalchemy.sql import func

from app.db.session import Base


class RecurringPayment(Base):
    __tablename__ = "recurring_payments"

    __table_args__ = (
        CheckConstraint(
            "amount > 0",
            name="check_recurring_payment_amount"
        ),
        CheckConstraint(
            "frequency IN ('weekly', 'monthly', 'yearly')",
            name="check_recurring_payment_frequency"
        ),
        CheckConstraint(
            "status IN ('active', 'paused', 'cancelled')",
            name="check_recurring_payment_status"
        ),
        CheckConstraint(
            "(frequency = 'monthly' AND monthly_day BETWEEN 1 AND 31) "
            "OR (frequency <> 'monthly' AND monthly_day IS NULL)",
            name="check_recurring_payment_monthly_day"
        ),
        CheckConstraint(
            "frequency = 'monthly' OR monthly_end_of_month = false",
            name="check_recurring_payment_monthly_end_of_month"
        ),
    )

    id = Column(Integer, primary_key=True, index=True)

    user_id = Column(
        Integer,
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True
    )

    account_id = Column(
        Integer,
        ForeignKey("accounts.id", ondelete="RESTRICT"),
        nullable=False,
        index=True
    )

    name = Column(String(100), nullable=False)
    amount = Column(Numeric(14, 2), nullable=False)
    category = Column(String(50), nullable=False)
    description = Column(String(255), nullable=True)

    frequency = Column(String(20), nullable=False)
    next_payment_date = Column(Date, nullable=False)
    monthly_day = Column(Integer, nullable=True)
    monthly_end_of_month = Column(
        Boolean,
        default=False,
        nullable=False,
        server_default="false",
    )

    status = Column(
        String(20),
        default="active",
        nullable=False
    )

    created_at = Column(
        DateTime(timezone=True),
        server_default=func.now()
    )
