"""Last successful fetch per facility, in memory and in `{state_dir}/cache/{facility_key}.json`."""
from __future__ import annotations

import os
from datetime import date, datetime
from pathlib import Path

from pydantic import AwareDatetime, BaseModel, ValidationError

from logger import Logger
from slots import CourtSlots, PreviousState, SlotKey


class CachedSlot(BaseModel):
    start: datetime  # naive, Warsaw wall clock
    since: AwareDatetime | None


class CachedCourt(BaseModel):
    court_id: str
    name: str
    slots: list[CachedSlot]


class CacheEntry(BaseModel):
    facility_key: str
    fetched_at: AwareDatetime
    horizon_from: date
    horizon_to: date
    courts: list[CachedCourt]

    @classmethod
    def build(
        cls,
        facility_key: str,
        courts: list[CourtSlots],
        since: dict[SlotKey, datetime | None],
        fetched_at: datetime,
        horizon_from: date,
        horizon_to: date,
    ) -> CacheEntry:
        return cls(
            facility_key=facility_key,
            fetched_at=fetched_at,
            horizon_from=horizon_from,
            horizon_to=horizon_to,
            courts=[
                CachedCourt(
                    court_id=court.court_id,
                    name=court.court_name,
                    slots=[CachedSlot(start=start, since=since[(court.court_id, start)]) for start in court.starts],
                )
                for court in courts
            ],
        )

    def previous_state(self) -> PreviousState:
        return PreviousState(
            since={(court.court_id, slot.start): slot.since for court in self.courts for slot in court.slots},
            horizon_from=self.horizon_from,
            horizon_to=self.horizon_to,
        )

    def court_slots(self) -> list[CourtSlots]:
        return [CourtSlots(c.court_id, c.name, tuple(s.start for s in c.slots)) for c in self.courts]


class SlotCache:
    """In-memory entries; mutated only on the event loop thread, so no locking is needed."""

    def __init__(self):
        self._entries: dict[str, CacheEntry] = {}

    def get(self, facility_key: str) -> CacheEntry | None:
        return self._entries.get(facility_key)

    def put(self, entry: CacheEntry) -> None:
        self._entries[entry.facility_key] = entry


class CacheRepository:
    def __init__(self, directory: str | Path):
        self.logger = Logger("CACHE")
        self.directory = Path(directory)

    def save(self, entry: CacheEntry) -> None:
        path = self._path(entry.facility_key)
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(".json.tmp")
        tmp.write_text(entry.model_dump_json(), encoding="utf-8")
        os.replace(tmp, path)  # atomic: readers never see a half-written file

    def load(self, facility_key: str) -> CacheEntry | None:
        path = self._path(facility_key)
        if not path.exists():
            return None
        try:
            return CacheEntry.model_validate_json(path.read_text(encoding="utf-8"))
        except (ValidationError, ValueError) as err:
            self.logger.warning(f"Ignoring unreadable cache file {path}: {err}")
            return None

    def load_into(self, cache: SlotCache, facility_keys: list[str]) -> None:
        for key in facility_keys:
            entry = self.load(key)
            if entry is not None:
                cache.put(entry)
                self.logger.info(f"[{key}] Loaded cached data fetched at {entry.fetched_at:%Y-%m-%d %H:%M}.")

    def _path(self, facility_key: str) -> Path:
        return self.directory / f"{facility_key}.json"
