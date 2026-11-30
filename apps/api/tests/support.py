from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.domain.models import Passenger


def make_seed_riders_callable(db: Session) -> None:
    """Give every seeded rider a valid mobile number.

    The production seed deliberately uses placeholder numbers that the call
    gate refuses. Call-path tests still need riders the gate will accept.
    """
    for index, passenger in enumerate(
        db.scalars(select(Passenger).order_by(Passenger.id)).all(), start=100
    ):
        passenger.phone_e164 = f"+919{index:09d}"
    db.commit()
