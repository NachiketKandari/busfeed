"""routes, scheduled trips and the call-control cleanup

Revision ID: 0005_routes_and_controls
Revises: 0004_webhook_payloads
Create Date: 2026-11-30 12:00:00.000000

Adds the route → trip hierarchy and removes the pilot gate columns. SQLite
supports ALTER TABLE ADD/DROP COLUMN in place, so no table is rebuilt and the
call-attempt audit trail is never cascaded away.
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "0005_routes_and_controls"
down_revision: str | None = "0004_webhook_payloads"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "routes",
        sa.Column("id", sa.String(length=64), nullable=False),
        sa.Column("code", sa.String(length=40), nullable=False),
        sa.Column("name", sa.String(length=160), nullable=False),
        sa.Column("origin", sa.String(length=80), nullable=False),
        sa.Column("destination", sa.String(length=80), nullable=False),
        sa.Column("service_name", sa.String(length=120), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_routes")),
    )
    op.create_index(op.f("ix_routes_code"), "routes", ["code"], unique=True)

    op.create_table(
        "route_stops",
        sa.Column("id", sa.String(length=64), nullable=False),
        sa.Column("route_id", sa.String(length=64), nullable=False),
        sa.Column("sequence", sa.Integer(), nullable=False),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("offset_minutes", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.CheckConstraint(
            "offset_minutes >= 0",
            name=op.f("ck_route_stops_route_stop_offset_non_negative"),
        ),
        sa.ForeignKeyConstraint(
            ["route_id"],
            ["routes.id"],
            name=op.f("fk_route_stops_route_id_routes"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_route_stops")),
        sa.UniqueConstraint("route_id", "name", name="route_stop_name"),
        sa.UniqueConstraint("route_id", "sequence", name="route_stop_sequence"),
    )
    op.create_index(
        op.f("ix_route_stops_route_id"), "route_stops", ["route_id"], unique=False
    )

    # SQLite allows REFERENCES on a new nullable column, so no table rebuild.
    op.execute(
        "ALTER TABLE trips ADD COLUMN route_id VARCHAR(64) "
        "REFERENCES routes(id) ON DELETE SET NULL"
    )
    op.execute("CREATE INDEX ix_trips_route_id ON trips (route_id)")

    # Backfill one route per existing route code and copy the stop template
    # from the earliest trip for that code.
    op.execute(
        """
        INSERT INTO routes
            (id, code, name, origin, destination, service_name, created_at, updated_at)
        SELECT
            'rte_' || lower(hex(randomblob(8))),
            route_code,
            MAX(route_name),
            CASE
                WHEN instr(MAX(route_name), '→') > 0
                THEN trim(substr(MAX(route_name), 1, instr(MAX(route_name), '→') - 1))
                ELSE ''
            END,
            CASE
                WHEN instr(MAX(route_name), '→') > 0
                THEN trim(substr(MAX(route_name), instr(MAX(route_name), '→') + 1))
                ELSE ''
            END,
            MAX(service_name),
            CURRENT_TIMESTAMP,
            CURRENT_TIMESTAMP
        FROM trips
        WHERE route_code IS NOT NULL AND route_code <> ''
        GROUP BY route_code
        """
    )
    op.execute(
        """
        INSERT INTO route_stops
            (id, route_id, sequence, name, offset_minutes, created_at, updated_at)
        SELECT
            'rst_' || lower(hex(randomblob(8))),
            r.id,
            ts.sequence,
            ts.name,
            CAST(
                ROUND(
                    (julianday(ts.scheduled_arrival_at)
                     - julianday(first_stop.scheduled_arrival_at)) * 24 * 60
                ) AS INTEGER
            ),
            CURRENT_TIMESTAMP,
            CURRENT_TIMESTAMP
        FROM trip_stops ts
        JOIN trips t ON t.id = ts.trip_id
        JOIN routes r ON r.code = t.route_code
        JOIN (
            SELECT t2.route_code, MIN(t2.id) AS trip_id
            FROM trips t2
            GROUP BY t2.route_code
        ) rep ON rep.route_code = t.route_code AND rep.trip_id = t.id
        JOIN trip_stops first_stop
            ON first_stop.trip_id = t.id AND first_stop.sequence = 1
        """
    )
    op.execute(
        """
        UPDATE trips
        SET route_id = (SELECT r.id FROM routes r WHERE r.code = trips.route_code)
        WHERE route_id IS NULL
        """
    )

    # Retire the pilot gate entirely.
    op.execute("DROP TABLE IF EXISTS pilot_allowlist")
    op.execute("ALTER TABLE passengers DROP COLUMN is_live_tester")
    op.execute("ALTER TABLE passengers DROP COLUMN is_demo_number")


def downgrade() -> None:
    op.execute(
        "ALTER TABLE passengers ADD COLUMN is_live_tester BOOLEAN NOT NULL DEFAULT 0"
    )
    op.execute(
        "ALTER TABLE passengers ADD COLUMN is_demo_number BOOLEAN NOT NULL DEFAULT 1"
    )
    op.create_table(
        "pilot_allowlist",
        sa.Column("id", sa.String(length=64), nullable=False),
        sa.Column("label", sa.String(length=120), nullable=False),
        sa.Column("phone_e164", sa.String(length=32), nullable=False),
        sa.Column("active", sa.Boolean(), nullable=False),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_pilot_allowlist")),
    )
    op.create_index(
        op.f("ix_pilot_allowlist_phone_e164"),
        "pilot_allowlist",
        ["phone_e164"],
        unique=True,
    )
    op.execute("DROP INDEX IF EXISTS ix_trips_route_id")
    op.execute("ALTER TABLE trips DROP COLUMN route_id")
    op.drop_table("route_stops")
    op.drop_table("routes")
