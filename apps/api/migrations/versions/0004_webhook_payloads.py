"""compressed provider webhook payloads

Revision ID: 0004_webhook_payloads
Revises: 0003_live_call_audit
Create Date: 2026-11-29 14:00:00.000000

"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "0004_webhook_payloads"
down_revision: str | None = "0003_live_call_audit"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "stored_webhooks",
        sa.Column("id", sa.String(length=80), nullable=False),
        sa.Column("event_key", sa.String(length=160), nullable=False),
        sa.Column("provider", sa.String(length=24), nullable=False),
        sa.Column("call_attempt_id", sa.String(length=64), nullable=True),
        sa.Column("status", sa.String(length=40), nullable=False),
        sa.Column("content_encoding", sa.String(length=16), nullable=False),
        sa.Column("payload_sha256", sa.String(length=64), nullable=False),
        sa.Column("payload_bytes", sa.Integer(), nullable=False),
        sa.Column("compressed_bytes", sa.Integer(), nullable=False),
        sa.Column("payload_blob", sa.LargeBinary(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(
            ["call_attempt_id"],
            ["call_attempts.id"],
            name=op.f("fk_stored_webhooks_call_attempt_id_call_attempts"),
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_stored_webhooks")),
        sa.UniqueConstraint("event_key", name=op.f("uq_stored_webhooks_event_key")),
    )
    with op.batch_alter_table("stored_webhooks", schema=None) as batch_op:
        batch_op.create_index(
            batch_op.f("ix_stored_webhooks_call_attempt_id"),
            ["call_attempt_id"],
            unique=False,
        )
        batch_op.create_index(
            batch_op.f("ix_stored_webhooks_event_key"),
            ["event_key"],
            unique=False,
        )
        batch_op.create_index(
            "ix_stored_webhooks_attempt_created",
            ["call_attempt_id", "created_at"],
            unique=False,
        )


def downgrade() -> None:
    with op.batch_alter_table("stored_webhooks", schema=None) as batch_op:
        batch_op.drop_index("ix_stored_webhooks_attempt_created")
        batch_op.drop_index(batch_op.f("ix_stored_webhooks_event_key"))
        batch_op.drop_index(batch_op.f("ix_stored_webhooks_call_attempt_id"))
    op.drop_table("stored_webhooks")
