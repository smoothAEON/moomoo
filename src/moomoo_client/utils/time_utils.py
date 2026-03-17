"""
Date and time utilities for moomoo_client.

All datetime handling is centralised here so the rest of the codebase
never has to deal with strptime / strftime directly.
"""

import logging
from datetime import date, datetime, timezone
from typing import Union
from zoneinfo import ZoneInfo

log = logging.getLogger(__name__)

# moomoo returns timestamps in the exchange's local timezone.
# We store them in UTC internally and convert for display.
_MOOMOO_DT_FORMATS = (
    "%Y-%m-%d %H:%M:%S",
    "%Y-%m-%d",
)

US_EASTERN = ZoneInfo("America/New_York")
HK_TZ = ZoneInfo("Asia/Hong_Kong")


def parse_moomoo_datetime(raw: str) -> datetime:
    """
    Parse a datetime string as returned by the moomoo SDK.

    Tries multiple format strings in order.  Returns a timezone-aware
    datetime in UTC.

    Parameters
    ----------
    raw : str
        Raw datetime string, e.g. ``"2025-01-15 09:30:00"`` or ``"2025-01-15"``.

    Returns
    -------
    datetime
        UTC-aware datetime object.

    Raises
    ------
    ValueError
        If the string cannot be parsed by any known format.
    """
    for fmt in _MOOMOO_DT_FORMATS:
        try:
            dt = datetime.strptime(raw, fmt)
            # moomoo quote times are typically in exchange local time;
            # we attach UTC here because historical kline dates are date-only
            # and we want consistent typing downstream.
            return dt.replace(tzinfo=timezone.utc)
        except ValueError:
            continue
    raise ValueError(
        f"Cannot parse moomoo datetime string: '{raw}'. "
        f"Expected one of: {_MOOMOO_DT_FORMATS}"
    )


def to_date_str(value: Union[str, date, datetime]) -> str:
    """
    Normalise a date input to the ``YYYY-MM-DD`` string the moomoo API expects.

    Parameters
    ----------
    value : str | date | datetime
        Flexible date input.

    Returns
    -------
    str
        ``"YYYY-MM-DD"``
    """
    if isinstance(value, datetime):
        return value.strftime("%Y-%m-%d")
    if isinstance(value, date):
        return value.strftime("%Y-%m-%d")
    # already a string — validate format
    try:
        datetime.strptime(value, "%Y-%m-%d")
        return value
    except ValueError as exc:
        raise ValueError(
            f"Date string must be YYYY-MM-DD, got: '{value}'"
        ) from exc


def now_utc() -> datetime:
    """Return the current UTC time as a timezone-aware datetime."""
    return datetime.now(tz=timezone.utc)


def utc_to_eastern(dt: datetime) -> datetime:
    """Convert a UTC datetime to US Eastern time."""
    return dt.astimezone(US_EASTERN)
