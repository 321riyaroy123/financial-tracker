"""add account archiving

Revision ID: c7a1e2f49b30
Revises: b16f8be3c94c
Create Date: 2026-12-23
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "c7a1e2f49b30"
down_revision: Union[str, Sequence[str], None] = "b16f8be3c94c"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "accounts",
        sa.Column(
            "is_archived",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("false")
        )
    )


def downgrade() -> None:
    op.drop_column("accounts", "is_archived")
