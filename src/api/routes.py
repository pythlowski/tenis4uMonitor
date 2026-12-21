from __future__ import annotations

import datetime
from collections import defaultdict
from dataclasses import dataclass
from typing import TYPE_CHECKING, Callable

from fastapi import APIRouter, Request, Response

from api.schemas import AvailabilityDto, CourtDto, DayDto, FacilityDto, HealthDto, SlotDto
from fetch_cycle import HORIZON_DAYS
from notifications.message_formatter import natural_key, short_court_name
from timeutil import TIMEZONE_NAME

if TYPE_CHECKING:
    from fetch_cycle import FetchCycle
    from provider_registry import ProviderRegistry
    from settings import FacilityConfig, Settings
    from slot_cache import CacheEntry, SlotCache

NO_STORE = {"Cache-Control": "no-store"}


@dataclass
class Services:
    settings: Settings
    registry: ProviderRegistry
    cache: SlotCache
    cycle: FetchCycle
    today: Callable[[], datetime.date]


router = APIRouter()


def services(request: Request) -> Services:
    return request.app.state.services


@router.get("/api/v1/availability", response_model=AvailabilityDto)
def get_availability(request: Request, response: Response) -> AvailabilityDto:
    response.headers.update(NO_STORE)
    svc = services(request)
    days = [svc.today() + datetime.timedelta(days=offset) for offset in range(HORIZON_DAYS)]
    return AvailabilityDto(
        timezone=TIMEZONE_NAME,
        slot_minutes=30,
        facilities=[facility_dto(f, svc.registry.booking_url(f), svc.cache.get(f.key), days) for f in svc.settings.facilities],
    )


@router.get("/api/health", response_model=HealthDto)
def get_health(request: Request, response: Response) -> HealthDto:
    response.headers.update(NO_STORE)
    return HealthDto(status="ok", last_cycle_finished_at=services(request).cycle.last_finished_at)


def facility_dto(facility: FacilityConfig, booking_url: str, entry: CacheEntry | None, days: list[datetime.date]) -> FacilityDto:
    # day -> court -> slots
    by_day: dict[datetime.date, dict[str, list[SlotDto]]] = defaultdict(lambda: defaultdict(list))
    names: dict[str, str] = {}
    for court in entry.courts if entry else []:
        names[court.court_id] = court.name
        for slot in court.slots:
            by_day[slot.start.date()][court.court_id].append(SlotDto(start=slot.start.strftime("%H:%M"), since=slot.since))

    def courts_of(day: datetime.date) -> list[CourtDto]:
        courts = [
            CourtDto(name=names[court_id], short=short_court_name(names[court_id]).lower(), slots=sorted(slots, key=lambda s: s.start))
            for court_id, slots in by_day.get(day, {}).items()
        ]
        return sorted(courts, key=lambda court: natural_key(court.name))

    return FacilityDto(
        id=f"{facility.provider}:{facility.facility_id}",
        name=facility.name,
        booking_url=booking_url,
        fetched_at=entry.fetched_at if entry else None,
        days=[DayDto(date=day, courts=courts_of(day)) for day in days],
    )
