
from sqlalchemy import (
    Column,
    Integer,
    String,
    Numeric,
    Date,
    DateTime,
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

    status = Column(
        String(20),
        default="active",
        nullable=False
    )

    created_at = Column(
        DateTime(timezone=True),
        server_default=func.now()
    )