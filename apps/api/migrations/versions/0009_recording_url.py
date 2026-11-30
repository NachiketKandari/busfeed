"""store the provider recording URL on a call attempt

Revision ID: 0009_recording_url
Revises: 0008_nullable_consent
Create Date: 2026-11-30 15:10:00.000000

Bolna returns a hosted recording URL in the end-of-call webhook. Ops needs to
replay the call next to the transcript, so keep the URL on the attempt. The
audio itself stays with the provider; only the link is stored.
"""

from __future__ import annotations

from collections.abc import Sequence

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "0009_recording_url"
down_revision: str | None = "0008_nullable_consent"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute("ALTER TABLE call_attempts ADD COLUMN recording_url TEXT")


def downgrade() -> None:
    op.execute("ALTER TABLE call_attempts DROP COLUMN recording_url")
