from __future__ import annotations

import math
import re
from datetime import datetime, timezone

EMAIL_REGEX = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def validate_email(email: str | None) -> str | None:
    if not email or not isinstance(email, str):
        return None
    cleaned = email.strip().lower()
    if len(cleaned) > 160 or not EMAIL_REGEX.match(cleaned):
        return None
    return cleaned


def validate_coordinates(lat, lng) -> tuple[bool, float, float, str | None]:
    try:
        lat_f = float(lat)
        lng_f = float(lng)
    except (TypeError, ValueError):
        return (False, 0.0, 0.0, "Latitude and longitude must be valid numbers.")

    if math.isnan(lat_f) or math.isnan(lng_f) or math.isinf(lat_f) or math.isinf(lng_f):
        return (False, 0.0, 0.0, "Coordinates cannot be NaN or infinite.")
    if not (-90.0 <= lat_f <= 90.0) or not (-180.0 <= lng_f <= 180.0):
        return (False, 0.0, 0.0, "Coordinates out of valid WGS84 bounds.")
    if abs(lat_f) < 1e-6 and abs(lng_f) < 1e-6:
        return (False, 0.0, 0.0, "Invalid (0, 0) Null Island coordinate.")
    return (True, lat_f, lng_f, None)


def parse_iso_timestamp(raw_ts: str | None) -> datetime:
    if not raw_ts:
        return datetime.now(timezone.utc)
    if isinstance(raw_ts, datetime):
        return raw_ts if raw_ts.tzinfo else raw_ts.replace(tzinfo=timezone.utc)
    try:
        cleaned = str(raw_ts).strip()
        if cleaned.endswith("Z"):
            cleaned = cleaned[:-1] + "+00:00"
        dt = datetime.fromisoformat(cleaned)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(timezone.utc)
    except ValueError:
        return datetime.now(timezone.utc)


def validate_positive_float(val, default: float = 0.0, max_val: float = 1e6) -> float:
    if val is None:
        return default
    try:
        num = float(val)
        if math.isnan(num) or math.isinf(num) or num < 0:
            return default
        return min(num, max_val)
    except (TypeError, ValueError):
        return default
