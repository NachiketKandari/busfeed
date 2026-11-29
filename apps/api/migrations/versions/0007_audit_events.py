"""audit events for trip changes

Revision ID: 0007_audit_events
Revises: 0006_route_endpoints
Create Date: 2026-11-30 13:00:00.000000

Adds an append-only activity log. Every operator or conductor change to a trip
(status, stop arrival, undo, rider added, call queued) writes one row here and
the per-trip log page reads it back.
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "0007_audit_events"
down_revision: str | None = "0006_route_endpoints"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "audit_events",
        sa.Column("id", sa.String(length=64), nullable=False),
        sa.Column("trip_id", sa.String(length=64), nullable=False),
        sa.Column("action", sa.String(length=64), nullable=False),
        sa.Column("actor", sa.String(length=160), nullable=False),
        sa.Column("summary", sa.String(length=300), nullable=False),
        sa.Column("details", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(
            ["trip_id"],
            ["trips.id"],
            name=op.f("fk_audit_events_trip_id_trips"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_audit_events")),
    )
    op.create_index(
        "ix_audit_events_trip_created",
        "audit_events",
        ["trip_id", "created_at"],
        unique=False,
    )
    op.create_index(
        "ix_audit_events_action", "audit_events", ["action"], unique=False
    )

    # Give existing trips a starting history. Arrivals and exceptions come from
    # stop_events, which already carry an actor and timestamp.
    op.execute(
        """
        INSERT INTO audit_events
            (id, trip_id, action, actor, summary, details, created_at)
        SELECT
            'aud_' || lower(hex(randomblob(8))),
            t.id,
            'trip.created',
            'operations',
            'Trip scheduled',
            NULL,
            t.created_at
        FROM trips t
        """
    )
    op.execute(
        """
        INSERT INTO audit_events
            (id, trip_id, action, actor, summary, details, created_at)
        SELECT
            'aud_' || lower(hex(randomblob(8))),
            se.trip_id,
            CASE se.event_type
                WHEN 'arrival' THEN 'stop.arrival'
                WHEN 'departure' THEN 'stop.departure'
                ELSE 'stop.exception'
            END,
            se.created_by,
            CASE se.event_type
                WHEN 'arrival'
                    THEN se.created_by || ' marked ' ||
                         COALESCE(ts.name, 'a stop') || ' reached'
                WHEN 'departure'
                    THEN se.created_by || ' marked ' ||
                         COALESCE(ts.name, 'a stop') || ' departed'
                ELSE se.created_by || ' recorded ' ||
                     COALESCE(se.exception_type, 'an exception') || ' at ' ||
                     COALESCE(ts.name, 'a stop')
            END,
            NULL,
            se.created_at
        FROM stop_events se
        LEFT JOIN trip_stops ts ON ts.id = se.stop_id
        """
    )
    op.execute(
        """
        INSERT INTO audit_events
            (id, trip_id, action, actor, summary, details, created_at)
        SELECT
            'aud_' || lower(hex(randomblob(8))),
            mp.trip_id,
            'manifest.rider_added',
            'operations',
            'Rider ' || p.name || ' added on seat ' || mp.seat,
            NULL,
            mp.created_at
        FROM manifest_passengers mp
        JOIN passengers p ON p.id = mp.passenger_id
        """
    )


def downgrade() -> None:
    op.drop_index("ix_audit_events_action", table_name="audit_events")
    op.drop_index("ix_audit_events_trip_created", table_name="audit_events")
    op.drop_table("audit_events")
