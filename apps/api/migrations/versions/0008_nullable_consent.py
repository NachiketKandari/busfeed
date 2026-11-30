"""make the passenger consent column nullable and clear it

Revision ID: 0008_nullable_consent
Revises: 0007_audit_events
Create Date: 2026-11-30 14:00:00.000000

Riders have already consented when they book; the manifest no longer records a
separate consent flag. SQLite has no ALTER COLUMN, so add a nullable column,
drop the NOT NULL one, and rename the new column into place. This avoids a
table rebuild and the foreign-key cascade that would delete manifest rows.
"""

from __future__ import annotations

from collections.abc import Sequence

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "0008_nullable_consent"
down_revision: str | None = "0007_audit_events"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute("ALTER TABLE passengers ADD COLUMN consent_status_new VARCHAR(24)")
    op.execute("ALTER TABLE passengers DROP COLUMN consent_status")
    op.execute(
        "ALTER TABLE passengers RENAME COLUMN consent_status_new TO consent_status"
    )


def downgrade() -> None:
    # The previous values are intentionally not restored: consent is no longer
    # a product concept, and inventing a flag would be misleading.
    pass
