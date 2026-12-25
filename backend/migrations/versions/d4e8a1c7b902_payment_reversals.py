"""support recurring payment reversals

Revision ID: d4e8a1c7b902
Revises: c7a1e2f49b30
Create Date: 2026-12-25
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "d4e8a1c7b902"
down_revision: Union[str, Sequence[str], None] = "c7a1e2f49b30"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Convert the permanent unique billing-cycle constraint into a partial
    # unique index: a cycle can have one currently-recorded row, while
    # reversed audit rows remain available.
    op.drop_constraint(
        "uq_recurring_payment_billing_cycle",
        "recurring_payment_records",
        type_="unique",
    )
    op.alter_column(
        "recurring_payment_records",
        "transaction_id",
        existing_type=sa.Integer(),
        nullable=True,
    )
    op.add_column(
        "recurring_payment_records",
        sa.Column(
            "status",
            sa.String(length=20),
            nullable=False,
            server_default="recorded",
        ),
    )
    op.add_column(
        "recurring_payment_records",
        sa.Column("reversed_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.add_column(
        "recurring_payment_records",
        sa.Column("reversal_reason", sa.String(length=255), nullable=True),
    )
    op.create_index(
        "uq_recurring_payment_billing_cycle_recorded",
        "recurring_payment_records",
        ["recurring_payment_id", "billing_date"],
        unique=True,
        postgresql_where=sa.text("status = 'recorded'"),
    )


def downgrade() -> None:
    # Downgrade is intentionally guarded: if a billing cycle has both a
    # reversed and a recorded row, the old unconditional unique constraint
    # cannot represent that state.
    bind = op.get_bind()
    duplicate = bind.execute(sa.text("""
        SELECT recurring_payment_id, billing_date
        FROM recurring_payment_records
        GROUP BY recurring_payment_id, billing_date
        HAVING COUNT(*) > 1
        LIMIT 1
    """)).first()
    if duplicate:
        raise RuntimeError(
            "Cannot downgrade: payment history contains repeated billing cycles."
        )

    op.drop_index(
        "uq_recurring_payment_billing_cycle_recorded",
        table_name="recurring_payment_records",
    )
    op.drop_column("recurring_payment_records", "reversal_reason")
    op.drop_column("recurring_payment_records", "reversed_at")
    op.drop_column("recurring_payment_records", "status")
    op.alter_column(
        "recurring_payment_records",
        "transaction_id",
        existing_type=sa.Integer(),
        nullable=False,
    )
    op.create_unique_constraint(
        "uq_recurring_payment_billing_cycle",
        "recurring_payment_records",
        ["recurring_payment_id", "billing_date"],
    )
