"""Time helpers. All instants are stored and handled in UTC.

Tunisia uses UTC+1 all year (no daylight saving time since 2009). Naive datetimes received
from clients (e.g. an HTML ``datetime-local`` value) are interpreted as Africa/Tunis local time.
"""

from __future__ import annotations

from datetime import UTC, date, datetime
from zoneinfo import ZoneInfo

TUNIS_TZ = ZoneInfo("Africa/Tunis")


def utcnow() -> datetime:
    """Current time as an aware UTC datetime."""
    return datetime.now(UTC)


def today_tunis() -> date:
    """Current calendar date in Tunisia."""
    return datetime.now(TUNIS_TZ).date()


def ensure_utc(value: datetime) -> datetime:
    """Return ``value`` as aware UTC; naive values are assumed to already be UTC (DB values)."""
    if value.tzinfo is None:
        return value.replace(tzinfo=UTC)
    return value.astimezone(UTC)


def client_datetime_to_utc(value: datetime) -> datetime:
    """Normalise a datetime received from a client: naive → Africa/Tunis local time → UTC."""
    if value.tzinfo is None:
        value = value.replace(tzinfo=TUNIS_TZ)
    return value.astimezone(UTC)
