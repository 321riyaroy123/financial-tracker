from sqlalchemy import (
    Column,
    Integer,
    Numeric,
    Date,
    DateTime,
    ForeignKey,
    String,
    Index,
    text,
)
from sqlalchemy.sql import func

from app.db.session import Base


class RecurringPaymentRecord(Base):
    __tablename__ = "recurring_payment_records"

    __table_args__ = (
        Index(
            "uq_recurring_payment_billing_cycle_recorded",
            "recurring_payment_id",
            "billing_date",
            unique=True,
            postgresql_where=text("status = 'recorded'"),
            sqlite_where=text("status = 'recorded'"),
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

    # Null only after a payment has been reversed and its generated
    # transaction has been removed from the active transaction ledger.
    transaction_id = Column(
        Integer,
        ForeignKey("transactions.id", ondelete="RESTRICT"),
        nullable=True,
        unique=True,
    )

    status = Column(
        String(20),
        nullable=False,
        default="recorded",
        server_default="recorded",
    )
    reversed_at = Column(DateTime(timezone=True), nullable=True)
    reversal_reason = Column(String(255), nullable=True)

    created_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )
