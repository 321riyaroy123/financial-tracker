from sqlalchemy import (
    Column,
    Integer,
    String,
    Numeric,
    Date,
    DateTime,
    SmallInteger,
    ForeignKey,
    UniqueConstraint,
    CheckConstraint,
    Index,
)
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func

from app.db.session import Base


class DailyBudget(Base):
    __tablename__ = "daily_budgets"

    __table_args__ = (
        UniqueConstraint(
            "user_id",
            "currency",
            "budget_date",
            name="unique_daily_budget_user_currency_date",
        ),
        CheckConstraint("amount > 0", name="check_daily_budget_amount"),
    )

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(
        Integer,
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    currency = Column(String(3), nullable=False)
    budget_date = Column(Date, nullable=False)
    amount = Column(Numeric(14, 2), nullable=False)
    created_at = Column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )
    updated_at = Column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
        onupdate=func.now(),
    )

    user = relationship("User", backref="daily_budgets")


class DailyBudgetSetting(Base):
    __tablename__ = "daily_budget_settings"

    __table_args__ = (
        UniqueConstraint(
            "user_id",
            "currency",
            "effective_from",
            name="unique_daily_budget_setting_user_currency_effective_from",
        ),
        CheckConstraint(
            "amount > 0",
            name="check_daily_budget_setting_amount",
        ),
    )

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(
        Integer,
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    currency = Column(String(3), nullable=False)
    amount = Column(Numeric(14, 2), nullable=False)
    effective_from = Column(Date, nullable=False)
    created_at = Column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )

    user = relationship("User", backref="daily_budget_settings")


class DailyBudgetNotification(Base):
    __tablename__ = "daily_budget_notifications"

    __table_args__ = (
        UniqueConstraint(
            "user_id",
            "currency",
            "budget_date",
            "threshold",
            name="unique_daily_budget_notification_threshold",
        ),
        CheckConstraint(
            "threshold IN (70, 90, 100)",
            name="check_daily_budget_notification_threshold",
        ),
        CheckConstraint(
            "utilization >= 0",
            name="check_daily_budget_notification_utilization",
        ),
        CheckConstraint(
            "spent_amount >= 0",
            name="check_daily_budget_notification_spent_amount",
        ),
        CheckConstraint(
            "budget_amount > 0",
            name="check_daily_budget_notification_budget_amount",
        ),
        Index(
            "ix_daily_budget_notifications_user_read_created",
            "user_id",
            "read_at",
            "created_at",
        ),
    )

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(
        Integer,
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    currency = Column(String(3), nullable=False)
    budget_date = Column(Date, nullable=False)
    threshold = Column(SmallInteger, nullable=False)
    utilization = Column(Numeric(18, 2), nullable=False)
    spent_amount = Column(Numeric(14, 2), nullable=False)
    budget_amount = Column(Numeric(14, 2), nullable=False)
    created_at = Column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )
    read_at = Column(DateTime(timezone=True), nullable=True)

    user = relationship("User", backref="daily_budget_notifications")
