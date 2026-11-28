"""live call audit fields

Revision ID: 0003_live_call_audit
Revises: 0002_clean_subset
Create Date: 2026-11-29 12:00:00.000000

"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "0003_live_call_audit"
down_revision: str | None = "0002_clean_subset"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # Selected Bolna webhook fields for debugging. No phone number or key.
    op.add_column(
        "call_attempts",
        sa.Column("provider_data", sa.JSON(), nullable=True),
    )


def downgrade() -> None:
    with op.batch_alter_table("call_attempts", schema=None) as batch_op:
        batch_op.drop_column("provider_data")
