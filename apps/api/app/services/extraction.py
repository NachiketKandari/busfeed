from __future__ import annotations

from typing import Any


def number(value: Any) -> float | None:
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def rating(value: Any) -> int | None:
    try:
        parsed = int(float(str(value).strip().split()[0]))
    except (TypeError, ValueError, IndexError):
        return None
    return parsed if 1 <= parsed <= 5 else None


def bool_value(value: Any) -> bool | None:
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)) and value in (0, 1):
        return bool(value)
    if isinstance(value, str):
        lowered = value.strip().lower()
        if lowered in {"true", "yes", "y", "1", "haan", "ho"}:
            return True
        if lowered in {"false", "no", "n", "0", "nahi", "nahin"}:
            return False
    return None


def text(value: Any, limit: int = 2000) -> str | None:
    if value is None:
        return None
    cleaned = str(value).strip()
    return cleaned[:limit] if cleaned else None


def nested_value(data: Any, keys: set[str]) -> Any:
    if isinstance(data, dict):
        for key, value in data.items():
            if str(key).lower() in keys:
                return value
        for value in data.values():
            found = nested_value(value, keys)
            if found is not None:
                return found
    elif isinstance(data, list):
        for value in data:
            found = nested_value(value, keys)
            if found is not None:
                return found
    return None
