"""Windows from 30-minute slots (BR-1, BR-2, BR-3).

The same rules are implemented in the browser (web/src/app/domain/windows.ts); both are checked
against the shared cases in tests/golden/.
"""
import calendar
from collections import defaultdict
from collections.abc import Iterable, Sequence
from dataclasses import dataclass, field
from datetime import date, datetime, time

from models.free_window import FreeWindow
from slots import SLOT, CourtSlots

ALL_WEEKDAYS: tuple[str, ...] = tuple(calendar.day_name)

# (slot start, since)
Slot = tuple[datetime, datetime | None]


@dataclass(frozen=True)
class Window:
    start: datetime
    end: datetime
    since: datetime | None  # latest `since` of its slots; None if all are unknown


@dataclass(frozen=True)
class AvailabilityFilters:
    """Discord-only filters from config.toml (BR-6)."""

    begin_time: time = time(16, 30)
    end_time: time = time(22, 30)
    duration_minutes: int = 60  # a multiple of 30
    weekdays: tuple[str, ...] = field(default=ALL_WEEKDAYS)


def slot_count(duration_minutes: int) -> int:
    if duration_minutes <= 0 or duration_minutes % 30:
        raise ValueError(f"duration must be a positive multiple of 30 minutes, got {duration_minutes}")
    return duration_minutes // 30


def fits_hours(start: datetime, hours: tuple[time, time] | None) -> bool:
    """Whether the slot starting at `start` lies entirely within the hour range of its day."""
    if hours is None:
        return True
    begin, end = hours
    day = start.date()
    return start >= datetime.combine(day, begin) and start + SLOT <= datetime.combine(day, end)


def court_windows(
    slots: Sequence[Slot],
    duration_minutes: int,
    *,
    earliest: datetime | None = None,
    hours: tuple[time, time] | None = None,
) -> list[Window]:
    """Windows of exactly `duration_minutes` on ONE court: runs of consecutive free slots.

    A window may start at every slot from which enough consecutive slots follow, which gives the
    30-minute step. Slots outside `hours` don't count, so windows fit the hour range entirely.
    Windows starting before `earliest` are dropped (BR-3).
    """
    count = slot_count(duration_minutes)
    usable = sorted({start: since for start, since in slots if fits_hours(start, hours)}.items())
    span = (count - 1) * SLOT

    windows = []
    for i in range(len(usable) - count + 1):
        start = usable[i][0]
        if usable[i + count - 1][0] - start != span:
            continue  # a gap inside
        if earliest is not None and start < earliest:
            continue
        known = [since for _, since in usable[i : i + count] if since is not None]
        windows.append(Window(start, start + count * SLOT, max(known) if known else None))
    return windows


def discord_windows(
    courts: Iterable[CourtSlots], filters: AvailabilityFilters, date_from: date, date_to: date
) -> list[FreeWindow]:
    """Windows reported to Discord: configured hours, weekdays, length and look-ahead."""
    hours = (filters.begin_time, filters.end_time)
    result = []
    for court in courts:
        by_day: dict[date, list[Slot]] = defaultdict(list)
        for start in court.starts:
            day = start.date()
            if date_from <= day <= date_to and calendar.day_name[day.weekday()] in filters.weekdays:
                by_day[day].append((start, None))
        for day_slots in by_day.values():
            for window in court_windows(day_slots, filters.duration_minutes, hours=hours):
                result.append(FreeWindow(window.start, window.end, court.court_id, court.court_name))
    return sorted(result)
