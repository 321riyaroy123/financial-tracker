
from sqlalchemy import (
    Column,
    Integer,
    String,
    Numeric,
    ForeignKey,
    DateTime,
    Boolean
)
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func

from app.db.session import Base


class Account(Base):
    __tablename__ = "accounts"

    id = Column(Integer, primary_key=True, index=True)

    user_id = Column(
        Integer,
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True
    )

    name = Column(String(100), nullable=False)
    account_type = Column(String(30), nullable=False)

    balance = Column(
        Numeric(14, 2),
        default=0,
        nullable=False
    )

    currency = Column(
        String(3),
        default="INR",
        nullable=False
    )

    is_archived = Column(
        Boolean,
        default=False,
        nullable=False,
        server_default="false"
    )

    created_at = Column(
        DateTime(timezone=True),
        server_default=func.now()
    )

    user = relationship("User", backref="accounts")
