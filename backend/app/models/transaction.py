from sqlalchemy import (
    Column, Integer, String, Numeric, ForeignKey,
    Date, DateTime, CheckConstraint
)
from sqlalchemy.sql import func
from sqlalchemy.orm import relationship

from app.db.session import Base


class Transaction(Base):
    __tablename__ = "transactions"

    __table_args__ = (
        CheckConstraint(
            "transaction_type IN ('income', 'expense')",
            name="check_transaction_type"
        ),
        CheckConstraint("amount > 0", name="check_transaction_amount"),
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

    transaction_type = Column(String(10), nullable=False)
    amount = Column(Numeric(14, 2), nullable=False)
    category = Column(String(50), nullable=False)
    description = Column(String(255), nullable=True)
    transaction_date = Column(Date, nullable=False)

    account = relationship("Account")

    @property
    def account_name(self):
        return self.account.name

    @property
    def account_is_archived(self):
        return self.account.is_archived

    created_at = Column(
        DateTime(timezone=True),
        server_default=func.now()
    )
