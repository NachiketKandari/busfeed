from datetime import datetime, timezone
from zoneinfo import ZoneInfo

IST = ZoneInfo("Asia/Kolkata")


def utcnow() -> datetime:
    """Naive UTC timestamp, stored consistently in SQLite and Postgres."""
    return datetime.now(timezone.utc).replace(tzinfo=None)


def as_utc(dt: datetime | None) -> datetime | None:
    if dt is None:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def iso_utc(dt: datetime | None) -> str | None:
    value = as_utc(dt)
    return value.isoformat().replace("+00:00", "Z") if value else None


def as_ist(dt: datetime) -> datetime:
    return as_utc(dt).astimezone(IST)  # type: ignore[union-attr]


def ist_date_key(dt: datetime) -> str:
    return as_ist(dt).date().isoformat()


def mask_phone(phone: str | None) -> str:
    if not phone:
        return "Not provided"
    digits = "".join(char for char in phone if char.isdigit())
    if len(digits) < 4:
        return "••••"
    return f"•••• {digits[-4:]}"


def format_duration(seconds: int | None) -> str:
    if not seconds:
        return "—"
    minutes, remainder = divmod(int(seconds), 60)
    if minutes:
        return f"{minutes}m {remainder:02d}s"
    return f"{remainder}s"
