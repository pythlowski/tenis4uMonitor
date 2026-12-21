"""Free time as 30-minute slots per court, and when each slot was first seen free.

A slot is the smallest unit (the providers work on a 30-minute grid). A slot is free only if
the whole 30 minutes are free. Slot starts are naive Warsaw wall-clock datetimes.
"""
from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from datetime import date, datetime, timedelta

from models.court_availability import CourtAvailability

SLOT = timedelta(minutes=30)

# (court_id, slot start)
SlotKey = tuple[str, datetime]


@dataclass(frozen=True)
class CourtSlots:
    court_id: str
    court_name: str
    starts: tuple[datetime, ...]  # sorted, unique


@dataclass(frozen=True)
class PreviousState:
    """What the previous successful fetch of the same facility saw."""

    since: dict[SlotKey, datetime | None]
    horizon_from: date
    horizon_to: date

    def covers(self, day: date) -> bool:
        return self.horizon_from <= day <= self.horizon_to


def merge_intervals(spans: list[tuple[datetime, datetime]]) -> list[tuple[datetime, datetime]]:
    """Union overlapping or touching intervals."""
    merged: list[tuple[datetime, datetime]] = []
    for start, end in sorted(spans):
        if merged and start <= merged[-1][1]:
            merged[-1] = (merged[-1][0], max(merged[-1][1], end))
        else:
            merged.append((start, end))
    return merged


def ceil_to_slot(moment: datetime) -> datetime:
    """Round up to the next :00 or :30 (unchanged if already on the grid)."""
    floor = moment.replace(minute=moment.minute - moment.minute % 30, second=0, microsecond=0)
    return floor if floor == moment else floor + SLOT


def to_slots(courts: list[CourtAvailability], date_from: date, date_to: date) -> list[CourtSlots]:
    """Cut each court's free intervals into whole 30-minute slots dated within [date_from, date_to]."""
    spans: dict[str, list[tuple[datetime, datetime]]] = defaultdict(list)
    names: dict[str, str] = {}
    for court in courts:
        spans[court.court_id].append((court.start, court.end))
        names[court.court_id] = court.court_name

    result = []
    for court_id, court_spans in spans.items():
        starts: list[datetime] = []
        for span_start, span_end in merge_intervals(court_spans):
            start = ceil_to_slot(span_start)
            while start + SLOT <= span_end:
                if date_from <= start.date() <= date_to:
                    starts.append(start)
                start += SLOT
        if starts:
            result.append(CourtSlots(court_id, names[court_id], tuple(sorted(set(starts)))))
    return sorted(result, key=lambda court: court.court_id)


def assign_since(
    current: list[CourtSlots], previous: PreviousState | None, fetched_at: datetime
) -> dict[SlotKey, datetime | None]:
    """When each current slot was first seen free.

    - first fetch of the facility (no previous state): None for every slot (baseline);
    - slot seen free by the previous fetch: its previous value is kept;
    - slot on a day the previous fetch did not cover (e.g. the day that just entered the
      horizon at midnight): None, the day is newly visible rather than newly freed;
    - otherwise the slot was not free before: `fetched_at`.
    """
    since: dict[SlotKey, datetime | None] = {}
    for court in current:
        for start in court.starts:
            key = (court.court_id, start)
            if previous is None or not previous.covers(start.date()):
                since[key] = None
            elif key in previous.since:
                since[key] = previous.since[key]
            else:
                since[key] = fetched_at
    return since
