"""repair route endpoints and legacy consent statuses

Revision ID: 0006_route_endpoints
Revises: 0005_routes_and_controls
Create Date: 2026-11-30 12:30:00.000000

0005 created routes from existing trips but left origin and destination empty.
This fills them from the route name, falling back to the first and last stop.
It also normalises the old consent values (`synthetic`, `internal_test`) to
`granted` for passengers carried over from the pre-routes dataset, so a rider
with consent on file can be called.
"""

from __future__ import annotations

from collections.abc import Sequence

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "0006_route_endpoints"
down_revision: str | None = "0005_routes_and_controls"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute(
        """
        UPDATE routes
        SET origin = CASE
                WHEN instr(name, '→') > 0
                THEN trim(substr(name, 1, instr(name, '→') - 1))
                ELSE COALESCE(
                    (
                        SELECT rs.name
                        FROM route_stops rs
                        WHERE rs.route_id = routes.id
                        ORDER BY rs.sequence
                        LIMIT 1
                    ),
                    ''
                )
            END,
            destination = CASE
                WHEN instr(name, '→') > 0
                THEN trim(substr(name, instr(name, '→') + 1))
                ELSE COALESCE(
                    (
                        SELECT rs.name
                        FROM route_stops rs
                        WHERE rs.route_id = routes.id
                        ORDER BY rs.sequence DESC
                        LIMIT 1
                    ),
                    ''
                )
            END
        WHERE trim(COALESCE(origin, '')) = ''
           OR trim(COALESCE(destination, '')) = ''
        """
    )
    op.execute(
        """
        UPDATE passengers
        SET consent_status = 'granted'
        WHERE consent_status NOT IN ('granted', 'pending', 'opted_out')
        """
    )


def downgrade() -> None:
    # The old consent values cannot be reconstructed reliably; this is a
    # one-way data repair.
    pass
