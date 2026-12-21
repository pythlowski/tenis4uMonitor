"""The 5-minute fetch cycle shared by the website and Discord (ADR-0001, ADR-0003)."""
from __future__ import annotations

import asyncio
import datetime
from collections.abc import Callable
from typing import Protocol

from logger import Logger
from provider_registry import ProviderRegistry
from settings import FacilityConfig, Settings
from slot_cache import CacheEntry, CacheRepository, SlotCache
from slots import assign_since, to_slots
import timeutil  # noqa: E402  (module, so tests can swap the clock)

HORIZON_DAYS = 14  # NFR-07: the website always gets the full 14 days


class PostCycleStep(Protocol):
    name: str

    async def run(self, updated: list[str]) -> None:
        """Called after every cycle with the keys of the facilities fetched successfully in it."""


class FetchCycle:
    def __init__(
        self,
        settings: Settings,
        registry: ProviderRegistry,
        cache: SlotCache,
        repository: CacheRepository,
        steps: list[PostCycleStep] | None = None,
        clock: Callable[[], datetime.datetime] = timeutil.now,
    ):
        self.logger = Logger("FETCH")
        self.settings = settings
        self.registry = registry
        self.cache = cache
        self.repository = repository
        self.steps = list(steps or [])
        self._clock = clock
        self._in_flight: set[str] = set()
        self._timed_out: set[str] = set()  # still running in a thread after the cycle stopped waiting
        self.last_finished_at: datetime.datetime | None = None

    async def run(self) -> list[str]:
        """Fetch every facility in parallel, then run the post-cycle steps. Returns the updated keys."""
        started = self._clock()
        date_from = started.date()
        date_to = date_from + datetime.timedelta(days=HORIZON_DAYS - 1)

        results = await asyncio.gather(*(self._fetch(f, date_from, date_to) for f in self.settings.facilities))
        updated = [facility.key for facility, ok in zip(self.settings.facilities, results) if ok]

        for step in self.steps:
            try:
                await step.run(updated)
            except Exception as err:
                self.logger.exception(f"Post-cycle step {step.name!r} failed: {err}")

        self.last_finished_at = self._clock()
        self.logger.info(
            f"Cycle done in {(self.last_finished_at - started).total_seconds():.1f}s, "
            f"updated {len(updated)}/{len(self.settings.facilities)}: {', '.join(updated) or '-'}."
        )
        return updated

    async def _fetch(self, facility: FacilityConfig, date_from: datetime.date, date_to: datetime.date) -> bool:
        if facility.key in self._in_flight:
            self.logger.warning(f"[{facility.key}] Previous fetch still running, skipping this cycle.")
            return False

        provider = self.registry.get(facility.provider)
        future = asyncio.ensure_future(asyncio.to_thread(provider.fetch_availability, facility, date_from, date_to))
        self._in_flight.add(facility.key)
        future.add_done_callback(lambda done: self._finished(facility.key, done))

        try:
            courts = await asyncio.wait_for(asyncio.shield(future), self.settings.facility_timeout_seconds)
        except TimeoutError:
            self._timed_out.add(facility.key)
            self.logger.error(f"[{facility.key}] Fetch timed out after {self.settings.facility_timeout_seconds:.0f}s.")
            return False
        except Exception as err:
            self.logger.exception(f"[{facility.key}] Fetch failed, keeping the last known data: {err!r}")
            return False

        fetched_at = self._clock()
        slots = to_slots(courts, date_from, date_to)
        previous = self.cache.get(facility.key)
        since = assign_since(slots, previous.previous_state() if previous else None, fetched_at)
        entry = CacheEntry.build(facility.key, slots, since, fetched_at, date_from, date_to)
        self.cache.put(entry)
        try:
            await asyncio.to_thread(self.repository.save, entry)
        except Exception as err:
            self.logger.exception(f"[{facility.key}] Could not persist the cache entry: {err}")
        self.logger.info(f"[{facility.key}] {sum(len(c.slots) for c in entry.courts)} free slots on {len(entry.courts)} courts.")
        return True

    def _finished(self, key: str, future: asyncio.Future) -> None:
        self._in_flight.discard(key)
        late = key in self._timed_out
        self._timed_out.discard(key)
        error = None if future.cancelled() else future.exception()  # also marks the exception as retrieved
        if late:
            outcome = f"failed: {error!r}" if error else "finished; its result is discarded"
            self.logger.warning(f"[{key}] Timed-out fetch {outcome}.")


class FetchScheduler:
    """Runs a cycle at startup, then on even boundaries of `fetch_interval_minutes` (XX:00, XX:05, ...)."""

    def __init__(
        self,
        cycle: FetchCycle,
        interval_minutes: int,
        clock: Callable[[], datetime.datetime] = timeutil.local_now,
    ):
        self.logger = Logger("SCHEDULER")
        self.cycle = cycle
        self.interval_minutes = interval_minutes
        self._clock = clock
        self._task: asyncio.Task | None = None

    def seconds_until_next_slot(self) -> float:
        interval = self.interval_minutes * 60
        now = self._clock()
        elapsed_in_hour = now.minute * 60 + now.second + now.microsecond / 1_000_000
        remainder = elapsed_in_hour % interval
        return interval - remainder if remainder != 0 else interval

    async def run_forever(self) -> None:
        while True:
            try:
                await self.cycle.run()
            except Exception as err:
                self.logger.exception(f"Unexpected error in the fetch cycle: {err}")
            sleep_for = self.seconds_until_next_slot()
            self.logger.info(f"Next cycle in {sleep_for:.0f}s.")
            await asyncio.sleep(sleep_for)

    def start(self) -> None:
        self._task = asyncio.create_task(self.run_forever(), name="fetch-scheduler")

    async def stop(self) -> None:
        if self._task is not None:
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass
