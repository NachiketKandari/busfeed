from __future__ import annotations

import re

E164_PATTERN = re.compile(r"^\+[1-9]\d{7,14}$")
# Indian mobiles are ten digits starting 6-9. Anything else (including the
# +9100000000xx placeholders in the seed) must never be dialled.
INDIAN_MOBILE_PATTERN = re.compile(r"^\+91[6-9]\d{9}$")


def normalize_e164(value: str | None) -> str | None:
    """Return a canonical E.164 number or None when the input is unusable.

    Indian numbers are accepted with or without the country code: ten digits
    starting 6-9, the same with a leading 0, or the same prefixed with 91.
    """
    if not value:
        return None
    compact = re.sub(r"[\s\-()]", "", value.strip())
    if compact.startswith("00"):
        compact = "+" + compact[2:]
    if not compact.startswith("+"):
        if re.fullmatch(r"[6-9]\d{9}", compact):
            compact = "+91" + compact
        elif re.fullmatch(r"0[6-9]\d{9}", compact):
            compact = "+91" + compact[1:]
        elif re.fullmatch(r"91[6-9]\d{9}", compact):
            compact = "+" + compact
    if not E164_PATTERN.fullmatch(compact):
        return None
    return compact


def is_callable_mobile(value: str | None) -> bool:
    """True only for a real ten-digit Indian mobile number."""
    return bool(value and INDIAN_MOBILE_PATTERN.fullmatch(value))
