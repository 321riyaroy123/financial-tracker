"""preserve monthly recurring payment schedule anchors

Revision ID: e8b5c2039a17
Revises: d4e8a1c7b902
Create Date: 2026-12-25
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "e8b5c2039a17"
down_revision: Union[str, Sequence[str], None] = "d4e8a1c7b902"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "recurring_payments",
        sa.Column("monthly_day", sa.Integer(), nullable=True),
    )
    op.add_column(
        "recurring_payments",
        sa.Column(
            "monthly_end_of_month",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("false"),
        ),
    )

    # Existing schedules can only be inferred from their next date. Treat a
    # current month-end date as an end-of-month schedule and otherwise retain
    # the visible day number as the recurring anchor.
    op.execute(sa.text("""
        UPDATE recurring_payments
        SET monthly_day = EXTRACT(DAY FROM next_payment_date)::integer,
            monthly_end_of_month = (
                next_payment_date = (
                    date_trunc('month', next_payment_date)
                    + INTERVAL '1 month' - INTERVAL '1 day'
                )::date
            )
        WHERE frequency = 'monthly'
    """))

    op.create_check_constraint(
        "check_recurring_payment_monthly_day",
        "recurring_payments",
        "(frequency = 'monthly' AND monthly_day BETWEEN 1 AND 31) "
        "OR (frequency <> 'monthly' AND monthly_day IS NULL)",
    )
    op.create_check_constraint(
        "check_recurring_payment_monthly_end_of_month",
        "recurring_payments",
        "frequency = 'monthly' OR monthly_end_of_month = false",
    )


def downgrade() -> None:
    op.drop_constraint(
        "check_recurring_payment_monthly_end_of_month",
        "recurring_payments",
        type_="check",
    )
    op.drop_constraint(
        "check_recurring_payment_monthly_day",
        "recurring_payments",
        type_="check",
    )
    op.drop_column("recurring_payments", "monthly_end_of_month")
    op.drop_column("recurring_payments", "monthly_day")
