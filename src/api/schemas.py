"""The public API contract (ADR-0004). Clients must ignore unknown fields; new fields are additive."""
from datetime import date
from typing import Literal

from pydantic import AwareDatetime, BaseModel, Field


class SlotDto(BaseModel):
    start: str = Field(description="Local Warsaw time HH:MM on the day's date; the slot lasts slot_minutes.")
    since: AwareDatetime | None = Field(description="When this slot was first seen free; null = already free at the first fetch.")


class CourtDto(BaseModel):
    name: str = Field(description="Full court name as the facility reports it, e.g. 'Badminton 4'.")
    short: str = Field(description="Abbreviation shown on chips, e.g. 'b4' (BR-4).")
    slots: list[SlotDto] = Field(description="Free slots only, sorted by start.")


class DayDto(BaseModel):
    date: date
    courts: list[CourtDto] = Field(description="Courts with at least one free slot that day; empty = nothing free.")


class FacilityDto(BaseModel):
    id: str = Field(description="Stable identity 'provider:facility_id', e.g. 'tenis4u:104'.")
    name: str
    booking_url: str
    fetched_at: AwareDatetime | None = Field(description="Last successful fetch; null = never fetched ('brak danych').")
    days: list[DayDto] = Field(description="Today and the next 13 days, always 14 entries.")


class AvailabilityDto(BaseModel):
    timezone: Literal["Europe/Warsaw"]
    slot_minutes: Literal[30]
    facilities: list[FacilityDto]


class HealthDto(BaseModel):
    status: Literal["ok"]
    last_cycle_finished_at: AwareDatetime | None
