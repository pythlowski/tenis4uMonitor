"""Local time for all facilities (they are all in Poland).

Providers return naive datetimes in local wall-clock time; slot and window maths stays naive
(Warsaw wall clock). Instants that leave the process (`fetched_at`, `since`) are timezone-aware.
"""
from datetime import date, datetime
from zoneinfo import ZoneInfo

TZ = ZoneInfo("Europe/Warsaw")
TIMEZONE_NAME = "Europe/Warsaw"


def now() -> datetime:
    """Current instant, aware, in Warsaw time."""
    return datetime.now(TZ)


def local_now() -> datetime:
    """Current Warsaw wall-clock time, naive (comparable with provider datetimes)."""
    return now().replace(tzinfo=None)


def today() -> date:
    return now().date()
