
from sqlalchemy import (
    Column,
    Integer,
    Numeric,
    Date,
    DateTime,
    ForeignKey,
    UniqueConstraint,
)
from sqlalchemy.sql import func

from app.db.session import Base


class RecurringPaymentRecord(Base):
    __tablename__ = "recurring_payment_records"

    __table_args__ = (
        UniqueConstraint(
            "recurring_payment_id",
            "billing_date",
            name="uq_recurring_payment_billing_cycle",
        ),
    )

    id = Column(Integer, primary_key=True, index=True)

    recurring_payment_id = Column(
        Integer,
        ForeignKey("recurring_payments.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )

    billing_date = Column(Date, nullable=False)
    paid_date = Column(Date, nullable=False)

    amount = Column(Numeric(14, 2), nullable=False)

    transaction_id = Column(
        Integer,
        ForeignKey("transactions.id", ondelete="RESTRICT"),
        nullable=False,
        unique=True,
    )

    created_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )