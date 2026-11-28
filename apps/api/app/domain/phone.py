from __future__ import annotations

import re

E164_PATTERN = re.compile(r"^\+[1-9]\d{7,14}$")


def normalize_e164(value: str | None) -> str | None:
    """Return a canonical E.164 number or None when the input is unusable."""
    if not value:
        return None
    compact = re.sub(r"[\s\-()]", "", value.strip())
    if compact.startswith("00"):
        compact = "+" + compact[2:]
    if not E164_PATTERN.fullmatch(compact):
        return None
    return compact
